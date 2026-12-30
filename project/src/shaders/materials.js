import * as THREE from 'three';
import { ROOMS, U } from '../game/runtime.js';

// Custom materials. Bounce light and neon are already in the vertex colours
// and the ground lightmap (baked in Blender). These shaders put the scanned
// surface back on top of that light, open rooms behind the windows, and add
// what has to move: reflections, rain, flicker and the lit haze.

// uniforms every world shader shares; the objects live in runtime.js
const AIR = { uTime: U.uTime, uHaze: U.uHaze, uRain: U.uRain, uWet: U.uWet, uBolt: U.uBolt };
const ENV = { uEnv: U.uEnv, uEnvOn: U.uEnvOn };
const SURF = { uTexC: U.uTexC, uTexN: U.uTexN };

const NOISE = /* glsl */ `
float hash(float n){ return fract(sin(n) * 43758.5453); }
float hash2(vec2 p){ vec3 q = fract(vec3(p.xyx) * .1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
float noise(vec2 p){
  vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f);
  return mix(mix(hash2(i), hash2(i + vec2(1, 0)), f.x), mix(hash2(i + vec2(0, 1)), hash2(i + 1.), f.x), f.y);
}
float fbm(vec2 p){ float a = .5, s = 0.; for (int i = 0; i < 4; i++) { s += a * noise(p); p = p * 2.03 + 17.; a *= .5; } return s; }
`;

const FOG = /* glsl */ `
uniform float uTime, uRain, uWet, uBolt;
uniform sampler2D uHaze;
// Flat normal from screen derivatives. Sliver triangles give a zero cross
// product; a plain normalize() there yields NaN, which bloom then smears.
vec3 facet(vec3 p){ vec3 n = cross(dFdx(p), dFdy(p)); return n * inversesqrt(max(dot(n, n), 1e-24)); }
vec3 skyBase(float h){
  vec3 low = mix(vec3(.034, .052, .104), vec3(.050, .064, .094), uRain);
  vec3 mid = mix(vec3(.012, .030, .082), vec3(.024, .036, .062), uRain);
  vec3 top = mix(vec3(.003, .009, .028), vec3(.009, .014, .026), uRain);
  return mix(mix(low, mid, smoothstep(-.04, .22, h)), top, smoothstep(.12, .75, h)) + uBolt * vec3(.55, .60, .85);
}
// Neon floods the bake with pink. Hold it back wherever it only lies on a
// surface or in the air: tubes and signs stay the strongest colour in view.
vec3 calm(vec3 l){
  l -= vec3(.62, 0., .40) * max(min(l.r, l.b) - l.g, 0.);
  return mix(vec3(dot(l, vec3(.3, .55, .15))) * vec3(.92, 1., 1.10), l, .84);
}
// colour of the street light that hangs in the air around a point
vec3 hazeAt(vec2 p){ vec3 g = texture2D(uHaze, p / 432. + .5).rgb; return calm(g * g * 4.); }
vec3 applyFog(vec3 c, vec3 wp){
  float dist = distance(wp, cameraPosition);
  float f = 1. - exp(-pow(dist * mix(.0030, .0052, uRain), 1.2));
  f *= mix(1., .62, smoothstep(10., 95., wp.y));
  float low = exp(-max(0., min(wp.y, cameraPosition.y) * .5 + wp.y * .5) * .040);
  vec3 lit = hazeAt(mix(cameraPosition.xz, wp.xz, .6)) * low;
  vec3 air = skyBase(clamp((wp.y - 12.) / 330., 0., .3)) + lit * mix(.075, .150, uRain);
  return mix(c, air, clamp(f, 0., .93));
}
`;

// Neon reflections: a small cube map drawn around the player, sky behind it.
const MIRROR = /* glsl */ `
uniform samplerCube uEnv; uniform float uEnvOn;
vec3 envAt(vec3 r, float rough){
  vec3 e = skyBase(r.y);
  e += hazeAt(cameraPosition.xz) * exp(-r.y * r.y * 9.) * mix(.20, .07, uEnvOn);
  if (uEnvOn > 0.) e += textureLod(uEnv, r, rough * 5.).rgb * uEnvOn;
  return min(e, vec3(6.));
}
float fresnel(float nv, float f0, float rough){ return f0 + (max(1. - rough, f0) - f0) * pow(1. - clamp(nv, 0., 1.), 5.); }
`;

// Scanned surfaces, stacked by build_surfaces.py. The bake holds paint and
// light, the scan holds what varies inside a brick or a slab.
const SCAN = /* glsl */ `
precision highp sampler2DArray;
uniform sampler2DArray uTexC, uTexN;
const float TILE[12] = float[12](1., 2.6, 2.1, 1.9, 3.2, 1.5, 2.1, 1.7, 2.0, 2.6, 3.0, 2.4);
struct Surf { vec3 ratio; vec3 n; float rough; float f0; };
void frame(vec3 n, vec3 p, out vec2 uv, out vec3 T, out vec3 B){
  vec3 a = abs(n);
  if (a.y > .6) { uv = vec2(p.x, -p.z); T = vec3(1, 0, 0); B = vec3(0, 0, -1); }
  else if (a.x > a.z) { float s = -sign(n.x); uv = vec2(s * p.z, p.y); T = vec3(0, 0, s); B = vec3(0, 1, 0); }
  else { float s = sign(n.z); uv = vec2(s * p.x, p.y); T = vec3(s, 0, 0); B = vec3(0, 1, 0); }
}
Surf scan(int id, vec3 n, vec3 p, float near, float depth){
  Surf s = Surf(vec3(1.), n, .72, .04);
  if (id == 0) { s.rough = .46; return s; }
  if (id == 12) { s.rough = .34; s.f0 = .32; return s; }
  if (id > 11) { s.rough = .8; return s; }
  vec2 uv; vec3 T, B;
  frame(n, p, uv, T, B);
  uv /= TILE[id];
  vec2 dx = dFdx(uv), dy = dFdy(uv);
  if (near > .01) {
    vec3 q = vec3(uv.x, -uv.y, float(id - 1));
    dx.y = -dx.y; dy.y = -dy.y;
    vec3 c = textureGrad(uTexC, q, dx, dy).rgb;
    vec3 t = textureGrad(uTexN, q, dx, dy).rgb;
    c = c * c * 4.;
    s.ratio = mix(vec3(1.), mix(vec3(dot(c, vec3(.3, .59, .11))), c, .65), near);
    vec2 b = (t.xy * 2. - 1.) * depth * near;
    s.n = normalize(n + T * b.x + B * b.y);
    s.rough = mix(.72, t.z, near);
  }
  return s;
}
`;

// Lamps baked close to a surface can exceed what the frame can hold. Roll the
// peak off by hue-preserving scale instead of clipping to white.
const KNEE = /* glsl */ `
vec3 knee(vec3 c, float k){
  float p = max(c.r, max(c.g, c.b));
  return p > k ? c * (k + (1. - exp(-(p - k) * 1.2)) * .42) / p : c;
}
`;

// Ordered dither: one mesh dissolves out exactly where the other comes in.
const DITHER = /* glsl */ `
float dither(){ vec2 p = floor(mod(gl_FragCoord.xy, 4.)); vec2 q = mod(p, 2.), r = floor(p / 2.);
  float a = q.x < .5 ? (q.y < .5 ? 0. : 3.) : (q.y < .5 ? 2. : 1.);
  float b = r.x < .5 ? (r.y < .5 ? 0. : 3.) : (r.y < .5 ? 2. : 1.);
  return (a * 4. + b + .5) / 16.; }
`;

const OUT = /* glsl */ `
  gl_FragColor.rgb = min(max(gl_FragColor.rgb, vec3(0.)), vec3(24.));
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
`;

/**
 * Walls, ledges, street furniture of one block. Given the ceiling height of a
 * room it becomes the dry version: polished floors mirror rows of downlights
 * instead of the street.
 */
export const cityMaterial = (ceiling) =>
  new THREE.ShaderMaterial({
    name: ceiling === undefined ? 'MAT_City' : 'MAT_Room',
    vertexColors: true,
    defines: ceiling === undefined ? {} : { INDOORS: 1 },
    uniforms: { ...AIR, ...ENV, ...SURF, uFade: { value: 1 }, ...(ceiling !== undefined && { uWet: { value: 0 }, uCeiling: { value: ceiling } }) },
    vertexShader: /* glsl */ `
      varying vec4 vCol; varying vec3 vWp;
      void main(){
        vCol = color;
        vec4 wp = modelMatrix * vec4(position, 1.);
        vWp = wp.xyz;
        gl_Position = projectionMatrix * viewMatrix * wp;
      }`,
    fragmentShader: /* glsl */ `
      uniform float uFade;
      varying vec4 vCol; varying vec3 vWp;
      ${NOISE}${FOG}${MIRROR}${SCAN}${KNEE}${DITHER}
      #ifdef INDOORS
        uniform float uCeiling;
        // what a polished floor sees: a pale ceiling with rows of lights
        vec3 overhead(vec3 r, float rough){
          vec2 q = (vWp.xz + r.xz * (uCeiling - vWp.y) / max(r.y, .03)) / vec2(2.2, 1.5), w = fwidth(q);
          float up = smoothstep(.10, .50, r.y);                  // low rays end on the far wall, not the ceiling
          float blend = smoothstep(.22, .75, max(w.x, w.y));     // rows closer than the pixels melt into one glow
          vec2 e = abs(fract(q) - .5);
          float soft = .05 + rough * .5;
          float lamps = mix(smoothstep(.10 + soft, .10 - soft, e.y) * smoothstep(.36 + soft, .36 - soft, e.x), .15, blend);
          return mix(vec3(.10, .095, .09), vec3(.15, .145, .135), up) + vec3(1.9, 1.75, 1.5) * lamps * up * (1. - rough * .7);
        }
      #endif
      void main(){
        if (uFade < .999 && uFade < dither()) discard;
        vec3 l = vCol.rgb * vCol.rgb;
        #ifndef INDOORS
          l = calm(l);
          if (int(vCol.a * 15. + .5) == 14) {                 // debris netting: a weave with folds, thin enough to see the wall
            vec2 q = vec2(vWp.x + vWp.z, vWp.y);
            float fold = noise(vec2(q.x * 1.7 + sin(q.y * .6) * .5, q.y * .25));
            float far_ = smoothstep(8., 40., distance(vWp, cameraPosition));
            vec2 g = abs(fract(q / .07) - .5);
            float weave = mix(step(.27, max(g.x, g.y)), 1., far_);
            if (weave * (.42 + .42 * fold) < dither()) discard;
            l *= .55 + .9 * fold;
          }
        #endif
        vec3 n = facet(vWp), v = normalize(cameraPosition - vWp);
        #ifndef INDOORS
          if (int(vCol.a * 15. + .5) == 13) {                 // foliage: overlapping leaves, ragged against the sky
            float sharp = smoothstep(34., 9., distance(vWp, cameraPosition));
            if (sharp > .01) {
              vec3 w = abs(n);
              vec2 q = (w.y > max(w.x, w.z) ? vWp.xz : w.x > w.z ? vWp.zy : vWp.xy) * 15.;
              float leaf = 0., tone = 0.;
              for (int j = -1; j < 2; j++) for (int i = -1; i < 2; i++) {
                vec2 c = floor(q) + vec2(i, j), o = vec2(hash2(c), hash2(c + 41.7));
                float a = o.x * 6.283;
                vec2 e = mat2(cos(a), -sin(a), sin(a), cos(a)) * (q - c - .2 - .6 * o);
                float in_ = 1. - length(e * vec2(2.3, 1.15));   // a pointed oval, brighter towards its rib
                in_ *= 1. - .25 * smoothstep(.05, .0, abs(e.x));
                if (in_ > leaf) { leaf = in_; tone = o.y; }
              }
              float lit = smoothstep(.0, .30, leaf);
              if (lit < (1. - smoothstep(.10, .52, abs(dot(n, v)))) * sharp) discard;
              l *= mix(1., mix(.22, .85 + 1.1 * tone, lit) * (.75 + .5 * leaf), sharp);
            }
          }
        #endif
        float d = distance(vWp, cameraPosition), near = smoothstep(95., 30., d);
        int id = int(vCol.a * 15. + .5);
        Surf s = scan(id, n, vWp, near, 1.5);
        // the bake has no direction, so relief is lit the way the street is:
        // from the lamps, below eye level once you are up a wall
        vec3 L = normalize(n + vec3(.30, clamp((6.5 - vWp.y) * .22, -1.1, 1.1), .22));
        float relief = max(dot(s.n, L), 0.) / max(dot(n, L), .25);
        // soot under ledges and rain marks down the wall keep repeats apart
        float along = vWp.x + vWp.z, flat_ = 1. - abs(n.y);
        float dirt = .80 + .40 * noise(vec2(along, vWp.y * .22) * .55);
        #ifndef INDOORS
          float mine = near * flat_;
          float run = smoothstep(.50, .82, noise(vec2(along * 2.6, vWp.y * .11)) * .65 + noise(vec2(along * 9., vWp.y * .35)) * .35);
          dirt *= 1. - .34 * run * mine;
          // splash and exhaust along the foot of the building
          dirt *= 1. - .42 * smoothstep(1.5, .1, vWp.y + noise(vec2(along * 1.7, 3.)) * .5) * flat_ * near;
          if (mine > .02 && (id == 0 || id == 1 || id == 4 || id == 12)) {
            // cast panels and sheet metal: joints, a tone per panel, fixings
            vec2 size = id == 12 ? vec2(1.5, 3.4) : id == 4 ? vec2(2.4, 1.2) : vec2(3., 1.7);
            vec2 g = vec2(along, vWp.y) / size, w = fwidth(g) + 1e-4, f = fract(g), q = abs(f - .5) * size;
            vec2 e = (.5 * size - q);                          // metres to the nearest joint
            vec2 aa = w * size;
            float fade = smoothstep(.30, .06, max(w.x, w.y));
            float joint = max(smoothstep(.013 + aa.x, .013 - aa.x * .5, e.x), smoothstep(.013 + aa.y, .013 - aa.y * .5, e.y));
            float worn = smoothstep(.10, .0, min(e.x, e.y)) * smoothstep(.45, .8, noise(vWp.xy * 5. + vWp.zz * 5.));
            dirt *= (1. + (hash2(floor(g) + float(id)) - .5) * .16 * fade) * (1. - .62 * joint * fade) * (1. + .30 * worn * fade);
            if (id == 4) dirt *= 1. - .5 * fade * smoothstep(.030 + aa.x, .030 - aa.x, length(abs(f - .5) * size - vec2(.62, .30)));  // form ties
          }
        #endif
        vec3 c = knee(l * s.ratio * mix(1., relief, .8) * dirt * 1.12, .5);
        float wet = uWet * smoothstep(-.35, .35, n.y + .25);
        float rough = mix(s.rough, s.rough * .45, wet);
        c *= 1. - .22 * wet;
        float nv = max(dot(s.n, v), 0.);
        float f = fresnel(nv, s.f0, rough) * (1. - .55 * rough);
        #ifdef INDOORS
          c += overhead(reflect(-v, s.n), rough) * mix(vec3(1.), l * 2.5 + .15, step(.2, s.f0)) * f * near;
          gl_FragColor = vec4(c, 1.);
        #else
          if (near > .02) c += envAt(reflect(-v, s.n), rough) * mix(vec3(1.), l * 2.5 + .15, step(.2, s.f0)) * f * near * .8;
          gl_FragColor = vec4(applyFog(c, vWp), 1.);
        #endif
        ${OUT}
      }`,
  });

