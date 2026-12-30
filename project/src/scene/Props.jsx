import { useEffect, useMemo } from 'react';
import * as THREE from 'three';
import { useFrame } from '@react-three/fiber';
import { useGLTF } from '@react-three/drei';
import { G, U, ahead, asset } from '../game/runtime.js';
import { CAR, Props } from '../game/props.js';
import { Traffic } from '../game/traffic.js';
import { propGlowMaterial, propMaterial } from '../shaders/materials.js';

const REFLECT = 1; // see District.jsx
const MODELS = ['Bag', 'Ball', 'Barrel', 'Barrier', 'Bike', 'Bin', 'Board', 'Cart', 'Cone', 'Crate', 'Drone', 'Hydrant', 'Lamp', 'Mailbox', 'Meter', 'Newsbox', 'Projector', 'Rack', 'Signal', 'Terminal', 'Train', 'Ubox', 'Vend'];
for (const car of Object.keys(CAR)) MODELS.push(car, `${car}1`, `${car}2`); // each in three levels of detail
// half width and depth of the contact shadow under each
const SHADE = { Beam: [4.6, 2.3], Sedan: [2.75, 1.22], Hatch: [2.35, 1.18], Cab: [2.6, 1.22], Ev: [2.65, 1.22], Robo: [2.45, 1.22], Van: [3.05, 1.3], Bus: [5.6, 1.6], Bag: [0.5, 0.5], Barrel: [0.5, 0.5], Bin: [0.55, 0.55], Board: [0.5, 0.42], Cone: [0.34, 0.34], Crate: [0.66, 0.66], Hydrant: [0.4, 0.4], Lamp: [0.46, 0.46], Newsbox: [0.44, 0.4], Signal: [0.42, 0.42], Vend: [0.85, 0.68], Barrier: [1.15, 0.62], Bike: [1.05, 0.42], Cart: [1.4, 0.85], Mailbox: [0.46, 0.44], Meter: [0.26, 0.26], Person: [0.42, 0.42], Projector: [0.72, 0.72], Rack: [0.2, 0.55], Terminal: [0.52, 0.32], Ubox: [0.74, 0.5] };
const LEVEL = new THREE.Quaternion();
const m = new THREE.Matrix4();
const at = new THREE.Vector3();
const size = new THREE.Vector3();
const white = new THREE.Color(1, 1, 1);
const c = new THREE.Color();

/** The lit lens of a signal, both sides of both heads, at height zero. */
function lens() {
  const pos = [], nor = [], idx = [];
  for (const x of [2.6, 4.4]) {
    for (const s of [1, -1]) {
      const at = pos.length / 3;
      pos.push(x, 0, 0.175 * s);
      nor.push(0, 0, s);
      for (let i = 0; i < 10; i++) {
        const a = (i / 10) * Math.PI * 2;
        pos.push(x + Math.cos(a) * 0.125, Math.sin(a) * 0.125, 0.175 * s);
        nor.push(0, 0, s);
        const p = at + 1 + i, q = at + 1 + ((i + 1) % 10);
        idx.push(at, ...(s > 0 ? [p, q] : [q, p]));
      }
    }
  }
  const n = pos.length / 3;
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute(new Float32Array(n * 2), 2));
  g.setAttribute('uv1', new THREE.Float32BufferAttribute(new Float32Array(n * 2).fill(3.4), 2));
  g.setAttribute('color', new THREE.BufferAttribute(new Uint16Array(n * 4).fill(65535), 4, true));
  g.setIndex(idx);
  return g;
}

/**
 * Every street object, vehicle and drone in two draw calls: painted parts, and
 * lit parts. A handle is a pair of instance numbers, one in each.
 */
