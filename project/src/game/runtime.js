import * as THREE from 'three';

// Shared per-frame state. One mutable object, read and written inside
// useFrame, so nothing here triggers a React render.

export const asset = (p) => `${import.meta.env.BASE_URL}${p}`;

const coarse = typeof matchMedia !== 'undefined' && matchMedia('(pointer: coarse)').matches;
const params = typeof location !== 'undefined' ? new URLSearchParams(location.search) : new URLSearchParams();

// near: metres within which a block is drawn with its full geometry
export const TIERS = {
  high: { name: 'high', dpr: 1.75, minDpr: 1, msaa: 4, reflect: 768, aberration: 1, cars: 26, people: 38, sky: 1, near: 72, keep: 48, props: 105, env: 96, rain: 5200 },
  low: { name: 'low', dpr: 1.35, minDpr: 0.8, msaa: 0, reflect: 256, aberration: 0, cars: 12, people: 13, sky: 0, near: 36, keep: 14, props: 52, env: 0, rain: 1100 },
};

export function pickTier(setting) {
  const forced = params.get('quality');
  if (TIERS[forced]) return TIERS[forced];
  if (TIERS[setting]) return TIERS[setting];
  // Not by processor count: private browsers report a random one. A slow
  // machine is found by its frame rate instead (adapt() in Experience.jsx).
  return coarse || Math.min(screen.width, screen.height) < 700 ? TIERS.low : TIERS.high;
}

export const G = {
  params,
  coarse,
  reduced: typeof matchMedia !== 'undefined' && matchMedia('(prefers-reduced-motion: reduce)').matches,
  tier: TIERS.high,

  time: 0,
  data: null, // district.json
  world: null,
  player: null,
  input: null,
  follow: null,
  audio: null,
  cinematic: null,
  camera: null,

  ride: null, // a subway trip under way
  // ghost: how far the hero has faded out of the way of an exhibit
  hero: { group: null, handL: null, handR: null, head: null, play: null, clip: null, ghost: 0, phase: 0 },
  tether: { on: 0, fired: 0, from: new THREE.Vector3(), to: new THREE.Vector3(), hand: 'R' },
  // the short line thrown at things, with what it is about to hit
  shot: { on: 0, fired: 0, from: new THREE.Vector3(), to: new THREE.Vector3(), dir: new THREE.Vector3(), hand: 'R', target: null },
  hologram: { open: 0, target: 0, glitch: 0 },
  traffic: null, // game/traffic.js
  props: null, // game/props.js
  people: null, // game/people.js
  talk: null, // the person being talked to
  batch: null, // what draws the street, scene/Props.jsx
  weather: null,
  city: null, // streaming state, scene/District.jsx
  surfaces: false, // the scanned surfaces are on the GPU
  signal: null, // (axis) => 'g' | 'a' | 'r'
  burst: null, // particles, scene/Props.jsx
  shock: null,
  inside: null, // interiors and their displays, scene/Interiors.jsx
  media: {}, // recordings per project, public/data/media.json
  halos: null, // brightness of each street lamp's halo
  light: () => {}, // CPU copy of the ground lightmap, for tinting the hero

  fx: { speed: 0, blur: 0, flash: 0, shake: 0, fade: 1, focus: 8, aperture: 0 },
};

export const ROOMS = 8; // buildings with an interior

const black = new THREE.DataTexture(new Uint8Array([0, 0, 0, 255]), 1, 1);
black.needsUpdate = true;
const none = new THREE.CubeTexture(); // never uploaded: samples as black

// Uniform objects shared by every material, updated once per frame.
export const U = {
  uTime: { value: 0 },
  uMoon: { value: new THREE.Vector3(0.62, 0.36, -0.7).normalize() },
  // weather (game/weather.js)
  uRain: { value: 1 },
  uWet: { value: 1 },
  uBolt: { value: 0 },
  uWind: { value: new THREE.Vector2(2.4, 1.1) },
  // light that hangs in the air, light on the ground, neon around the player
  uHaze: { value: black },
  uLight: { value: black },
  uEnv: { value: none },
  uEnvOn: { value: 0 },
  // scanned surfaces, window rooms, and what the far blocks show
  uTexC: { value: null },
  uTexN: { value: null },
  uAtlas: { value: black },
  uWin: { value: black },
  uChunk: { value: new Float32Array(64) },
  // rooms you can walk into: x0, z0, x1, z1 of each, its ceiling, and how far
  // it has been opened to view (scene/Interiors.jsx)
  uRooms: { value: Array.from({ length: ROOMS }, () => new THREE.Vector4(0, 0, -1, -1)) },
  uRoomTop: { value: new Float32Array(ROOMS) },
  uRoomOn: { value: new Float32Array(ROOMS) },
  // wet street mirror
  uReflect: { value: black },
  uReflectOn: { value: 0 },
  uReflectMatrix: { value: new THREE.Matrix4() },
};

export const damp = (a, b, k, dt) => a + (b - a) * (1 - Math.exp(-k * dt));
export const clamp = (v, a, b) => Math.min(b, Math.max(a, v));

/** Is any of these points within `far` metres and not behind the camera? */
export function ahead(camera, points, far) {
  const e = camera.matrixWorld.elements;
  return points.some((p) => {
    const x = p[0] - e[12], y = p[1] - e[13], z = p[2] - e[14], d = Math.hypot(x, y, z);
    return d < far && (d < 10 || -(x * e[8] + y * e[9] + z * e[10]) > d * 0.3);
  });
}
export const smooth = (a, b, v) => {
  const t = clamp((v - a) / (b - a), 0, 1);
  return t * t * (3 - 2 * t);
};
export const angleTo = (a, b) => Math.atan2(Math.sin(b - a), Math.cos(b - a));