/** Everything that shines: signs, tubes, and rooms seen through windows. */
export const glowMaterial = (high) =>
  new THREE.ShaderMaterial({
    name: 'MAT_Glow',
    vertexColors: true,
    defines: high ? { ROOMS: 1 } : {},
    uniforms: { ...AIR, ...ENV, uMap: U.uAtlas, uFade: { value: 1 } },
    vertexShader: /* glsl */ `
      attribute vec2 uv1;
      uniform float uTime;
      varying vec3 vCol; varying vec3 vWp; varying vec2 vUv; varying vec2 vK;
      float hash(float n){ return fract(sin(n) * 43758.5453); }
      void main(){
        vCol = color.rgb * color.rgb;
        vUv = vec2(uv.x, 1. - uv.y) * 8.;                   // atlas cells, counted from the bottom
        float st = uv1.x, seed = 1. - uv1.y, k = 1.;
        if (seed > 1.5) k = .12 + 1.2 * pow(.5 + .5 * sin(uTime * 1.9 + position.x), 6.);   // aviation beacon
        else if (seed > .004) {
          if (st > 2.4) {                                                                   // tired neon
            float s = floor(uTime * 14.);
            float fit = step(.82, hash(floor(uTime * .35) + floor(seed * 90.)));
            k = 1. - .75 * fit * step(.5, hash(s + seed * 13.));
          } else k = hash(floor(uTime * .03 + seed * 61.) + seed * 917.) < .07 ? .035 : 1.;  // lamp switched off
        }
        vK = vec2(st * k, st);
        vec4 wp = modelMatrix * vec4(position, 1.);
        vWp = wp.xyz;
        gl_Position = projectionMatrix * viewMatrix * wp;
      }`,
    fragmentShader: /* glsl */ `
      uniform sampler2D uMap; uniform float uFade;
      varying vec3 vCol; varying vec3 vWp; varying vec2 vUv; varying vec2 vK;
      ${NOISE}${FOG}${MIRROR}${DITHER}
      vec3 cellAt(vec2 cell, vec2 q, vec2 size, vec2 dx, vec2 dy){
        vec2 a = (cell + clamp(q, .015, .985) * size) / 8.;
        return textureGrad(uMap, vec2(a.x, 1. - a.y), dx, dy).rgb;
      }
      void main(){
        if (uFade < .999 && uFade < dither()) discard;
        vec2 cell = floor(vUv);
        vec2 dx = dFdx(vUv) / 8., dy = dFdy(vUv) / 8.;
        bool shop = cell.y > 5.5 && cell.y < 6.5, room = cell.y < 5.5;
        if (!shop && !room) {
          vec2 a = vUv / 8.;
          vec3 c = vCol * textureGrad(uMap, vec2(a.x, 1. - a.y), vec2(dx.x, -dx.y), vec2(dy.x, -dy.y)).rgb * vK.x;
          float glow = max(c.r, max(c.g, c.b));
          gl_FragColor = vec4(mix(applyFog(c, vWp), c, .45 * smoothstep(.4, 2., glow)), 1.);
          ${OUT}
          return;
        }
        vec2 size = vec2(shop ? 2. : 1., 1.);
        if (shop) cell.x = floor(vUv.x / 2.) * 2.;
        vec2 f = clamp(((vUv - cell) / size - .012) / .976, 0., 1.);
        vec3 n = facet(vWp), v = normalize(cameraPosition - vWp);
        vec3 T = abs(n.x) > abs(n.z) ? vec3(0, 0, -sign(n.x)) : vec3(sign(n.z), 0, 0);
        // window size in metres, from how fast the map runs across the wall
        float h = dot(vWp, T);
        vec2 WH = vec2(abs(dFdx(h)) + abs(dFdy(h)), abs(dFdx(vWp.y)) + abs(dFdy(vWp.y)))
                / max((abs(dFdx(vUv)) + abs(dFdy(vUv))) / size, 1e-6);
        WH = clamp(WH, .4, 9.);
        vec2 p = f * WH;
        vec2 px = max(fwidth(p), 1e-4);
        float dist = distance(vWp, cameraPosition);
        vec2 key = floor(vec2(h - p.x + .5, vWp.y - p.y + .5));
        float r0 = hash2(key), r1 = hash2(key + 41.);
        vec2 mx = vec2(dx.x, -dx.y), my = vec2(dy.x, -dy.y);
        vec3 light = vCol * vK.x, c;
        // lamps differ from flat to flat: tungsten, neutral, daylight tubes
        if (room) { float r2 = hash2(key + 77.); light *= r2 < .42 ? vec3(1.10, .90, .66) : r2 < .74 ? vec3(1.) : vec3(.80, .98, 1.18); }
        else light *= .74;
        #ifdef ROOMS
        if (dist < 70.) {
          // march the view ray into a box behind the glass
          vec3 e = vec3(dot(-v, T), -v.y, max(dot(v, n), .02));
          float D = shop ? 4.2 : 3.4, m = shop ? .1 : .7;
          vec2 lo = vec2(-m, shop ? -.35 : -.8), hi = WH + vec2(m, shop ? .3 : .45);
          vec3 t = vec3(((e.x > 0. ? hi.x : lo.x) - p.x) / (abs(e.x) < 1e-4 ? 1e-4 : e.x), ((e.y > 0. ? hi.y : lo.y) - p.y) / (abs(e.y) < 1e-4 ? 1e-4 : e.y), D / e.z);
          float k = min(t.x, min(t.y, t.z));
          vec3 q = vec3(p, 0.) + e * k;
          vec2 b = (q.xy - lo) / (hi - lo);
          if (k == t.z) c = cellAt(cell, b, size, mx, my);
          else {
            float in_ = q.z / D;
            vec3 avg = textureLod(uMap, vec2((cell.x + size.x * .5) / 8., 1. - (cell.y + .62) / 8.), 6.5).rgb;
            c = avg * (k == t.y ? (e.y > 0. ? 1.15 : .38) : .72) * (.62 + .45 * in_);
            if (k == t.x) {
              // the back wall's picture carries on round the corner
              float u = (D - q.z) / (hi.x - lo.x);
              u = abs(fract(u * .5 + .5) * 2. - 1.);
              vec2 wide = vec2(1. + 2. * (1. - abs(e.x)), 1.);
              c = mix(c, cellAt(cell, vec2(e.x > 0. ? 1. - u : u, b.y), size, mx * wide, my * wide) * (.45 + .30 * in_), .8);
            }
          }
          if (room) {
            // somebody at home, now and then: a dark shape against the lit room
            float who = hash2(key + 19.);
            if (who < .16 && vK.y > .3) {
              float z = .9 + 1.3 * fract(who * 97.), x = WH.x * (.25 + .5 * fract(who * 411.)) + sin(uTime * .13 + who * 90.) * .25;
              vec3 s = vec3(p, 0.) + e * (z / e.z);
              float feet = lo.y, tall = 1.70;
              vec2 g = vec2(s.x - x, s.y - feet - 1.0);
              float d0 = length((g - vec2(0., tall - 1.13)) * vec2(1.15, 1.)) - .125;                     // head
              vec2 t = abs(g - vec2(0., -.05)) - vec2(.13 + .07 * smoothstep(-.5, .45, g.y), .44);
              d0 = min(d0, length(max(t, 0.)) - .09);                                                    // shoulders down
              c = mix(c, c * .10 + vec3(.012, .012, .016), smoothstep(.03, -.03, d0) * step(z, q.z + .3));
            }
          }
          c *= light;
          // light falls off towards the glass, corners of a room stay dark
          c *= .62 + .38 * smoothstep(0., .5, min(min(b.x, 1. - b.x), min(b.y, 1. - b.y)) + .22);
        } else
        #endif
        c = cellAt(cell, f, size, mx, my) * light;
        if (room) {
          // blinds and curtains just behind the glass
          float cloth = 0., fold = 1.;
          if (r0 < .30) {
            float drop = WH.y * (1. - .85 * r1 * r1);
            cloth = smoothstep(drop - px.y, drop + px.y, p.y);
            fold = .70 + .30 * smoothstep(.2, .5, abs(fract(p.y / .11) - .5)) * step(px.y, .06);
          } else if (r0 < .58) {
            float w = WH.x * (.12 + .26 * r1);
            float a = min(p.x, WH.x - p.x);
            cloth = 1. - smoothstep(w - px.x, w + px.x, a);
            fold = .72 + .28 * sin(p.x * 34. + r1 * 20.) * step(px.x, .08);
          }
          vec3 avg = textureLod(uMap, vec2((cell.x + .5) / 8., 1. - (cell.y + .5) / 8.), 6.5).rgb;
          c = mix(c, avg * light * fold * mix(vec3(.62, .52, .42), vec3(.75), r1), cloth * .92);
        }
        // frame and glazing bars
        vec2 q = min(p, WH - p);
        float bar = shop ? .055 : .045;
        vec2 fr = smoothstep(vec2(bar) + px, vec2(bar) - px, q);
        float frame = max(fr.x, fr.y);
        if (!shop && WH.x > 1.25) frame = max(frame, smoothstep(.026 + px.x, .026 - px.x, abs(p.x - WH.x * .5)));
        if (room && r1 > .35) frame = max(frame, smoothstep(.024 + px.y, .024 - px.y, abs(p.y - WH.y * (r1 > .7 ? .5 : .72))));
        if (shop) frame = max(frame, smoothstep(.03 + px.x, .03 - px.x, abs(p.x - WH.x * .5)));
        // glass
        float nv = max(dot(n, v), 0.);
        // no two panes sit quite true, so each mirrors its own bit of street
        vec3 wob = n + (vec3(r0, r1, hash2(key + 5.)) - .5) * .055 + (vec3(noise(vWp.xy * 1.3 + key), noise(vWp.zy * 1.3 + key), noise(vWp.xz * 1.3)) - .5) * .035;
        float coat = room ? .045 + .10 * step(2.1, WH.x) : .045;   // wide office glazing is coated
        float drops = uRain * smoothstep(.80, .87, noise(vec2(h, vWp.y) * 85. + vec2(0., uTime * .5))) * smoothstep(9., 2., dist);
        c *= .92 + .10 * drops;
        c += envAt(reflect(-v, normalize(wob)), .04 + .2 * drops) * fresnel(nv, coat, .03) * smoothstep(120., 60., dist);
        c = mix(c, vec3(.020, .021, .027) + hazeAt(vWp.xz) * .035, frame);
        float glow = max(c.r, max(c.g, c.b));
        gl_FragColor = vec4(mix(applyFog(c, vWp), c, .30 * smoothstep(.4, 2., glow)), 1.);
        ${OUT}
      }`,
  });

