import { Uniform } from 'three';
import { BlendFunction, Effect, EffectAttribute } from 'postprocessing';

// The finishing pass: chromatic aberration and edge blur at speed, a lens that
// focuses on the subject in scenes and conversations, a menu blur, a faint streak in fast dives, filmic tone map, grade, vignette and dither.
// ADR-007 retired the ink outlines and halftone this pass used to draw.

const FRAG = /* glsl */ `
uniform float uSpeed, uBlur, uAberration, uFlash, uFade, uScale, uFocus, uAperture;

// how far out of focus a depth is, 0 sharp to 1
float softness(float d){
  float z = -getViewZ(d);
  return clamp(abs(z - uFocus) / max(z, .3) * (z < uFocus ? .55 : 1.) - .10, 0., 1.) * uAperture;
}

vec3 film(vec3 x){
  // filmic shoulder on luminance-heavy peaks while keeping neon saturated
  x = max(vec3(0.), x);
  vec3 a = (x * (2.35 * x + .06)) / (x * (2.25 * x + .62) + .13);
  return clamp(a, 0., 1.);
}

void mainImage(const in vec4 inputColor, const in vec2 uv, const in float depth, out vec4 outputColor){
  vec3 c = inputColor.rgb;
  vec2 px = texelSize * uScale;
  vec2 q = uv - .5;
  float edge = dot(q, q);

  if (uBlur > .01) {
    vec3 s = vec3(0.);
    for (int i = 0; i < 12; i++) {
      float a = float(i) * 2.39996, r = sqrt(float(i) + .5) * 2.6 * uBlur;
      s += texture2D(inputBuffer, uv + vec2(cos(a), sin(a)) * r * px * 1.6).rgb;
    }
    c = mix(c, s / 12., min(1., uBlur * 1.4));
  }

  if (uAperture > .01) {
    // each neighbour spreads only as far as its own blur, so a sharp subject
    // keeps a clean edge in front of a soft street
    float R = 11. * uScale, own = softness(depth) * R, w = 1.;
    vec3 here = texture2D(inputBuffer, uv).rgb, s = min(here, 6.);
    for (int i = 0; i < 26; i++) {
      float a = float(i) * 2.39996, r = sqrt((float(i) + .5) / 26.) * R;
      vec2 p = uv + vec2(cos(a), sin(a)) * r * texelSize;
      float d = readDepth(p), k = softness(d) * R;
      if (d > depth) k = min(k, own * 1.6);
      s += mix(s / w, min(texture2D(inputBuffer, p).rgb, 6.), smoothstep(r - .8, r + .8, k));
      w += 1.;
    }
    c += s / w - min(here, 6.);
  }

  float rush = uSpeed * smoothstep(.09, .42, edge);
  if (rush > .02) {
    vec3 s = vec3(0.);
    for (int i = 1; i < 7; i++) s += texture2D(inputBuffer, uv - q * rush * .0062 * float(i)).rgb;
    c += s / 6. - texture2D(inputBuffer, uv).rgb;
  }
  c = max(c, 0.);

  float ca = (uAberration * .45 + uSpeed * .18) * edge;
  if (ca > .01) {
    vec2 o = q * ca * .012;
    vec3 base = texture2D(inputBuffer, uv).rgb;
    c.r += texture2D(inputBuffer, uv + o).r - base.r;
    c.b += texture2D(inputBuffer, uv - o).b - base.b;
    c = max(c, 0.);
  }

  c = film(c * 1.32);

  if (uSpeed > .02) {
    float a = atan(q.y, q.x * aspect);
    float id = floor(a * 38.);
    float rnd = fract(sin(id * 91.7 + floor(time * 18.) * 3.1) * 4375.5);
    float ray = smoothstep(.80, 1., rnd) * smoothstep(.5, .1, abs(fract(a * 38.) - .5));
    c += vec3(.55, .75, 1.) * ray * smoothstep(.13, .42, edge) * uSpeed * .09;
  }

  c = mix(c, c * c * (3. - 2. * c), .22);
  // grade: shadows lean to the night sky, highlights to lamplight
  float y = dot(c, vec3(.30, .59, .11));
  c *= mix(vec3(.93, .99, 1.08), vec3(1.035, 1., .945), smoothstep(.06, .72, y));
  c *= 1. - .42 * smoothstep(.16, .62, edge);
  c += vec3(.35, .95, 1.) * uFlash;
  c *= uFade;
  // dither hides banding in the night gradients
  c += (fract(sin(dot(uv * resolution, vec2(12.9898, 78.233)) + time) * 43758.5453) - .5) / 160.;
  outputColor = vec4(max(c, 0.), 1.);
}`;

export class ComicEffect extends Effect {
  constructor() {
    super('ComicEffect', FRAG, {
      blendFunction: BlendFunction.NORMAL,
      attributes: EffectAttribute.DEPTH,
      uniforms: new Map([
        ['uSpeed', new Uniform(0)],
        ['uBlur', new Uniform(0)],
        ['uAberration', new Uniform(1)],
        ['uFlash', new Uniform(0)],
        ['uFade', new Uniform(0)],
        ['uScale', new Uniform(1)],
        ['uFocus', new Uniform(8)],
        ['uAperture', new Uniform(0)],
      ]),
    });
  }
}