class Batch {
  constructor(nodes, count, high) {
    this.parts = { SIGNAL: { glow: lens() } };
    for (const name of MODELS) {
      const part = (this.parts[`SM_${name}`] = {});
      nodes[`SM_${name}`].traverse((o) => {
        if (o.isMesh) part[/glow/i.test(o.material.name) ? 'glow' : 'body'] = o.geometry;
      });
    }
    this.body = this.mesh('body', count, propMaterial({ normals: true, lift: 1.5, cabin: high }));
    this.glow = this.mesh('glow', count, propGlowMaterial());
    this.glow.layers.enable(REFLECT);
    this.under = new THREE.InstancedMesh(
      new THREE.PlaneGeometry(2, 2).rotateX(-Math.PI / 2),
      new THREE.ShaderMaterial({
        name: 'MAT_ContactShade',
        transparent: true,
        depthWrite: false,
        polygonOffset: true,
        polygonOffsetFactor: -2,
        polygonOffsetUnits: -2,
        blending: THREE.CustomBlending, // premultiplied: a shadow covers, a pool of light adds
        blendSrc: THREE.OneFactor,
        blendDst: THREE.OneMinusSrcAlphaFactor,
        vertexShader: 'varying vec2 vUv; varying float vFar; varying float vLit; void main(){ vUv = vec2(uv.x, 1. - uv.y) * 2. - 1.; vLit = step(1.5, length(instanceMatrix[1])); vec4 p = viewMatrix * instanceMatrix * vec4(position, 1.); vFar = -p.z; gl_Position = projectionMatrix * p; }',
        fragmentShader: `varying vec2 vUv; varying float vFar; varying float vLit;
          void main(){
            if (vLit > .5) { // two headlamps on the road, x runs away from the car
              float x = clamp(vUv.x * .5 + .5, 0., 1.), a = 0.; // clamped: pow() of a negative is NaN
              for (float s = -1.; s < 2.; s += 2.) { float y = (vUv.y - s * .30) / (.16 + .42 * x); a += exp(-y * y * 2.6); }
              a *= smoothstep(0., .10, x) * pow(1. - x, 1.5) * smoothstep(1., .8, abs(vUv.y)) * smoothstep(110., 60., vFar);
              gl_FragColor = vec4(vec3(.92, .95, 1.) * a * .085, 0.);
            } else {
              vec2 q = smoothstep(vec2(1.), vec2(.35), abs(vUv));
              float a = q.x * q.y * .86 * smoothstep(120., 70., vFar);
              gl_FragColor = vec4(vec3(.004, .004, .008) * a, a);
            }
          }`,
      }),
      count,
    );
    this.under.count = 0;
    this.under.frustumCulled = false;
    this.under.renderOrder = 1;
  }

  mesh(kind, count, material) {
    const list = Object.values(this.parts).filter((p) => p[kind]);
    const sum = (f) => list.reduce((n, p) => n + f(p[kind]), 0);
    const m = new THREE.BatchedMesh(count, sum((g) => g.attributes.position.count), sum((g) => g.index.count), material);
    for (const p of list) p[`${kind}Id`] = m.addGeometry(p[kind]);
    m.sortObjects = false;
    m.frustumCulled = false; // instances are culled one by one
    m.matrixAutoUpdate = false;
    return m;
  }

  add(name, tint, light = 1) {
    const p = this.parts[name];
    const h = { b: -1, g: -1, s: -1 };
    if (SHADE[name.slice(3)]) {
      h.s = this.under.count++;
      h.size = SHADE[name.slice(3)];
    }
    if (p.bodyId !== undefined) {
      h.b = this.body.addInstance(p.bodyId);
      this.body.setColorAt(h.b, tint || white);
    }
    if (p.glowId !== undefined) {
      h.g = this.glow.addInstance(p.glowId);
      this.light(h, white, light);
    }
    return h;
  }

  /** Only a contact shadow, for something drawn elsewhere. */
  spot(name) {
    return { b: -1, g: -1, s: this.under.count++, size: SHADE[name] };
  }

  set(h, matrix) {
    if (h.b >= 0) this.body.setMatrixAt(h.b, matrix);
    if (h.g >= 0) this.glow.setMatrixAt(h.g, matrix);
  }

  /** Contact shadow on the ground at y; k scales it, 0 hides it. */
  shade(h, x, y, z, k, turn = LEVEL, kind = 1) {
    if (h.s < 0) return;
    this.under.setMatrixAt(h.s, m.compose(at.set(x, y + 0.025, z), turn, size.set(h.size[0] * k, kind, h.size[1] * k)));
    this.under.instanceMatrix.needsUpdate = true;
  }

  /** Another level of detail of the same thing. */
  level(h, name) {
    if (h.b >= 0) this.body.setGeometryIdAt(h.b, this.parts[name].bodyId);
    if (h.g >= 0) this.glow.setGeometryIdAt(h.g, this.parts[name].glowId);
  }

  /** Wheels turned by a share of a round, someone at the wheel, how hard the tail lights burn. */
  drive(h, turns, driver, brake) {
    this.body._colorsTexture.image.data[h.b * 4 + 3] = turns * 0.999 + (driver ? 2 : 0);
    this.body._colorsTexture.needsUpdate = true;
    this.glow._colorsTexture.image.data[h.g * 4 + 3] = brake;
    this.glow._colorsTexture.needsUpdate = true;
  }

  tint(h, color) {
    if (h.b >= 0) this.body.setColorAt(h.b, color);
  }

  light(h, color, k) {
    if (h.g >= 0) this.glow.setColorAt(h.g, c.copy(color).multiplyScalar(k));
  }

  show(h, on) {
    if (h.b >= 0) this.body.setVisibleAt(h.b, on);
    if (h.g >= 0) this.glow.setVisibleAt(h.g, on);
  }

  dispose() {
    for (const part of [this.body, this.glow, this.under]) {
      part.material.dispose();
      part.dispose();
    }
  }
}