/**
 * Glazing of the rooms you can walk into. Close by it is glass: a tint and the
 * street mirrored in it. From further off, or before the room has loaded, it
 * shows the lit picture any other window would. Colour is premultiplied.
 */
export const glassMaterial = () =>
  new THREE.ShaderMaterial({
    name: 'MAT_Glass',
    vertexColors: true,
    transparent: true,
    premultipliedAlpha: true,
    depthWrite: false,
    defines: { ROOMS },
    uniforms: { ...AIR, ...ENV, uMap: U.uAtlas, uRooms: U.uRooms, uRoomOn: U.uRoomOn, uSolid: { value: 0 } },
    vertexShader: /* glsl */ `
      attribute vec2 uv1;
      uniform vec4 uRooms[ROOMS]; uniform float uRoomOn[ROOMS]; uniform float uSolid;
      varying vec3 vCol; varying vec3 vWp; varying vec2 vUv; varying vec2 vK;
      void main(){
        vCol = color.rgb * color.rgb;
        vUv = vec2(uv.x, 1. - uv.y) * 8.;
        vec4 wp = modelMatrix * vec4(position, 1.);
        vWp = wp.xyz;
        float open = step(.5, 1. - uv1.y);              // railings and roof lights are always clear
        for (int i = 0; i < ROOMS; i++) {
          vec4 r = uRooms[i];
          if (wp.x > r.x - 1. && wp.x < r.z + 1. && wp.z > r.y - 1. && wp.z < r.w + 1.) open = max(open, uRoomOn[i]);
        }
        vK = vec2(uv1.x, open * (1. - uSolid));
        gl_Position = projectionMatrix * viewMatrix * wp;
      }`,
    fragmentShader: /* glsl */ `
      uniform sampler2D uMap;
      varying vec3 vCol; varying vec3 vWp; varying vec2 vUv; varying vec2 vK;
      ${NOISE}${FOG}${MIRROR}
      void main(){
        vec3 n = facet(vWp), v = normalize(cameraPosition - vWp);
        float d = distance(vWp, cameraPosition), nv = max(dot(n, v), 0.);
        vec3 wob = normalize(n + (vec3(noise(vWp.xy * 1.1), noise(vWp.zy * 1.1), noise(vWp.xz * 1.1)) - .5) * .03);
        float drops = uRain * smoothstep(.80, .87, noise(vec2(vWp.x + vWp.z, vWp.y) * 85. + vec2(0., uTime * .5))) * smoothstep(9., 2., d);
        float f = fresnel(nv, .06, .03);
        vec3 r = envAt(reflect(-v, wob), .04 + .2 * drops) * f * smoothstep(150., 60., d);
        vec2 a = vUv / 8., dx = dFdx(a), dy = dFdy(a);
        vec3 lit = vCol * textureGrad(uMap, vec2(a.x, 1. - a.y), vec2(dx.x, -dx.y), vec2(dy.x, -dy.y)).rgb * vK.x;
        float glow = max(lit.r, max(lit.g, lit.b));
        lit = mix(applyFog(lit, vWp), lit, .30 * smoothstep(.4, 2., glow));
        // looking through: a little of the light is lost to the tint
        float tint = .10 + .10 * (1. - min(vCol.r, vCol.b)) + .25 * f + .12 * drops;
        vec3 through = vCol * tint * (.02 + hazeAt(vWp.xz) * .05);
        gl_FragColor = vec4(r + mix(lit, through, vK.y), mix(1., tint, vK.y));
        ${OUT}
      }`,
  });

/** A display on a wall: picture, pixels when you are close, a sheen of glass. */
export const displayMaterial = (map, width) =>
  new THREE.ShaderMaterial({
    name: 'MAT_Display',
    uniforms: { ...AIR, uMap: { value: map }, uGain: { value: 1 }, uSize: { value: new THREE.Vector2(width, width) } },
    vertexShader: /* glsl */ `
      varying vec2 vUv; varying vec3 vWp;
      void main(){ vUv = uv; vec4 wp = modelMatrix * vec4(position, 1.); vWp = wp.xyz; gl_Position = projectionMatrix * viewMatrix * wp; }`,
    fragmentShader: /* glsl */ `
      uniform sampler2D uMap; uniform float uGain; uniform vec2 uSize;
      varying vec2 vUv; varying vec3 vWp;
      ${FOG}
      void main(){
        vec3 c = texture2D(uMap, vUv).rgb;
        vec2 g = vUv * uSize * 130., w = fwidth(g), e = abs(fract(g) - .5);
        c *= mix(1., 1.5 * smoothstep(.5, .3, max(e.x, e.y)), smoothstep(.8, .3, max(w.x, w.y)));
        vec3 v = normalize(cameraPosition - vWp);
        float f = pow(1. - abs(dot(facet(vWp), v)), 4.);
        gl_FragColor = vec4(c * uGain + vec3(.012, .016, .022) + f * .06, 1.);
        ${OUT}
      }`,
  });

/** The city as a glowing model: edges bright, faces faint, scanned by a beam. */
export const modelMaterial = () =>
  new THREE.ShaderMaterial({
    name: 'MAT_CityModel',
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
    uniforms: { uTime: U.uTime, uOpen: { value: 1 } },
    vertexShader: /* glsl */ `
      uniform float uTime, uOpen;
      varying vec2 vUv; varying vec2 vS; varying float vH; varying float vA;
      void main(){
        vUv = uv;
        vec3 s = vec3(length(instanceMatrix[0].xyz), length(instanceMatrix[1].xyz), length(instanceMatrix[2].xyz));
        vS = abs(normal.y) > .5 ? s.xz : abs(normal.x) > .5 ? s.zy : s.xy;
        vec4 p = instanceMatrix * vec4(position, 1.);
        p.y *= uOpen;
        vH = p.y;
        float a = atan(instanceMatrix[3].z, instanceMatrix[3].x) / 6.2832 + .5;
        vA = pow(1. - fract(uTime * .11 - a), 7.);
        gl_Position = projectionMatrix * modelViewMatrix * p;
      }`,
    fragmentShader: /* glsl */ `
      uniform float uOpen;
      varying vec2 vUv; varying vec2 vS; varying float vH; varying float vA;
      void main(){
        vec2 q = min(vUv, 1. - vUv) * vS, w = fwidth(q);
        float e = 1. - min(smoothstep(0., .003 + w.x, q.x), smoothstep(0., .003 + w.y, q.y));
        vec3 c = mix(vec3(.05, .42, .62), vec3(.45, 1.1, 1.3), clamp(vH * 1.4, 0., 1.));
        gl_FragColor = vec4(c * (e * .55 + .05 + vA * (.10 + e * .8)) * uOpen, 1.);
        ${OUT}
      }`,
  });

/** Blocks too far away for their own geometry: flat walls, one draw call. */
export const farMaterial = (chunks) =>
  new THREE.ShaderMaterial({
    name: 'MAT_Far',
    vertexColors: true,
    defines: { CHUNKS: chunks },
    uniforms: { ...AIR, uMap: U.uAtlas, uWin: U.uWin, uChunk: U.uChunk },
    vertexShader: /* glsl */ `
      attribute vec2 uv1;
      uniform float uChunk[CHUNKS];
      varying vec3 vCol; varying vec3 vWp; varying vec2 vUv; varying float vGlow; varying float vFade;
      void main(){
        vCol = color.rgb * color.rgb; vUv = vec2(uv.x, 1. - uv.y); vGlow = 1. - uv1.y;
        vFade = uChunk[int(uv1.x + .5)];
        vec4 wp = modelMatrix * vec4(position, 1.);
        vWp = wp.xyz;
        gl_Position = vFade > .999 ? vec4(2., 2., 2., 1.) : projectionMatrix * viewMatrix * wp;
      }`,
    fragmentShader: /* glsl */ `
      uniform sampler2D uMap, uWin;
      varying vec3 vCol; varying vec3 vWp; varying vec2 vUv; varying float vGlow; varying float vFade;
      ${NOISE}${FOG}${DITHER}
      void main(){
        if (vFade >= dither()) discard;
        vec3 c;
        if (vGlow > .02) c = vCol * vGlow;
        else {
          vec2 cell = floor(vUv), f = fract(vUv), fw = fwidth(vUv);
          vec4 w = texelFetch(uWin, ivec2(cell), 0);
          c = calm(vCol) * (.80 + .40 * noise(vec2(vWp.x + vWp.z, vWp.y * .22) * .55)) * 1.1;
          if (w.g > 0.) {
            float id = floor(w.r * 255. + .5);
            vec2 at = vec2(mod(id, 8.), floor(id / 8.));
            vec2 lo = vec2((1. - w.b) * .5, (1. - w.a) * .55), hi = lo + w.ba;
            vec2 e = smoothstep(lo - fw, lo + fw, f) * (1. - smoothstep(hi - fw, hi + fw, f));
            vec2 q = clamp((f - lo) / (hi - lo), .02, .98);
            vec2 g = fw / (hi - lo) / 8.;
            vec2 a = (at + q) / 8.;
            vec3 t = textureGrad(uMap, vec2(a.x, 1. - a.y), vec2(g.x, 0.), vec2(0., g.y)).rgb * (w.g * 255. / 90.);
            c = mix(c, t, e.x * e.y);
          }
        }
        float glow = max(c.r, max(c.g, c.b));
        gl_FragColor = vec4(mix(applyFog(c, vWp), c, .45 * smoothstep(.4, 2., glow)), 1.);
        ${OUT}
      }`,
  });

export const backdropMaterial = () =>
  new THREE.ShaderMaterial({
    name: 'MAT_Backdrop',
    vertexColors: true,
    uniforms: { ...AIR, uMap: U.uAtlas },
    vertexShader: /* glsl */ `
      attribute vec2 uv1;
      varying vec3 vCol; varying vec3 vWp; varying vec2 vUv; varying vec2 vG;
      void main(){
        vCol = color.rgb * color.rgb; vUv = vec2(uv.x, 1. - uv.y); vG = vec2(uv1.x, 1. - uv1.y);
        vec4 wp = modelMatrix * vec4(position, 1.);
        vWp = wp.xyz;
        gl_Position = projectionMatrix * viewMatrix * wp;
      }`,
    fragmentShader: /* glsl */ `
      uniform sampler2D uMap;
      varying vec3 vCol; varying vec3 vWp; varying vec2 vUv; varying vec2 vG;
      ${NOISE}${FOG}
      void main(){
        vec2 cell = floor(vUv), f = fract(vUv), fw = fwidth(vUv);
        // four window habits, picked per tower
        float s = fract(vG.y * 37.7);
        bool office = s > .3 && s < .55;
        vec2 lo = s < .3 ? vec2(.30, .22) : office ? vec2(.04, .26) : s < .8 ? vec2(.22, .26) : vec2(.36, .12);
        vec2 e = smoothstep(lo - fw, lo + fw, f) * (1. - smoothstep(1. - lo - fw, 1. - lo + fw, f));
        // street light climbs the first floors; piers and sills catch a little
        vec3 wall = calm(vCol) * (.72 + 1.1 * exp(-vWp.y * .055)) * (.82 + .36 * noise(vec2(vWp.x + vWp.z, vWp.y * .3) * .4));
        float near = 1. - smoothstep(.02, .12, max(fw.x, fw.y));
        wall *= 1. - .45 * near * smoothstep(.05, .0, abs(f.y - .04)) + .5 * near * smoothstep(.04, .0, abs(f.y - lo.y + .05)) * step(lo.x - .05, f.x) * step(f.x, 1.05 - lo.x);
        float h = hash2(cell + vG.y * 57.), h2 = hash2(cell + 9.);
        float on = step(office ? .74 : .66, h);
        vec2 at = vec2(floor(h2 * 7.99), on > .5 ? (office ? 2. : h > .97 ? 3. : floor(fract(h * 31.) * 1.99)) : 4. + floor(fract(h * 17.) * 1.99));
        vec2 q = clamp((f - lo) / (1. - 2. * lo), .02, .98), g = fw / (1. - 2. * lo) / 8., a = (at + q) / 8.;
        vec3 w = textureGrad(uMap, vec2(a.x, 1. - a.y), vec2(g.x, 0.), vec2(0., g.y)).rgb * mix(1.1, .45 + .85 * fract(h2 * 13.), on);
        float bar = max(smoothstep(.03 + fw.x, .03 - fw.x, abs(q.x - .5)), smoothstep(.04 + fw.y * 2., .04 - fw.y * 2., abs(q.y - .68)));
        w *= 1. - .9 * bar;
        float detail = 1. - smoothstep(.35, 1.1, max(fw.x, fw.y));
        vec3 c = mix(wall + vG.x * vec3(1., .64, .32) * .06, mix(wall, w, vG.x * e.x * e.y), detail);
        gl_FragColor = vec4(applyFog(c, vWp), 1.);
        ${OUT}
      }`,
  });

/** Streets, pavements and roofs: the wet surface everything reflects in. */
export const groundMaterial = (high) =>
  new THREE.ShaderMaterial({
    name: 'MAT_Ground',
    vertexColors: true,
    defines: high ? { HIGH: 1 } : {},
    uniforms: { ...AIR, ...ENV, ...SURF, uLight: U.uLight, uReflect: U.uReflect, uReflectOn: U.uReflectOn, uReflectMatrix: U.uReflectMatrix, uMoon: U.uMoon },
    vertexShader: /* glsl */ `
      uniform mat4 uReflectMatrix;
      varying vec4 vCol; varying vec3 vWp; varying vec4 vR;
      void main(){
        vCol = vec4(color.rgb * color.rgb, color.a);
        vec4 wp = modelMatrix * vec4(position, 1.);
        vWp = wp.xyz;
        vR = uReflectMatrix * vec4(wp.x, min(wp.y, .2), wp.z, 1.);
        gl_Position = projectionMatrix * viewMatrix * wp;
      }`,
    fragmentShader: /* glsl */ `
      uniform sampler2D uLight, uReflect;
      uniform float uReflectOn;
      uniform vec3 uMoon;
      varying vec4 vCol; varying vec3 vWp; varying vec4 vR;
      ${NOISE}${FOG}${MIRROR}${SCAN}${KNEE}
      // rings where drops land, as a slope
      vec2 rings(vec2 p){
        vec2 o = vec2(0.);
        for (int i = 0; i < 2; i++) {
          vec2 q = p * (1.5 + float(i) * .7) + float(i) * 13.7, c = floor(q), f = fract(q) - .5;
          float h = hash2(c + float(i) * 7.), t = fract(uTime * (.8 + .5 * h) + h * 9.);
          vec2 d = f - (vec2(hash2(c + 3.1), hash2(c + 7.7)) - .5) * .55;
          float r = max(length(d), .004);
          o += d / r * sin((r - t * .42) * 70.) * smoothstep(.075, 0., abs(r - t * .42)) * (1. - t) * step(h, .75);
        }
        return o;
      }
      void main(){
        vec2 p = vWp.xz;
        vec3 l = texture2D(uLight, p / 432. + .5).rgb;
        l = calm(l * l * 4.);
        vec3 v = normalize(cameraPosition - vWp);
        float d = distance(vWp, cameraPosition), near = smoothstep(75., 14., d);
        float street = 1. - smoothstep(.10, .16, vWp.y);
        float walk = smoothstep(.12, .16, vWp.y) * (1. - smoothstep(.3, .6, vWp.y));
        int id = int(vCol.a * 15. + .5);
        vec3 up = vec3(0., 1., 0.);
        Surf s = scan(id, up, vWp, near, 1.3);

        // worn wheel tracks, patches and stains
        float patchy = fbm(p * .35);
        vec3 alb = vCol.rgb * s.ratio * (.82 + .36 * patchy);
        if (id == 4 && vWp.y > 1.) {                      // roofing felt: lapped strips, grit, tarred repairs
          vec2 q = p / vec2(1.05, 8.4);
          q.y += hash2(vec2(floor(q.x), 3.7));
          vec2 f = fract(q);
          float seam = max(smoothstep(.030, .0, min(f.x, 1. - f.x)), smoothstep(.005, .0, min(f.y, 1. - f.y))) * near;
          float tar = smoothstep(.63, .68, noise(p * .55 + 70.) + .06 * noise(p * 6.));
          alb = vCol.rgb * (.52 + .42 * hash2(floor(q))) * (.72 + .56 * patchy) * mix(1., .55 + .9 * noise(p * 41.), near) * (1. - .55 * seam);
          alb = mix(alb, vec3(.011, .011, .013), tar * .75);
        }
        float grass = id == 13 ? 1. : 0.;
        if (id == 13) {                                   // lawn: blades close by, worn patches further off
          float blade = mix(.5, noise(p * vec2(46., 31.)) * .6 + noise(p * vec2(97., 120.)) * .4, near);
          alb = mix(vec3(.030, .046, .020), vec3(.062, .058, .034), smoothstep(.45, .75, patchy)) * (.35 + 1.5 * blade * blade);
        }

        // puddles sit in the hollows of a slow noise and leave dry islands
        float low = fbm(p * .13 + 3.7);
        float pud = smoothstep(.62 - .085 * uWet, .655 - .065 * uWet, low + (.5 - s.ratio.g * .5) * .07) * (1. - grass);
        float drain = smoothstep(.36, .60, fbm(p * vec2(.11, .11) + 21.)) * .75 + .25 * noise(p * .9 + 9.);  // where water has run off
        float damp_ = clamp((.30 + .70 * uWet) * (street + walk * .7 + .5) * mix(1., .30, drain), 0., 1.);
        damp_ = max(damp_, smoothstep(.0, .5, pud) * .9) * (1. - .7 * grass);
        float rough = mix(s.rough, .44, damp_ * .8);
        rough = mix(rough, .035, pud);
        vec3 n = normalize(mix(s.n, up, max(pud, .25 * damp_)));
        n.xz += (vec2(noise(p * 2.4 + uTime * .16), noise(p * 2.4 - uTime * .13 + 40.)) - .5) * .018 * pud;
        #ifdef HIGH
          if (uRain > .02 && d < 32.) n.xz += rings(p) * .16 * uRain * max(pud, .35 * damp_) * smoothstep(32., 8., d);
        #endif
        n = normalize(n);

        vec3 L = normalize(vec3(.35, 1., .22));
        vec3 c = knee(alb * l * mix(1., max(dot(s.n, L), 0.) / L.y, .8 * near), .5);
        c *= 1. - .48 * damp_ - .22 * pud;

        float nv = max(dot(n, v), .0);
        float fr = fresnel(nv, .035, rough * .75);
        vec3 r = calm(envAt(reflect(-v, n), max(rough, .12))) * (street + walk > .5 ? .40 : 1.);
        if (uReflectOn > .01 && vWp.y < .4) {
          vec2 uv = vR.xy / vR.w + n.xz * vec2(.42, .30) * (1. - rough * .4) + (vec2(noise(p * 7.), noise(p * 7. + 31.)) - .5) * vec2(.020, .055) * smoothstep(.1, .4, rough);
          // rough wet asphalt drags every light toward the viewer
          float k = .003 + rough * .30;
          vec3 a = texture2D(uReflect, uv).rgb * .20;
          #ifdef HIGH
            for (int i = 1; i < 5; i++) {
              float t = float(i) / 4., w = .20 * (1. - .62 * t);
              vec2 o = vec2((hash2(p * 91. + t) - .5) * .010 * rough * 4., k * t);
              a += texture2D(uReflect, uv + o).rgb * w;
              a += texture2D(uReflect, uv - o * vec2(1., .55)).rgb * w * .72;
            }
          #else
            a += (texture2D(uReflect, uv + vec2(.001, k * .5)).rgb + texture2D(uReflect, uv - vec2(.001, k * .4)).rgb) * .24;
            a += (texture2D(uReflect, uv + vec2(0., k)).rgb + texture2D(uReflect, uv - vec2(0., k * .8)).rgb) * .16;
          #endif
          r += min(a, vec3(5.)) * uReflectOn * 1.15;
        }
        float shine = clamp(.06 + .8 * damp_ + pud, 0., 1.) * (1. - .85 * grass);
        c += r * shine * (min(fr, .30 + .5 * pud) * mix(.62, 1.15, pud) + .020 * damp_ + .045 * pud);
        // moon glint
        vec3 h = normalize(uMoon + v);
        c += vec3(.35, .5, .9) * pow(max(dot(n, h), 0.), 260.) * pud * .4 * (1. - uRain);
        gl_FragColor = vec4(applyFog(c, vWp), 1.);
        ${OUT}
      }`,
  });

// Light on the street around a point, and which way it comes from: whichever
// side of the thing the baked pavement is brighter on.
const TOWARDS = /* glsl */ `
vec3 street(vec2 p){ vec3 g = textureLod(uLight, p / 432. + .5, 3.).rgb; g *= g * 4.; return g - vec3(.62, 0., .40) * max(min(g.r, g.b) - g.g, 0.); }
vec3 towards(vec2 p){
  const vec3 k = vec3(.3, .5, .2);
  vec2 e = vec2(2.4, 0.);
  float a = dot(street(p - e.xy), k), b = dot(street(p + e.xy), k), c = dot(street(p - e.yx), k), d = dot(street(p + e.yx), k);
  vec2 g = vec2(b - a, d - c) / (a + b + c + d + .01) * 3.2;
  g /= max(1., length(g));
  return normalize(vec3(g.x, .72, g.y));
}
`;