export function Street({ data, tier }) {
  const { nodes } = useGLTF(asset('models/props.glb'));
  const batch = useMemo(() => {
    const b = (G.batch = new Batch(nodes, data.props.length + 330, tier.name === 'high'));
    G.world.strip(); // a change of quality rebuilds the street
    G.props = new Props(data, G.world, b);
    G.traffic = new Traffic(G.world, b, G.props, tier.cars, tier.name === 'high');
    return b;
  }, [nodes, data, tier]);
  useEffect(() => () => batch.dispose(), [batch]);
  return (
    <>
      <primitive object={batch.body} />
      <primitive object={batch.glow} />
      <primitive object={batch.under} />
      <Bits count={tier.name === 'high' ? 640 : 260} />
      <Shock />
      <Steam vents={data.steam} puffs={tier.name === 'high' ? 9 : 5} />
    </>
  );
}

// speed, lift, gravity, life, size, colour
const KINDS = {
  spark: [6, 2, 15, 0.7, 0.028, [3.6, 1.9, 0.6]],
  glass: [5, 3, 17, 0.9, 0.03, [0.7, 1.0, 1.3]],
  water: [0.9, 13.5, 21, 1.25, 0.16, [0.2, 0.25, 0.34]],
  dust: [9, 1.2, 3, 0.8, 0.5, [0.05, 0.05, 0.065]],
  splash: [1.6, 2.2, 15, 0.32, 0.02, [0.16, 0.19, 0.26]],
  line: [3, 1, 6, 0.4, 0.028, [0.5, 1.8, 2.2]],
};

/** Sparks, glass, water and dust from one pool of points. */
function Bits({ count }) {
  const s = useMemo(() => {
    const geo = new THREE.BufferGeometry();
    const attr = (name, n) => {
      const a = new THREE.BufferAttribute(new Float32Array(count * n), n).setUsage(THREE.DynamicDrawUsage);
      geo.setAttribute(name, a);
      return a;
    };
    const pos = attr('position', 3), col = attr('aCol', 4);
    const mat = new THREE.ShaderMaterial({
      transparent: true,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
      uniforms: { uH: { value: 800 } },
      vertexShader: 'attribute vec4 aCol; uniform float uH; varying vec3 vC; void main(){ vC = aCol.rgb; vec4 p = modelViewMatrix * vec4(position, 1.); gl_Position = projectionMatrix * p; gl_PointSize = aCol.w > 0. ? max(1.5, aCol.w * uH / max(-p.z, .2)) : 0.; }',
      fragmentShader: `varying vec3 vC; void main(){ float r = length(gl_PointCoord - .5) * 2.; gl_FragColor = vec4(vC * smoothstep(1., .1, r), 1.);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`,
    });
    const points = new THREE.Points(geo, mat);
    points.frustumCulled = false;
    points.renderOrder = 10;
    return { points, pos, col, next: 0, live: 0, list: Array.from({ length: count }, () => ({ t: 0, v: new THREE.Vector3(), k: null })) };
  }, [count]);

  useEffect(() => {
    G.burst = (kind, x, y, z, n, power = 1) => {
      const k = KINDS[kind];
      for (let i = 0; i < n; i++) {
        const at = s.next;
        s.next = (s.next + 1) % count;
        const p = s.list[at];
        const a = Math.random() * Math.PI * 2, r = k[0] * Math.sqrt(Math.random());
        p.v.set(Math.cos(a) * r, k[1] * (0.6 + 0.5 * Math.random()) * power + (kind === 'water' ? 0 : (Math.random() - 0.3) * k[0] * 0.7), Math.sin(a) * r);
        p.k = k;
        p.t = p.life = k[3] * (0.6 + 0.6 * Math.random());
        s.pos.setXYZ(at, x, y, z);
      }
      s.live = 2;
    };
    return () => (G.burst = null);
  }, [s, count]);

  useFrame(({ gl }, raw) => {
    s.points.visible = s.live > 0;
    if (!s.points.visible) return;
    s.live -= raw;
    const dt = Math.min(raw, 0.05);
    s.points.material.uniforms.uH.value = gl.domElement.height;
    s.list.forEach((p, i) => {
      if (p.t <= 0) return;
      p.t -= dt;
      const [, , g, , size, col] = p.k;
      p.v.y -= g * dt;
      const y = s.pos.getY(i) + p.v.y * dt;
      if (y < 0.02) p.v.set(p.v.x * 0.5, Math.abs(p.v.y) * 0.25, p.v.z * 0.5);
      s.pos.setXYZ(i, s.pos.getX(i) + p.v.x * dt, Math.max(0.02, y), s.pos.getZ(i) + p.v.z * dt);
      const f = Math.max(0, p.t / p.life);
      s.col.setXYZW(i, col[0] * f, col[1] * f, col[2] * f, f > 0 ? size * (1.6 - 0.6 * f) : 0);
    });
    s.pos.needsUpdate = s.col.needsUpdate = true;
  });
  return <primitive object={s.points} />;
}