// What is behind the glass of a vehicle, traced in its own frame: x forward,
// y up, driver at z = -.37. A pane's colour says where the front seats are and
// what kind of cabin it is (cabin() in city_vehicles.py).
const CABIN = /* glsl */ `
float slab(vec3 p, vec3 b, float r){ vec3 q = abs(p) - b + r; return length(max(q, 0.)) + min(max(q.x, max(q.y, q.z)), 0.) - r; }
float sitter(vec3 p){ return min(length(p * vec3(1., .82, 1.05)) - .098, slab(p - vec3(-.02, -.43, 0.), vec3(.115, .25, .205), .11)); }
float seats(vec3 p){
  vec3 s = vec3(p.x, p.y, abs(p.z) - .37);
  float d = slab(vec3(s.x + .20 + s.y * .22, s.y + .44, s.z), vec3(.075, .30, .215), .07);
  return min(d, slab(s + vec3(.215, .035, 0.), vec3(.045, .080, .125), .04));
}
float carAt(vec3 p, bool driver){
  float d = min(seats(p), slab(vec3(p.x + 1.12 + p.y * .2, p.y + .47, p.z), vec3(.09, .28, .62), .08));
  d = min(d, slab(vec3(p.x + 1.14, p.y + .10, abs(p.z) - .38), vec3(.045, .07, .12), .04));
  d = min(d, slab(p - vec3(.86, -.50, 0.), vec3(.22, .13, .68), .08));
  vec3 w = p - vec3(.47, -.36, -.37);
  w.x -= w.y * .4;
  d = min(d, length(vec2(length(w.yz) - .165, w.x)) - .017);
  return driver ? min(d, sitter(p - vec3(-.05, -.05, -.37))) : d;
}
vec3 cabin(vec3 o, vec3 d, vec3 world, vec3 pane, float run, vec3 street){
  vec3 at = vec3((pane.r - .5) * 16., pane.g * 4., 0.);
  o -= at;
  int kind = int(pane.b * 10. + .5);                          // 0 car, 3 van, 6 bus, 8 driverless
  bool on = run >= 1.5 || kind == 8, driver = run >= 1.5;
  vec3 lo = vec3(-2.0, -.75, -.74), hi = vec3(1.55, .34, .74);
  if (kind == 3) { lo = vec3(-.36, -.95, -.90); hi = vec3(1.5, .50, .90); }
  if (kind == 6) { lo = vec3(-8.6, -1.62, -1.20); hi = vec3(1.45, .55, 1.20); }
  if (kind == 8) { lo = vec3(-1.45, -.85, -.74); hi = vec3(2.3, .42, .74); }
  vec3 e = (mix(lo, hi, step(0., d)) - o) / (d + 1e-5 * (step(0., d) * 2. - 1.));
  float end = max(min(e.x, min(e.y, e.z)), 0.), t = .015;
  bool hit = false;
  vec3 p = o, tone = vec3(.030, .031, .036);
  if (kind == 6) {
    float bay = 0.;
    for (int i = 0; i < 30; i++) {
      p = o + d * t;
      bay = floor(p.x / .84);
      vec3 q = vec3(mod(p.x, .84) - .42, p.y + .62, abs(p.z) - .74);
      float who = hash2(vec2(bay, step(0., p.z) * 3. + 1.7));
      float s = slab(vec3(q.x + .18, q.y + .28, q.z), vec3(.05, .36, .36), .05);
      if (who > .52 && p.x < -1.) s = min(s, sitter(q - vec3(-.02, .26, (who - .75) * .5)));
      float pole = max(length(vec2(mod(p.x, 1.68) - .84, abs(p.z) - .36)) - .016, p.y - .5);
      float n = min(s, pole);
      if (n < .006) { hit = true; tone = pole < s ? vec3(.75, .45, .08) : q.y > .10 || who > .52 && q.x > -.10 ? vec3(.035, .036, .045) + vec3(.06, .04, .03) * fract(who * 7.) : vec3(.06, .11, .24); break; }
      t += max(n * .8, .012);
      if (t > end) break;
    }
    if (hit) return tone * (.55 + .55 * smoothstep(-1.4, .4, p.y)) * 1.1;
    p = o + d * end;
    if (p.y > .50) return mix(vec3(.42, .41, .38), vec3(2.0, 1.9, 1.65), smoothstep(.10, .06, abs(abs(p.z) - .62)));
    if (p.y < -.95) return vec3(.10, .105, .115);
    return envAt(world, .1) * .26 + vec3(.04, .04, .036);
  }
  for (int i = 0; i < 22; i++) {
    p = o + d * t;
    float n = kind == 8 ? min(seats(p), seats(vec3(1.62 - p.x, p.yz))) : carAt(p, driver);
    if (n < .006) { hit = true; break; }
    t += max(n * .85, .012);
    if (t > end) break;
  }
  vec3 fill = street * .10 + vec3(.010, .013, .024) + (kind == 8 ? vec3(.10, .22, .26) : vec3(0.));
  if (hit) {
    if (on && kind != 8 && p.x > .52 && p.x < .72) {          // instruments and the centre screen
      float a = step(abs(p.y + .425), .045) * (step(abs(p.z), .15) + step(abs(p.z + .37), .12));
      tone += a * vec3(1.2, 3.2, 4.4) * (.6 + .4 * step(.5, fract(p.z * 24.)));
      return tone * (fill + .16);
    }
    if (driver && length((p - vec3(-.05, -.05, -.37)).xy) < .12) tone = vec3(.11, .075, .055);
    return tone * fill * 3.;
  }
  p = o + d * end;
  if (p.y < -.20 && end < 9.) return vec3(.006) + fill * .03;  // door cards and floor
  if (p.y > hi.y - .02 || (kind == 3 && p.x < lo.x + .02)) return fill * .06;
  return envAt(world, .06) * .20;                             // out through the far window
}
`;

/**
 * Cars, bins, lamps, the train: light comes from the ground lightmap under the
 * object, reflections from the neon cube map. Works batched, instanced, plain.
 */
export const propMaterial = (opts = {}) =>
  new THREE.ShaderMaterial({
    name: 'MAT_Prop',
    vertexColors: true,
    defines: { ...(opts.normals && { NORMALS: 1 }), ...(opts.cloth && { CLOTH: 1 }), ...(opts.cabin && { CABIN: 1 }) },
    uniforms: { ...AIR, ...ENV, uMoon: U.uMoon, uLight: U.uLight, uTint: { value: new THREE.Color(1, 1, 1) }, uLift: { value: opts.lift ?? 1 } },
    vertexShader: /* glsl */ `
      #include <batching_pars_vertex>
      uniform sampler2D uLight;
      varying vec4 vCol; varying vec3 vWp; varying vec3 vN; varying vec3 vL; varying float vLow;
      #ifdef CABIN
        varying vec3 vO; varying vec3 vEye; varying float vRun; varying vec3 vDir;
        ${TOWARDS}
      #endif
      void main(){
        vLow = 1.;
        #ifdef USE_COLOR_ALPHA
          vCol = color;
        #else
          vCol = vec4(color, 0.);
        #endif
        vec4 p = vec4(position, 1.);
        vec3 nn = normal;
        mat4 m = modelMatrix;
        #ifdef USE_BATCHING
          m = m * getBatchingMatrix(getIndirectIndex(gl_DrawID));
          vLow = position.y;
          #ifdef USE_BATCHING_COLOR
            // alpha: share of a turn of the wheels, + 2 with a driver (Batch.drive)
            int cw = textureSize(batchingColorTexture, 0).x, ci = int(getIndirectIndex(gl_DrawID));
            float run = texelFetch(batchingColorTexture, ivec2(ci % cw, ci / cw), 0).a;
            int part = int(color.a * 15. + .5);
            if (part == 9 || part == 11) {
              vec2 axle = vec2((uv.x - .5) * 16., 1. - uv.y);
              float a = -6.28319 * mod(run, 1.);
              mat2 r = mat2(cos(a), sin(a), -sin(a), cos(a));
              p.xy = axle + r * (p.xy - axle);
              nn.xy = r * nn.xy;
            }
            #ifdef CABIN
              vRun = run;
              vO = p.xyz;
              vEye = (cameraPosition - m[3].xyz) * mat3(m);
            #endif
          #endif
        #endif
        #ifdef USE_INSTANCING
          m = m * instanceMatrix;
        #endif
        #ifdef USE_BATCHING_COLOR
          vCol.rgb *= mix(vec3(1.), getBatchingColor(getIndirectIndex(gl_DrawID)), step(.98, min(color.r, color.b)));
        #endif
        #ifdef USE_INSTANCING_COLOR
          vCol.rgb *= mix(vec3(1.), instanceColor, step(.98, min(color.r, color.b)));
        #endif
        #ifdef NORMALS
          vN = mat3(m) * nn;
        #else
          vN = vec3(0.);
        #endif
        vec3 o = m[3].xyz;
        vec3 g = textureLod(uLight, o.xz / 432. + .5, 3.).rgb;
        vL = g * g * 4. * exp(-max(o.y - .3, 0.) * .06);
        #ifdef CABIN
          vDir = towards(o.xz);
        #endif
        vec4 wp = m * p;
        vWp = wp.xyz;
        gl_Position = projectionMatrix * viewMatrix * wp;
      }`,
    fragmentShader: /* glsl */ `
      uniform vec3 uMoon, uTint; uniform float uLift;
      varying vec4 vCol; varying vec3 vWp; varying vec3 vN; varying vec3 vL; varying float vLow;
      ${NOISE}${FOG}${MIRROR}
      #ifdef CABIN
        varying vec3 vO; varying vec3 vEye; varying float vRun; varying vec3 vDir;
        ${CABIN}
      #endif
      void main(){
        #ifdef NORMALS
          vec3 n = vN / max(length(vN), 1e-4) * (gl_FrontFacing ? 1. : -1.);   // slivers have no normal
        #else
          vec3 n = facet(vWp);
        #endif
        vec3 v = normalize(cameraPosition - vWp);
        int id = int(vCol.a * 15. + .5);
        float rough = id == 0 ? .16 : id == 12 || id == 11 ? .30 : id == 10 ? .04 : id == 8 ? .62 : .78;
        float f0 = id == 12 || id == 11 ? .45 : id == 10 ? .06 : .05;
        float d = distance(vWp, cameraPosition);
        #ifndef CLOTH
          // rain standing in beads on paint and metal
          float bead = uWet * smoothstep(9., 2., d) * smoothstep(-.05, .5, n.y);
          if (bead > .01) n = normalize(n + (vec3(noise(vWp.xz * 150.), noise(vWp.zy * 150.), noise(vWp.xy * 150.)) - .5) * .09 * bead);
        #endif
        vec3 alb = vCol.rgb * uTint;
        vec3 l = vec3(.055, .075, .150) * (.65 + .35 * n.y) + vec3(.10, .16, .30) * max(dot(n, uMoon), 0.) * (1. - uRain) + uBolt * vec3(.8, .9, 1.2);
        #ifdef CABIN
          l += vL * (.10 + .20 * max(n.y, 0.) + .36 * max(dot(n, vDir), 0.) + .05 * max(-n.y, 0.));   // from the brighter side of the street
        #else
          l += vL * (.16 + .34 * max(n.y, 0.) + .15 * (1. - abs(n.y)) + .06 * max(-n.y, 0.));
        #endif
        float low = mix(.34, 1., smoothstep(-.05, .85, vLow));       // little light reaches down by the road
        vec3 c = alb * l * uLift * low * (id == 0 ? .72 : 1.);
        float nv = max(dot(n, v), 0.);
        vec3 r = reflect(-v, n);
        #ifdef CABIN
          if (id == 10 && vCol.g > .2) c = d < 60. ? cabin(vO, normalize(vO - vEye), -v, vCol.rgb, vRun, vL) * (1. - fresnel(nv, .06, 0.)) : vCol.b > .5 && vCol.b < .7 ? vec3(.34, .32, .27) : vec3(.006, .007, .010);
        #else
          if (id == 10 && vCol.g > .2) c = vCol.b > .5 && vCol.b < .7 ? vec3(.34, .32, .27) : vec3(.006, .007, .010);
        #endif
        // the street lamp overhead, as a highlight
        c += vL * pow(max(r.y, 0.), mix(90., 6., rough)) * mix(.9, .03, rough) * .22;
        c += envAt(r, rough) * mix(vec3(1.), alb * 1.8 + .2, step(.2, f0)) * fresnel(nv, f0, rough) * (1.25 - rough) * mix(.6, 1., low);
        if (id == 0 || id == 10) c += envAt(r, .03) * fresnel(nv, .06, .0) * (id == 0 ? .8 : 1.6);   // lacquer and glass
        gl_FragColor = vec4(applyFog(c, vWp), 1.);
        ${OUT}
      }`,
  });

/**
 * People. Bones and clothes colours of each person are one row of `bones`
 * (game/people.js); the street light comes from the ground lightmap, and which
 * way it falls from how that lightmap changes around their feet.
 */
export const peopleMaterial = (bones, high) =>
  new THREE.ShaderMaterial({
    name: 'MAT_People',
    defines: high ? { HIGH: 1 } : {},
    uniforms: { ...AIR, ...ENV, uMoon: U.uMoon, uLight: U.uLight, uBones: { value: bones } },
    vertexShader: /* glsl */ `
      #include <batching_pars_vertex>
      uniform sampler2D uLight; uniform highp sampler2D uBones;
      attribute vec2 aTone; attribute vec4 aJoint; attribute vec4 aWeight;
      varying vec3 vWp; varying vec3 vN; varying vec3 vO; varying vec3 vL; varying vec3 vDir; varying vec4 vPal; varying vec3 vBit;
      ${TOWARDS}
      void main(){
        float id = getIndirectIndex(gl_DrawID);
        int row = int(id);
        vec4 a = vec4(0.), b = vec4(0.), c = vec4(0.);
        for (int i = 0; i < 4; i++) {
          float w = aWeight[i];
          if (w < .002) continue;
          int j = int(aJoint[i] + .5) * 3;
          a += w * texelFetch(uBones, ivec2(j, row), 0);
          b += w * texelFetch(uBones, ivec2(j + 1, row), 0);
          c += w * texelFetch(uBones, ivec2(j + 2, row), 0);
        }
        vec4 p = vec4(position.xyz * 2., 1.);
        vec3 at = getBatchingMatrix(id)[3].xyz;
        vec3 q = vec3(dot(a, p), dot(b, p), dot(c, p));
        vN = vec3(dot(a.xyz, normal), dot(b.xyz, normal), dot(c.xyz, normal));
        vWp = q + at;
        vO = p.xyz;
        vBit = vec3(aTone.x, aTone.y / 160., q.y);
        vPal = texelFetch(uBones, ivec2(69 + int(aTone.x + .5), row), 0);
        vL = street(at.xz) * exp(-max(at.y - .3, 0.) * .06);
        vDir = towards(at.xz);
        gl_Position = projectionMatrix * viewMatrix * vec4(vWp, 1.);
      }`,
    fragmentShader: /* glsl */ `
      uniform vec3 uMoon;
      varying vec3 vWp; varying vec3 vN; varying vec3 vO; varying vec3 vL; varying vec3 vDir; varying vec4 vPal; varying vec3 vBit;
      ${NOISE}${FOG}${MIRROR}
      void main(){
        int id = int(vBit.x + .5);                    // see SLOTS in game/people.js
        vec3 n = normalize(vN);
        vec3 v = normalize(cameraPosition - vWp);
        vec3 alb = vPal.rgb;
        float rough = vPal.a, d = distance(vWp, cameraPosition);
        bool cloth = id == 2 || id == 3 || id == 4 || id == 6;
        if (cloth) alb = mix(vec3(dot(alb, vec3(.3, .59, .11))), alb, .78) * .8;
        else if (id == 0) alb *= .74;
        #ifdef HIGH
          float near = smoothstep(15., 4., d);
          if (near > .01) {
            if (cloth) {
              // creases the thinned mesh lost, and the weave
              vec3 q = vO * vec3(1., .6, 1.);
              float h = noise(q.xy * 13. + q.z * 9.) * .6 + noise(q.zy * 24. + q.x * 17.) * .3 + noise(q.xy * 52. + q.z * 40.) * .07;
              vec3 px = dFdx(vWp), py = dFdy(vWp), r1 = cross(py, n), r2 = cross(n, px);
              float det = dot(px, r1);
              vec3 g = sign(det) * (dFdx(h) * r1 + dFdy(h) * r2) * .034 * near;
              n = normalize(abs(det) * n - g + 1e-9);
              float fine = smoothstep(3.2, 1.2, d);
              alb *= 1.06 - .22 * h + fine * .16 * (noise(vO.xy * 520.) * noise(vO.zy * 520.) - .25);
            } else if (id == 1) alb *= 1. - near * (.45 - .9 * noise(vec2(atan(vO.x, vO.z + .01) * 46., vO.y * 14.)) * noise(vec2(atan(vO.x, vO.z + .01) * 90., vO.y * 5.) + 7.));
            else if (id == 0) alb *= mix(vec3(1.), mix(vec3(1.08, .93, .88), vec3(.94, .97, .95), noise(vO.xy * 34. + vO.z * 30.)), near);
          }
        #endif
        rough *= 1. - .35 * uWet * max(n.y, 0.) * step(.1, uRain);
        float nv = max(dot(n, v), 0.);
        float soft = id == 0 ? .38 : .14;
        float nl = max((dot(n, vDir) + soft) / (1. + soft), 0.);
        float shade = vBit.y * mix(.5, 1., smoothstep(-.05, .75, vBit.z));
        vec3 l = vec3(.055, .075, .150) * (.65 + .35 * n.y) + vec3(.10, .16, .30) * max(dot(n, uMoon), 0.) * (1. - uRain) + uBolt * vec3(.8, .9, 1.2);
        l += vL * (.13 + .56 * nl + .07 * max(-n.y, 0.));
        if (id == 0) l += vL * vec3(.13, .035, .015) * smoothstep(.0, .3, nl) * smoothstep(.75, .3, nl);      // light carried under the skin
        vec3 c = alb * l * 1.55 * shade;
        vec3 h = normalize(vDir + v);
        c += vL * pow(max(dot(n, h), 0.), mix(120., 7., rough)) * mix(.55, .015, rough) * shade * (id == 1 ? .4 : cloth ? .25 + .5 * (1. - rough) : .7);
        c += envAt(reflect(-v, n), rough) * fresnel(nv, .04, rough) * (1.15 - rough) * shade;
        if (cloth) c += (alb * .5 + .02) * vL * pow(1. - nv, 3.) * .5 * shade;                                // lint catches light at the edge
        if (id == 11) c += alb * vL * .5;                                                                      // reflective tape
        if (id == 12) c = alb * 1.25;
        gl_FragColor = vec4(applyFog(c, vWp), 1.);
        ${OUT}
      }`,
  });

export const propGlowMaterial = () =>
  new THREE.ShaderMaterial({
    name: 'MAT_PropGlow',
    vertexColors: true,
    uniforms: { ...AIR, uTint: { value: new THREE.Color(1, 1, 1) }, uGain: { value: 1 } },
    vertexShader: /* glsl */ `
      #include <batching_pars_vertex>
      attribute vec2 uv1;
      varying vec3 vCol; varying vec3 vWp;
      void main(){
        vCol = color.rgb * uv1.x;
        vec4 p = vec4(position, 1.);
        #ifdef USE_BATCHING
          p = getBatchingMatrix(getIndirectIndex(gl_DrawID)) * p;
        #endif
        #ifdef USE_BATCHING_COLOR
          int cw = textureSize(batchingColorTexture, 0).x, ci = int(getIndirectIndex(gl_DrawID));
          vec4 tone = texelFetch(batchingColorTexture, ivec2(ci % cw, ci / cw), 0);
          vCol *= tone.rgb * (color.r > .9 && color.g < .15 ? tone.a : 1.);   // brake lights
        #endif
        #ifdef USE_INSTANCING
          p = instanceMatrix * p;
        #endif
        vec4 wp = modelMatrix * p;
        vWp = wp.xyz;
        gl_Position = projectionMatrix * viewMatrix * wp;
      }`,
    fragmentShader: /* glsl */ `
      uniform vec3 uTint; uniform float uGain;
      varying vec3 vCol; varying vec3 vWp;
      ${FOG}
      void main(){ vec3 c = vCol * uTint * uGain; gl_FragColor = vec4(mix(applyFog(c, vWp), c, .4), 1.); ${OUT} }`,
  });

/** Advertising screens: the picture up close, its diodes when you touch it. */
export const screenMaterial = (map, cols, rows) =>
  new THREE.ShaderMaterial({
    name: 'MAT_Screen',
    uniforms: { ...AIR, uMap: { value: map }, uGrid: { value: new THREE.Vector2(cols, rows) } },
    vertexShader: /* glsl */ `
      attribute vec3 aCell;
      varying vec2 vUv; varying vec3 vWp; varying vec3 vCell;
      void main(){ vUv = uv; vCell = aCell; vWp = (modelMatrix * vec4(position, 1.)).xyz; gl_Position = projectionMatrix * viewMatrix * vec4(vWp, 1.); }`,
    fragmentShader: /* glsl */ `
      uniform sampler2D uMap; uniform vec2 uGrid;
      varying vec2 vUv; varying vec3 vWp; varying vec3 vCell;
      ${NOISE}${FOG}
      vec3 slide(float i, vec2 q){
        float k = mod(i, uGrid.x * uGrid.y);
        vec2 c = vec2(mod(k, uGrid.x), floor(k / uGrid.x));
        return texture2D(uMap, vec2(c.x + q.x, uGrid.y - 1. - c.y + q.y) / uGrid).rgb;
      }
      void main(){
        // a new advert every nine seconds, wiped in by columns
        float t = uTime / 9. + vCell.x * .37, i = floor(t) + vCell.x * 3., f = fract(t) * 9.;
        vec2 q = clamp(vUv, .002, .998);
        float col = floor(q.x * 14.);
        float tear = step(.988, hash(floor(uTime * 11.) + vCell.x * 7.)) * step(.7, noise(vec2(q.y * 9., uTime * 20.))) * .03;
        q.x = clamp(q.x + tear, .002, .998);
        vec3 c = mix(slide(i + vCell.y - 1., q), slide(i + vCell.y, q), smoothstep(0., .12, f - .35 - .03 * col));
        c = c * c * 1.0;
        // diodes, only where they are larger than a pixel
        vec2 g = vUv * vCell.z * vec2(16., 9.), fw = fwidth(g);
        float led = smoothstep(.9, .35, max(fw.x, fw.y));
        vec2 e = abs(fract(g) - .5);
        c *= mix(1., 1.9 * smoothstep(.5, .28, max(e.x, e.y)), led);
        c *= 1.55 * (.96 + .04 * sin(uTime * 60. + vUv.y * 30.));
        gl_FragColor = vec4(mix(applyFog(c, vWp), c, .4), 1.);
        ${OUT}
      }`,
  });