/** Ring that runs out over the ground from a slam landing. */
function Shock() {
  const s = useMemo(() => {
    const mat = new THREE.ShaderMaterial({
      transparent: true,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
      uniforms: { uT: { value: 1 } },
      vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }',
      fragmentShader: 'varying vec2 vUv; uniform float uT; void main(){ float r = length(vUv - .5) * 2.; float w = .05 + .12 * uT; float a = smoothstep(w, 0., abs(r - uT * .9)) * (1. - uT) * (1. - uT); gl_FragColor = vec4(vec3(.25, .85, 1.1) * a * 1.4, 1.); }',
    });
    const mesh = new THREE.Mesh(new THREE.PlaneGeometry(1, 1).rotateX(-Math.PI / 2), mat);
    mesh.visible = false;
    mesh.renderOrder = 7;
    return { mesh, u: mat.uniforms.uT };
  }, []);
  useEffect(() => {
    G.shock = (x, y, z, reach) => {
      s.mesh.position.set(x, y + 0.06, z);
      s.mesh.scale.setScalar(reach * 2.4);
      s.u.value = 0;
      s.mesh.visible = true;
    };
    return () => (G.shock = null);
  }, [s]);
  useFrame((_, dt) => {
    if (!s.mesh.visible) return;
    s.u.value += dt * 1.9;
    s.mesh.visible = s.u.value < 1;
  });
  return <primitive object={s.mesh} />;
}

/** Vents breathe; the warm column carries a glider up (see player.js). */
function Steam({ vents, puffs }) {
  const mesh = useMemo(() => {
    const g = new THREE.InstancedBufferGeometry();
    const q = new THREE.PlaneGeometry(1, 1);
    g.setAttribute('position', q.attributes.position);
    g.setAttribute('uv', q.attributes.uv);
    g.setIndex(q.index);
    const at = [], seed = [];
    vents.forEach(([x, y, z], i) => {
      for (let k = 0; k < puffs; k++) {
        at.push(x, y, z);
        seed.push(k / puffs, (i * 0.37 + k * 0.61) % 1);
      }
    });
    g.setAttribute('aAt', new THREE.InstancedBufferAttribute(new Float32Array(at), 3));
    g.setAttribute('aSeed', new THREE.InstancedBufferAttribute(new Float32Array(seed), 2));
    g.instanceCount = seed.length / 2;
    const m = new THREE.Mesh(
      g,
      new THREE.ShaderMaterial({
        transparent: true,
        depthWrite: false,
        uniforms: { uTime: U.uTime, uHaze: U.uHaze, uWind: U.uWind },
        vertexShader: `attribute vec3 aAt; attribute vec2 aSeed; uniform float uTime; uniform vec2 uWind; uniform sampler2D uHaze; varying vec2 vUv; varying float vA; varying vec3 vC;
          void main(){
            float t = fract(uTime * .14 + aSeed.x);
            vec3 c = aAt + vec3(uWind.x, 0., uWind.y) * t * t * .7;
            c.y += .2 + t * 8.;
            c.xz += vec2(sin(uTime * .7 + aSeed.y * 40.), cos(uTime * .6 + aSeed.y * 23.)) * .35 * t;
            float r = .5 + t * 2.6, a = aSeed.y * 6.28 + uTime * .15;
            vec2 p = mat2(cos(a), -sin(a), sin(a), cos(a)) * position.xy * r;
            vec4 v = viewMatrix * vec4(c, 1.);
            v.xy += p;
            vUv = uv;
            vA = smoothstep(0., .1, t) * (1. - t) * (1. - t) * smoothstep(1., 4., -v.z) * (1. - smoothstep(90., 130., -v.z));
            vec3 g = texture2D(uHaze, aAt.xz / 432. + .5).rgb;
            vC = g * g * 4. * (1. - .5 * t) * .8 + vec3(.05, .05, .07);
            gl_Position = projectionMatrix * v;
          }`,
        fragmentShader: `varying vec2 vUv; varying float vA; varying vec3 vC;
          void main(){ float r = length(vUv - .5) * 2.; float a = pow(max(0., 1. - r), 1.6) * vA * .55; gl_FragColor = vec4(vC, a);
            #include <tonemapping_fragment>
            #include <colorspace_fragment>
          }`,
      }),
    );
    m.frustumCulled = false;
    m.renderOrder = 9;
    return m;
  }, [vents, puffs]);
  useFrame(({ camera }) => {
    mesh.visible = ahead(camera, vents, G.tier.name === 'low' ? 60 : 135);
  });
  return <primitive object={mesh} />;
}