/** Wheat-pasted paper under street light: creased, torn and damp. */
export const paperMaterial = (map) =>
  new THREE.ShaderMaterial({
    name: 'MAT_Paper',
    transparent: false,
    uniforms: { ...AIR, uMap: { value: map }, uLight: U.uLight, uMark: { value: -1 } },
    vertexShader: /* glsl */ `
      attribute vec4 aSheet;
      uniform sampler2D uLight;
      varying vec2 vUv; varying vec2 vQ; varying vec3 vWp; varying vec4 vS; varying vec3 vL;
      void main(){
        vUv = uv; vQ = aSheet.xy; vS = aSheet;
        vWp = position;
        vec3 g = textureLod(uLight, position.xz / 432. + .5, 3.).rgb;
        vL = g * g * 4.;
        gl_Position = projectionMatrix * viewMatrix * vec4(position, 1.);
      }`,
    fragmentShader: /* glsl */ `
      uniform sampler2D uMap; uniform float uMark;
      varying vec2 vUv; varying vec2 vQ; varying vec3 vWp; varying vec4 vS; varying vec3 vL;
      ${NOISE}${FOG}
      void main(){
        vec2 q = vQ * vec2(1., 1.35) * 3. + vS.z * 17.;
        // ragged edge, with a corner gone on some sheets
        vec2 e = min(vQ, 1. - vQ);
        float edge = min(e.x, e.y * 1.35) - .012 * noise(q * 9.);
        float corner = length(max(vec2(.16) - (fract(vS.z * 7.) > .5 ? vQ : vec2(1. - vQ.x, vQ.y)), 0.));
        if (edge < .002 || corner > .13 + .08 * noise(q * 5.) && fract(vS.z * 13.) > .55) discard;
        vec3 c = texture2D(uMap, vUv).rgb;
        float a = noise(q * 1.7), b = noise(q * vec2(6., 1.4) + 5.);
        float crease = 1. + (a - .5) * .28 + (smoothstep(.47, .5, b) - smoothstep(.5, .53, b)) * .22;
        c *= crease * (1. - .30 * smoothstep(.6, .9, noise(q * .8 + 30.)));
        c = mix(c, vec3(.42, .38, .33), smoothstep(.028, .004, edge) * .6);           // bare fibre
        float drip = uWet * smoothstep(.5, .75, noise(vec2(q.x * 9., q.y * .8 + uTime * .02)));
        c *= 1. - .25 * uWet - .15 * drip;
        c *= vec3(.10, .11, .15) + vL * .30 + vec3(1., .82, .60) * .16 + uBolt;
        c *= 1. + .25 * step(abs(vS.w - uMark), .1) * (.5 + .5 * sin(uTime * 3.));
        gl_FragColor = vec4(applyFog(c, vWp), 1.);
        ${OUT}
      }`,
  });

export const skyMaterial = (clouds) =>
  new THREE.ShaderMaterial({
    name: 'MAT_Sky',
    side: THREE.BackSide,
    depthWrite: false,
    defines: clouds ? { CLOUDS: 1 } : {},
    uniforms: { ...AIR, uMoon: U.uMoon },
    vertexShader: /* glsl */ `
      varying vec3 vD;
      void main(){
        vD = position;
        vec4 p = projectionMatrix * mat4(mat3(viewMatrix)) * vec4(position, 1.);
        gl_Position = p.xyww;
      }`,
    fragmentShader: /* glsl */ `
      uniform vec3 uMoon;
      varying vec3 vD;
      ${NOISE}${FOG}
      void main(){
        vec3 d = normalize(vD);
        vec3 c = skyBase(d.y);
        float m = dot(d, uMoon), clear = 1. - uRain;
        if (clear > .02) {
          vec3 a = normalize(cross(vec3(0, 1, 0), uMoon)), b = cross(uMoon, a);
          vec2 q = vec2(dot(d, a), dot(d, b)) / .050;
          float r = length(q);
          float disc = (1. - smoothstep(.96, 1.0, r)) * step(0., m);
          vec3 s = d * 190.; vec3 id = floor(s);
          float h = fract(sin(dot(id, vec3(12.98, 78.23, 37.72))) * 43758.54);
          float st = step(.9970, h) * smoothstep(.55, .0, length(fract(s) - .5)) * smoothstep(.06, .4, d.y);
          vec3 k = st * (.5 + .5 * sin(uTime * (1. + 3. * fract(h * 917.)) + h * 99.)) * vec3(.75, .85, 1.) * (1. - disc);
          k += vec3(.16, .25, .52) * pow(max(m, 0.), 90.) * .45 + vec3(.07, .11, .26) * pow(max(m, 0.), 9.) * .45;
          float mare = smoothstep(.42, .62, fbm(q * 1.7 + 4.)) * .34 + smoothstep(.55, .7, fbm(q * 4.2 + 11.)) * .14;
          float shade = 1. - .45 * smoothstep(-.4, 1.1, q.x * .7 - q.y * .5);
          c += k * clear;
          c = mix(c, vec3(1.05, 1.10, 1.22) * (1. - mare) * shade, disc * clear);
        }
        #ifdef CLOUDS
          float y = max(d.y, .02);
          vec2 p = d.xz / (y + .16) * 1.15;
          float n = fbm(p + uTime * .010) ;
          float n2 = fbm(p + uMoon.xz * .16 + uTime * .010);
          float k = smoothstep(mix(.46, .16, uRain), mix(.74, .55, uRain), n) * smoothstep(.0, .2, d.y);
          float edge = clamp((n - n2) * 5. + .32, 0., 1.);
          vec3 cc = mix(vec3(.012, .020, .055), vec3(.09, .13, .27), edge) + vec3(.35, .46, .78) * edge * pow(max(m, 0.), 14.) * .8;
          // rain clouds carry the city's own light on their undersides
          vec3 rc = mix(vec3(.016, .022, .036), vec3(.070, .078, .098), n * 1.2 - .1) * (1.1 - .6 * d.y);
          cc = mix(cc, rc, uRain) + uBolt * vec3(.8, .9, 1.3) * n;
          c = mix(c, cc, k * .82);
        #endif
        gl_FragColor = vec4(c, 1.);
        ${OUT}
      }`,
  });

/** Falling rain: streaks in a box that wraps round the camera. */
export const rainMaterial = () =>
  new THREE.ShaderMaterial({
    name: 'MAT_Rain',
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
    defines: { ROOMS },
    uniforms: { ...AIR, uWind: U.uWind, uVel: { value: new THREE.Vector3() }, uRooms: U.uRooms, uRoomTop: U.uRoomTop },
    vertexShader: /* glsl */ `
      attribute vec4 aSeed;
      uniform float uTime, uRain; uniform vec2 uWind; uniform vec3 uVel;
      uniform vec4 uRooms[ROOMS]; uniform float uRoomTop[ROOMS];
      varying vec2 vUv; varying float vA; varying vec3 vWp;
      const vec3 BOX = vec3(34., 26., 34.);
      void main(){
        vUv = uv;
        vec3 fall = vec3(uWind.x, -26. - 9. * aSeed.w, uWind.y);
        vec3 c = aSeed.xyz * BOX + fall * uTime;
        c = mod(c - cameraPosition + BOX * .5, BOX) - BOX * .5 + cameraPosition;
        vec3 dir = normalize(fall - uVel * .55);
        vec3 side = normalize(cross(dir, cameraPosition - c));
        float d = distance(c, cameraPosition);
        float len = .42 + .5 * aSeed.w + length(uVel) * .012;
        vec3 p = c + dir * (uv.y - .5) * len + side * (uv.x - .5) * (.008 + d * .0011);
        vWp = p;
        vA = step(aSeed.w * .98 + .01, uRain) * smoothstep(.6, 2.5, d) * (1. - smoothstep(12., 17., d)) * step(0., p.y);
        // it does not rain indoors
        for (int i = 0; i < ROOMS; i++) {
          vec4 r = uRooms[i];
          if (c.y < uRoomTop[i] && c.x > r.x && c.x < r.z && c.z > r.y && c.z < r.w) vA = 0.;
        }
        gl_Position = projectionMatrix * viewMatrix * vec4(p, 1.);
      }`,
    fragmentShader: /* glsl */ `
      varying vec2 vUv; varying float vA; varying vec3 vWp;
      ${FOG}
      void main(){
        float a = (1. - abs(vUv.x * 2. - 1.)) * smoothstep(0., .5, vUv.y) * smoothstep(1., .7, vUv.y) * vA;
        vec3 c = vec3(.10, .13, .20) + hazeAt(vWp.xz) * exp(-vWp.y * .03) * .30 + uBolt;
        gl_FragColor = vec4(c * a * .60, 1.);
        ${OUT}
      }`,
  });

/**
 * The avatar: GGX surface with an object-space normal map (carried through the
 * skin matrix, so no tangents are needed), packed AO/roughness/metal, and the
 * few street lights and signs nearest to the avatar.
 */
export const heroMaterial = ({ map, glow, normal, orm }, lights = 4) =>
  new THREE.ShaderMaterial({
    name: 'MAT_Hero',
    defines: { NL: lights },
    uniforms: {
      ...AIR,
      ...ENV,
      uMap: { value: map },
      uGlow: { value: glow },
      uNormal: { value: normal },
      uOrm: { value: orm },
      uMoon: U.uMoon,
      uBounce: { value: new THREE.Color(0.2, 0.16, 0.12) },
      uL: { value: Array.from({ length: lights }, () => new THREE.Vector3(0, -99, 0)) },
      uC: { value: Array.from({ length: lights }, () => new THREE.Vector3()) },
      uPulse: { value: 1 },
      uFade: { value: 1 },
    },
    vertexShader: /* glsl */ `
      #include <common>
      #include <skinning_pars_vertex>
      varying vec2 vUv; varying vec3 vWp; varying vec3 vA; varying vec3 vB; varying vec3 vC;
      void main(){
        vUv = uv;
        #include <beginnormal_vertex>
        #include <skinbase_vertex>
        #include <skinnormal_vertex>
        #include <begin_vertex>
        #include <skinning_vertex>
        mat3 rot = mat3(modelMatrix);
        #ifdef USE_SKINNING
          rot = rot * mat3(skinMatrix);
        #endif
        vA = rot[0]; vB = rot[1]; vC = rot[2];
        vec4 wp = modelMatrix * vec4(transformed, 1.);
        vWp = wp.xyz;
        gl_Position = projectionMatrix * viewMatrix * wp;
      }`,
    fragmentShader: /* glsl */ `
      uniform sampler2D uMap, uGlow, uNormal, uOrm;
      uniform vec3 uMoon, uBounce, uL[NL], uC[NL]; uniform float uPulse, uFade;
      varying vec2 vUv; varying vec3 vWp; varying vec3 vA; varying vec3 vB; varying vec3 vC;
      ${NOISE}${FOG}${MIRROR}
      vec3 lit(vec3 n, vec3 v, vec3 l, vec3 alb, vec3 f0, float r){
        float nl = max(dot(n, l), 0.);
        vec3 h = normalize(l + v);
        float nh = max(dot(n, h), 0.), nv = max(dot(n, v), .05), a = r * r, a2 = a * a;
        float d = nh * nh * (a2 - 1.) + 1.;
        float k = (r + 1.) * (r + 1.) / 8.;
        float g = .25 / ((nl * (1. - k) + k) * (nv * (1. - k) + k));
        vec3 f = f0 + (1. - f0) * pow(1. - max(dot(h, v), 0.), 5.);
        return (alb + f * min(a2 / (d * d) * g, 5.)) * nl;
      }
      void main(){
        // screen-door fade keeps the camera usable when backed into a wall
        if (uFade < .99 && hash2(floor(gl_FragCoord.xy)) > uFade) discard;
        vec3 t = texture2D(uNormal, vUv).xyz * 2. - 1.;       // authored Z-up, runtime is Y-up
        vec3 n = normalize(vA * t.x + vB * t.z - vC * t.y);
        vec3 v = normalize(cameraPosition - vWp);
        vec3 orm = texture2D(uOrm, vUv).rgb;
        vec3 base = texture2D(uMap, vUv).rgb;
        float g = texture2D(uGlow, vUv).r;
        float r = clamp(orm.g * mix(.96, .80, uWet), .08, 1.);  // damp from the rain
        vec3 f0 = mix(vec3(.045), base, orm.b), alb = base * (1. - orm.b);
        // woven cloth between the plates: a fine diagonal twill, seen only up close
        float cloth = (1. - orm.b) * smoothstep(.40, .62, orm.g) * (1. - g);
        vec2 tw = vUv * 900.;
        float fine = 1. - smoothstep(.25, .9, max(fwidth(tw.x), fwidth(tw.y)));
        float thread = sin((tw.x + tw.y) * 3.14159) * fine;
        n = normalize(n + (vA * .5 + vB * .5) * cos((tw.x + tw.y) * 3.14159) * fine * cloth * .16);
        alb *= 1. + thread * cloth * .22;
        // rain stands in beads on the hard parts
        vec2 dr = vUv * 170.; vec2 di = floor(dr), df = fract(dr) - .5;
        float bead = step(.72, hash2(di)) * smoothstep(.30, .12, length(df - (hash2(di + 7.) - .5) * .4)) * uWet * (1. - cloth) * (1. - smoothstep(.2, .7, max(fwidth(dr.x), fwidth(dr.y))));
        r = mix(r, .10, bead * .8);
        float ao = orm.r, nv = max(dot(n, v), 0.);
        vec3 sky = vec3(.20, .28, .52);
        vec3 c = alb * ao * (sky * (.75 + .55 * n.y) + uBounce * (1.15 - .75 * n.y)) * 1.12;
        c += lit(n, v, normalize(uMoon), alb, f0, r) * vec3(.80, 1.08, 1.8) * mix(1., ao, .5) * mix(1.5, .5, uRain) + uBolt * alb * max(n.y + .4, 0.);
        for (int i = 0; i < NL; i++) {
          vec3 d = uL[i] - vWp;
          float q = dot(d, d);
          c += lit(n, v, d * inversesqrt(q), alb, f0, r) * uC[i] / (q + 2.) * mix(1., ao, .5);
        }
        // the lit street seen in the suit: cool above, warm band at the horizon
        vec3 e = reflect(-v, n);
        vec3 env = mix(uBounce * 1.3 + .02, sky * .55, smoothstep(-.35, .45, e.y));
        env += (uBounce * 1.6 + vec3(.05, .03, .08)) * exp(-e.y * e.y * 14.);
        if (uEnvOn > 0.) env = env * .55 + min(textureLod(uEnv, e, r * 5.).rgb, 1.5) * .7;
        c += env * (f0 + (max(vec3(1. - r), f0) - f0) * pow(1. - nv, 5.) * .7) * ao * (1.4 - r);
        c += vec3(.20, .34, .70) * pow(1. - nv, 3.5) * ao * .16;   // hazy night air behind the silhouette
        c += (alb * .8 + .005) * (sky * .6 + uBounce) * pow(1. - nv, 2.2) * cloth * ao;   // loose fibres catch light at the edge
        c /= 1. + .55 * max(c.r, max(c.g, c.b));                      // cloth never burns out under a lamp
        float beat = .86 + .14 * sin(uTime * 2.2 - vWp.y * 3.);
        c = mix(c, vec3(.18, .92, 1.08) * (1.45 * uPulse) * beat, g);
        gl_FragColor = vec4(c, 1.);
        ${OUT}
      }`,
  });

/** Web line: three fibres twisted round each other, tied with cross threads. */
export const webMaterial = () =>
  new THREE.ShaderMaterial({
    name: 'MAT_Tether',
    side: THREE.DoubleSide,
    transparent: true,
    depthWrite: false,
    uniforms: { uAlpha: { value: 1 }, uLen: { value: 10 } },
    vertexShader: /* glsl */ `
      varying vec2 vUv;
      void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }`,
    fragmentShader: /* glsl */ `
      uniform float uAlpha, uLen;
      varying vec2 vUv;
      void main(){
        float y = vUv.y * 2. - 1., s = vUv.x * uLen, w = max(fwidth(y) * 1.1, .10), a = 0., hi = 0.;
        float open = .50 + .35 * smoothstep(uLen - 1.6, uLen, s);     // fibres part where they grip
        for (int i = 0; i < 3; i++) {
          float p = s * 4.2 + float(i) * 2.094;
          float k = 1. - smoothstep(0., w, abs(y - open * sin(p)));
          a = max(a, k * (.72 + .28 * cos(p)));
          hi = max(hi, k * smoothstep(.2, 1., cos(p)));
        }
        float tie = 1. - smoothstep(0., max(fwidth(s) * 1.2, .025), abs(fract(s * 1.4 + y * .25) - .5) / 1.4);
        a = max(a, tie * step(abs(y), open) * .6);
        gl_FragColor = vec4(mix(vec3(.42, .72, .92), vec3(1.25, 1.75, 1.95), hi), a * uAlpha);
        ${OUT}
      }`,
  });

/** Glowing ribbon used by the tether and scarf edges. */
export const ribbonMaterial = (color, gain = 1) =>
  new THREE.ShaderMaterial({
    name: 'MAT_Ribbon',
    side: THREE.DoubleSide,
    transparent: true,
    depthWrite: false,
    uniforms: { uColor: { value: new THREE.Color(color) }, uGain: { value: gain }, uAlpha: { value: 1 } },
    vertexShader: /* glsl */ `
      varying vec2 vUv;
      void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }`,
    fragmentShader: /* glsl */ `
      uniform vec3 uColor; uniform float uGain, uAlpha;
      varying vec2 vUv;
      void main(){
        float e = 1. - abs(vUv.y * 2. - 1.);
        gl_FragColor = vec4(uColor * uGain * (.6 + 1.4 * smoothstep(.45, 1., e)), smoothstep(0., .45, e) * uAlpha);
        ${OUT}
      }`,
  });

/** Projected panel: scanlines, flicker, CRT open and collapse on uOpen. */
export const hologramMaterial = (map, opts = {}) =>
  new THREE.ShaderMaterial({
    name: 'MAT_Hologram',
    transparent: true,
    depthWrite: false,
    side: THREE.DoubleSide,
    uniforms: { uTime: U.uTime, uMap: { value: map }, uOpen: { value: opts.open ?? 0 }, uGain: { value: opts.gain ?? 1 }, uBack: { value: opts.back ?? 0.5 } },
    vertexShader: /* glsl */ `
      uniform float uOpen;
      varying vec2 vUv;
      void main(){
        vUv = uv;
        vec3 p = position;
        // tube power-off: squash to a line, then the line to a dot
        p.y *= max(.006, smoothstep(.35, 1., uOpen));
        p.x *= smoothstep(0., .35, uOpen);
        gl_Position = projectionMatrix * modelViewMatrix * vec4(p, 1.);
      }`,
    fragmentShader: /* glsl */ `
      uniform sampler2D uMap; uniform float uTime, uOpen, uGain, uBack;
      varying vec2 vUv;
      ${NOISE}
      void main(){
        float tear = step(.985, hash(floor(uTime * 9.) + floor(vUv.y * 14.))) * .02;
        vec2 uv = vUv + vec2(tear, 0.);
        vec4 t = texture2D(uMap, uv);
        float ca = .0016;
        t.r = texture2D(uMap, uv + vec2(ca, 0.)).r;
        float scan = .82 + .18 * sin(vUv.y * 620. - uTime * 5.);
        float sweep = smoothstep(.06, 0., abs(fract(vUv.y + uTime * .16) - .5)) * .12;
        float flick = .93 + .07 * hash(floor(uTime * 24.));
        float white = 1. - smoothstep(.35, .95, uOpen);
        vec3 c = t.rgb * scan * flick * uGain + vec3(.1, .6, .7) * sweep;
        c = mix(c, vec3(.75, 1.3, 1.4) * 1.8, white);
        float a = mix(max(uBack, max(t.r, max(t.g, t.b))), 1., white) * smoothstep(0., .06, uOpen);
        gl_FragColor = vec4(c, a);
        ${OUT}
      }`,
  });

/** Hologram made of light points: loose sparks over the projector that gather
 *  into a figure (uOpen 0 to 1). uDrop is how far below the figure the lens is. */
export const holoPointMaterial = () =>
  new THREE.ShaderMaterial({
    name: 'MAT_HoloPoints',
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
    uniforms: { uTime: U.uTime, uOpen: { value: 0 }, uDrop: { value: 1 }, uPx: { value: 900 } },
    vertexShader: /* glsl */ `
      attribute vec2 aSeed;
      uniform float uTime, uOpen, uDrop, uPx;
      varying vec3 vC;
      float hash(float n){ return fract(sin(n) * 43758.5453); }
      void main(){
        // sparks climb from the lens in a loose spiral and fade as they rise
        float h = fract(aSeed.x + uTime * (.05 + .05 * aSeed.y));
        float a = aSeed.y * 6.2832 + h * 3. + uTime * .3, r = .10 + .28 * h;
        vec3 loose = vec3(cos(a) * r, h * uDrop * 1.15 - uDrop, sin(a) * r);
        float k = smoothstep(aSeed.y * .45, aSeed.y * .45 + .55, uOpen);
        vec3 p = mix(loose, position, k * step(.06, aSeed.x));
        // a line of the picture slips now and then
        float row = floor(position.y * 12.) + floor(uTime * 8.) * 7.;
        p.x += (step(.985, hash(row)) * .06 + .004 * sin(uTime * 9. + position.y * 30.)) * k;
        vec4 mv = modelViewMatrix * vec4(p, 1.);
        gl_Position = projectionMatrix * mv;
        gl_PointSize = clamp(uPx * mix(.013, .017, aSeed.x) / -mv.z, 1.6, 16.);
        float sweep = smoothstep(.10, 0., abs(fract(uTime * .22) * 1.6 - .8 - position.y)) * k;
        float dim = mix((1. - h) * .55 * step(aSeed.x, .34), .62 + .38 * hash(aSeed.x * 91. + floor(uTime * 6.)), k);
        vC = mix(vec3(.16, .82, 1.), vec3(1., .30, .62), step(.90, hash(aSeed.x * 37.)) * .8) * (dim * 1.25 + sweep * .9);
      }`,
    fragmentShader: /* glsl */ `
      varying vec3 vC;
      void main(){
        float d = length(gl_PointCoord - .5) * 2.;
        gl_FragColor = vec4(vC * smoothstep(1., .25, d), 1.);
        ${OUT}
      }`,
  });

/** Vertical light column marking a landmark. */
export const beaconMaterial = (color) =>
  new THREE.ShaderMaterial({
    name: 'MAT_Beacon',
    transparent: true,
    depthWrite: false,
    side: THREE.DoubleSide,
    blending: THREE.AdditiveBlending,
    uniforms: { uTime: U.uTime, uColor: { value: new THREE.Color(color) } },
    vertexShader: /* glsl */ `
      attribute float aAlpha;                       // one per column
      varying vec2 vUv; varying float vAlpha;
      void main(){
        vUv = uv; vAlpha = aAlpha;
        gl_Position = projectionMatrix * modelViewMatrix * instanceMatrix * vec4(position, 1.);
      }`,
    fragmentShader: /* glsl */ `
      uniform float uTime; uniform vec3 uColor;
      varying vec2 vUv; varying float vAlpha;
      void main(){
        float h = vUv.y, s = abs(vUv.x - .5) * 2.;
        float line = smoothstep(.09, .0, s), skirt = pow(max(1. - s, 0.), 3.) * .16;
        float a = (line * .55 + skirt) * pow(1. - h, 1.6);
        a *= .75 + .25 * sin(h * 90. - uTime * 2.4);
        a += line * smoothstep(.02, .0, abs(h - fract(uTime * .22))) * .8 * (1. - h);
        gl_FragColor = vec4(uColor * a * vAlpha, 1.);
        ${OUT}
      }`,
  });
