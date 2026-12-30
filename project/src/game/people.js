import * as THREE from 'three';
import { G, U, angleTo, clamp, damp, smooth } from './runtime.js';
import { XS, ZS, leftOf } from './traffic.js';
import { PEOPLE } from '../content.js';

// The people of the city. Walkers follow lanes worked out from the real
// obstacles on each pavement, cross at the zebras when their light is green,
// and get out of the way of the player. Nine others stay put and have
// something to say. Meshes come from assets/blender/build_people.py; drawing
// lives in scene/People.jsx, this file only fills its texture with bones.

const CURB = 0.18;
const STEP = 1; // metres between lane samples
const INSET = 2.2; // where a lane starts, measured from the corner
const OFFS = Array.from({ length: 12 }, (_, i) => 1.2 + i * 0.3); // distances from the kerb
const BODY = 0.3;

// palette slots, as in build_people.py
const SLOTS = ['skin', 'hair', 'top', 'shirt', 'bottom', 'shoes', 'accent', 'white', 'dark', 'lips', 'cloth', 'strip', 'glow'];
export const TEXELS = (21 + 2) * 3 + SLOTS.length; // one row of the texture: bones, two held things, palette
const ROUGH = { skin: 0.52, hair: 0.5, top: 0.86, shirt: 0.8, bottom: 0.88, shoes: 0.42, accent: 0.74, white: 0.3, dark: 0.45, lips: 0.42, cloth: 0.4, strip: 0.3, glow: 1 };
const SKIN = ['#e2b08c', '#c98e68', '#a96f4a', '#8a5638', '#6b4129', '#4c2d1d', '#d9a17b'];
const HAIR = ['#17110e', '#241812', '#3a261a', '#5a3b22', '#0f0d0d', '#77706a'];
const FIXED = { white: '#e6e2da', dark: '#17181c', strip: '#e8ecd8' };

// what each look comes in: [top, shirt, bottom, shoes, accent]
const WEAR = {
  suit: [['#26304a', '#d9dce2', '#222a40', '#1d1512', '#7c2430'], ['#33363c', '#c9d6e4', '#2b2e34', '#231a16', '#25405e'], ['#4a4038', '#e4ddd0', '#3e362f', '#2a1c14', '#45532c']],
  coat: [['#8b6a45', '#e6e1d8', '#23252c', '#2a1d16', '#8f2f2c'], ['#2c3038', '#b9bdc6', '#1f2228', '#16161a', '#c39a3a'], ['#6e2c33', '#ded8cf', '#24262d', '#1a1412', '#39424c']],
  hoodie: [['#3f5b50', '#c7c9c6', '#2b3a55', '#6b6f78', '#a85f28'], ['#5a5f6b', '#e2e2e2', '#22242a', '#a83a34', '#2f4d70'], ['#8a3b2f', '#e0dcd4', '#30435f', '#e0ddd6', '#3d4148']],
  bomber: [['#39465f', '#d5d6d9', '#202228', '#dedbd4', '#c26a2a'], ['#5b6040', '#dcd6ca', '#26313f', '#e0ddd6', '#ba3e4c'], ['#22242b', '#c9c4ba', '#475063', '#d7d3cb', '#3f8b86']],
  student: [['#6f5230', '#c5524a', '#28374f', '#d8d5cd', '#30547a'], ['#28466a', '#e2ded5', '#2a2c31', '#c9463b', '#c7952c'], ['#4c4f56', '#7fa08c', '#2c3a4e', '#dcd8cf', '#8d3a3a']],
  puffer: [['#7d1f22', '#d9d6cf', '#22242a', '#1c1a1b', '#d9d6cf'], ['#c98a1e', '#dcd9d2', '#27354b', '#2c211b', '#2a2c33'], ['#2f5668', '#d5d6d6', '#23262d', '#1d1b1c', '#c8c4ba']],
  guard: [['#1b1f29', '#c8ccd4', '#181b23', '#101114', '#1b1f29']],
  builder: [['#3b3f49', '#d8d5cb', '#47402f', '#54381f', '#e2661a'], ['#5a4a38', '#d8d5cb', '#2d3542', '#4c3420', '#d8c21f']],
  courier: [['#1f7a68', '#d5d8d6', '#22262e', '#d6d4ce', '#1f7a68'], ['#c9502a', '#d8d5d0', '#22242b', '#d6d4ce', '#c9502a']],
  vendor: [['#6d2320', '#d8d3c8', '#2a3345', '#221a17', '#d5cfc2']],
  keeper: [['#b3a68f', '#5a3b63', '#2c3342', '#2a201b', '#2d5a49'], ['#7c8f9d', '#8a4a3a', '#31333b', '#261d19', '#8f8a7e']],
  elder: [['#3b3a37', '#c9c4b8', '#33363f', '#211916', '#7a3b28'], ['#5b4a35', '#d6d0c2', '#3a352f', '#2a1e17', '#3a5550']],
  dress: [['#1f2127', '#1f5a58', '#1a1b20', '#251a17', '#b98b3a'], ['#8a8378', '#7d2f45', '#22222a', '#1f1715', '#3b3f47'], ['#30445c', '#b98a4a', '#1c1d22', '#2a1d18', '#c9c4ba']],
  raincoat: [['#c8921a', '#d8d5cb', '#2a3140', '#1d1f24', '#c8921a'], ['#38586a', '#d3d5d3', '#24272f', '#17181c', '#38586a']],
};
const GLOSS = { raincoat: { top: 0.3 }, puffer: { top: 0.46 }, bomber: { top: 0.6 }, courier: { top: 0.6 } };
const DRY = ['raincoat', 'courier', 'builder', 'keeper', 'guard']; // never carry an umbrella
// how often each is seen among passers-by
const CROWD = ['suit', 'coat', 'student', 'raincoat', 'hoodie', 'dress', 'suit', 'puffer', 'courier', 'coat', 'bomber', 'elder', 'student', 'builder', 'dress', 'keeper', 'raincoat', 'puffer'];

const col = new THREE.Color();
const lip = new THREE.Color('#9c3f3c');
const rnd = (a, b) => a + Math.random() * (b - a);
/** Is this point within r of a vehicle as it really stands, not of the box around it? */
const under = ({ prop: o }, x, z, r) => {
  if (!o.car) return false;
  const dx = x - o.x, dz = z - o.z, c = Math.cos(o.r), s = Math.sin(o.r), { half } = o.car;
  return Math.abs(dx * c - dz * s) < half[0] + r && Math.abs(dx * s + dz * c) < half[2] + r;
};
const pick = (list) => list[Math.floor(Math.random() * list.length)];

/** Read people.bin: a JSON header, then the buffers it points into. */
export function unpack(buffer) {
  const head = new DataView(buffer);
  if (head.getUint32(0) !== 0x4e57504c) throw new Error('people.bin: not a people file');
  const size = head.getUint32(4, true);
  const pack = JSON.parse(new TextDecoder().decode(new Uint8Array(buffer, 8, size)));
  const base = 8 + size;
  let frames = 0;
  for (const k in pack.clips) frames = Math.max(frames, pack.clips[k].at + pack.clips[k].n);
  pack.frames = new Int16Array(buffer, base + pack.frames, frames * pack.stride);
  for (const look of pack.looks) {
    for (const l of look.lods) {
      Object.assign(l, {
        pos: new Int16Array(buffer, base + l.pos, l.v * 4),
        nor: new Int8Array(buffer, base + l.nor, l.v * 4),
        tone: new Uint8Array(buffer, base + l.tone, l.v * 2),
        joint: new Uint8Array(buffer, base + l.joint, l.v * 4),
        weight: new Uint8Array(buffer, base + l.weight, l.v * 4),
        index: new Uint16Array(buffer, base + l.index, l.i),
      });
    }
  }
  return pack;
}

// ------------------------------------------------------------------ pavements
/** The blocks between the streets: [low, high] along one axis. */
function spans(streets) {
  const at = Object.keys(streets).map(Number).sort((a, b) => a - b);
  return at.slice(1).map((s, i) => [at[i] + streets[at[i]], s - streets[s]]);
}

/**
 * Where one can walk. A corner is (column, row, east?, south?); from it lead
 * two pavements of the same block and up to two crossings.
 */
class Ways {
  constructor(world, props) {
    this.cols = spans(XS);
    this.rows = spans(ZS);
    this.world = world;
    this.clutter = props.loose.map((o) => [o.home.x, o.home.z, Math.min(o.spec.half[0], o.spec.half[2]) + 0.12]);
    this.lanes = new Map();
  }

  /** Is there room to stand, whatever may lie about? */
  clear(x, z, room) {
    for (const b of this.world.near(x, z)) {
      if (b.kind !== 'g' && b.y0 < 1.75 && b.y1 > 0.4 && x > b.x0 - room && x < b.x1 + room && z > b.z0 - room && z < b.z1 + room) return false;
    }
    return true;
  }

  free(x, z, room = 0.36) {
    if (!this.clear(x, z, room)) return false;
    for (const [cx, cz, r] of this.clutter) if (Math.abs(cx - x) < 1 && Math.abs(cz - z) < 1 && Math.hypot(cx - x, cz - z) < r + room - 0.06) return false;
    return true;
  }

  /** Points along one side of a block in walking order, or null if it is shut. */
  lane(c, r, side, dir) {
    const key = (c * 6 + r) * 8 + side * 2 + (dir > 0 ? 1 : 0);
    if (!this.lanes.has(key)) this.lanes.set(key, this.plan(c, r, side, dir));
    return this.lanes.get(key);
  }

  plan(c, r, side, dir) {
    const [x0, x1] = this.cols[c], [z0, z1] = this.rows[r];
    const along = side < 2; // sides 0 and 1 run along x, at z0 and z1; 2 and 3 along z
    const [a, b] = along ? [x0, x1] : [z0, z1];
    const edge = [z0, z1, x0, x1][side], inward = side % 2 ? -1 : 1;
    const at = (s, off) => (along ? [s, edge + inward * off] : [edge + inward * off, s]);
    // keep right: next to the shops one way, next to the kerb the other
    const shops = along ? dir * inward > 0 : dir * inward < 0;
    const best = shops ? 3.0 : 1.9;
    const n = Math.round((b - a - 2 * INSET) / STEP) + 1;
    let cost = OFFS.map(() => 0);
    const from = [];
    for (let i = 0; i < n; i++) {
      const s = a + INSET + i * STEP;
      from.push([]);
      const last = cost;
      cost = OFFS.map((off, j) => {
        let low = Infinity, k = j;
        for (let q = Math.max(0, j - 2); q <= Math.min(OFFS.length - 1, j + 2); q++) {
          const w = last[q] + (q - j) * (q - j) * 0.35;
          if (w < low) [low, k] = [w, q];
        }
        from[i][j] = k;
        return low + (off - best) ** 2 * 0.4 + (this.free(...at(s, off)) ? 0 : 1e4);
      });
    }
    let j = cost.indexOf(Math.min(...cost));
    if (cost[j] > 9e3) return null;
    const pts = [];
    for (let i = n - 1; i >= 0; i--) {
      pts.push(at(a + INSET + i * STEP, OFFS[j]));
      j = from[i][j];
    }
    if (dir > 0) pts.reverse();
    return pts;
  }

  /** Ways on from a corner: pavements first, then crossings. */
  exits(c, r, e, s) {
    const out = [];
    const px = this.lane(c, r, s ? 1 : 0, e ? -1 : 1), pz = this.lane(c, r, e ? 3 : 2, s ? -1 : 1);
    if (px) out.push({ kind: 'walk', pts: px, to: [c, r, 1 - e, s], way: e ? 'w' : 'e' });
    if (pz) out.push({ kind: 'walk', pts: pz, to: [c, r, e, 1 - s], way: s ? 'n' : 's' });
    const c2 = c + (e ? 1 : -1), r2 = r + (s ? 1 : -1);
    const z = this.rows[r][s] + (s ? -1.9 : 1.9), x = this.cols[c][e] + (e ? -1.9 : 1.9);
    if (this.cols[c2]) out.push({ kind: 'cross', axis: 'x', from: this.cols[c][e], end: this.cols[c2][1 - e], line: z, to: [c2, r, 1 - e, s], way: e ? 'e' : 'w' });
    if (this.rows[r2]) out.push({ kind: 'cross', axis: 'z', from: this.rows[r][s], end: this.rows[r2][1 - s], line: x, to: [c, r2, e, 1 - s], way: s ? 's' : 'n' });
    return out;
  }

  onBlock(x, z) {
    return this.cols.some(([a, b]) => x > a && x < b) && this.rows.some(([a, b]) => z > a && z < b);
  }
}
const BACK = { e: 'w', w: 'e', n: 's', s: 'n' };

// --------------------------------------------------------------------- people
export class People {
  /**
   * `stage` is what draws them: { data, row, tex, move(i,x,y,z), show(i,on),
   * level(i,look,lod) }. `batch` lends the contact shadows.
   */
  constructor(pack, world, props, batch, stage, tier) {
    Object.assign(this, { pack, world, batch, stage });
    this.ways = new Ways(world, props);
    this.bones = pack.bones.length;
    this.at = Object.fromEntries(pack.bones.map((b, i) => [b, i]));
    this.rest = Object.fromEntries(Object.entries(pack.rest).map(([k, v]) => [k, Float32Array.from(v.flat())]));
    this.rot = new Float32Array(this.bones * 4);
    this.pos = new Float32Array(this.bones * 3);
    this.a = new Float32Array(pack.stride);
    this.b = new Float32Array(pack.stride);
    this.arm = ['Shoulder.R', 'UpperArm.R', 'Forearm.R', 'Hand.R'].map((b) => this.at[b]);
    this.frame = 0;
    this.was = new THREE.Vector3(1e4, 0, 0);
    this.reach = tier.name === 'high' ? 100 : 60;
    this.near = tier.name === 'high' ? [[5.5, 2], [17, 8]] : [[0, 0], [9, 3]]; // [metres, how many] for the two finer meshes
    this.list = PEOPLE.map((d, i) => this.person(i, d));
    for (let i = 0; i < tier.people; i++) this.list.push(this.person(PEOPLE.length + i, null));
    this.walkers = this.list.filter((o) => !o.role);
  }

  person(i, d) {
    const look = d ? d.look : CROWD[(i * 7) % CROWD.length];
    const n = this.pack.looks.findIndex((l) => l.name === look);
    const { sex } = this.pack.looks[n];
    const o = {
      i, look: n, sex, role: d || null, x: 0, y: CURB, z: 0, yaw: 0, v: 0, px: 0, pz: 0, side: 0, far: 0,
      size: (sex === 'f' ? 0.925 : 0.985) * rnd(0.96, 1.045), pace: rnd(0.9, 1.16),
      clip: 'stand', t: Math.random(), old: null, u: 0, k: 1, turn: 0, scare: 0, shock: 0, pause: 0, rest: 0, state: 'walk', path: null, next: 0,
      brella: d ? Boolean(d.brella) : !DRY.includes(look) && Math.random() < 0.62, up: 0, lod: -1, seen: true, moved: true,
    };
    o.shade = this.batch.spot('Person');
    this.dress(o, look, i);
    if (d) {
      [o.x, o.z] = this.clear(...d.at);
      o.y = this.world.floor(o.x, 1, o.z, 0.05);
      o.yaw = o.home = d.face;
      o.clip = d.clip || 'stand';
      o.state = 'post';
      o.box = this.world.add({ x0: o.x - 0.24, y0: o.y, z0: o.z - 0.24, x1: o.x + 0.24, y1: o.y + 1.7, z1: o.z + 0.24, kind: 'p', prop: { k: 'person' } });
    }
    return o;
  }

  /** The nearest spot to stand at, if something is already on this one. */
  clear(x, z) {
    for (let r = 0; r < 4; r += 0.4) {
      for (let k = 0; k < (r ? 12 : 1); k++) {
        const a = (k / 12) * Math.PI * 2, px = x + Math.cos(a) * r, pz = z + Math.sin(a) * r;
        if (this.ways.free(px, pz, 0.45)) return [px, pz];
      }
    }
    return [x, z];
  }

  dress(o, look, i) {
    const sets = WEAR[look];
    const [top, shirt, bottom, shoes, accent] = sets[(i * 5 + (i >> 2)) % sets.length];
    const skin = SKIN[(i * 3 + (i >> 1)) % SKIN.length];
    const c = { ...FIXED, top, shirt, bottom, shoes, accent, skin, hair: look === 'elder' ? '#a9a49c' : HAIR[(i * 5) % HAIR.length], cloth: ['#15171d', '#1f2f4a', '#5a1f26', '#20463d', '#77703f'][i % 5], glow: '#cfe6ff' };
    c.lips = `#${col.set(skin).lerp(lip, 0.42).getHexString()}`;
    const at = this.stage.row * o.i + (this.bones + 2) * 12;
    SLOTS.forEach((s, k) => {
      col.set(c[s]);
      this.stage.data.set([col.r, col.g, col.b, GLOSS[look]?.[s] ?? ROUGH[s]], at + k * 4);
    });
  }

  // ---- finding a place and a way
  /** Put a walker down on a pavement between two distances, out of sight if it can. */
  spawn(o, p, from, to) {
    const { cols, rows } = this.ways;
    const ahead = G.camera.getWorldDirection(DIR);
    for (let k = 0; k < 40; k++) {
      const c = Math.floor(Math.random() * cols.length), r = Math.floor(Math.random() * rows.length);
      const near = Math.hypot(clamp(p.x, ...cols[c]) - p.x, clamp(p.z, ...rows[r]) - p.z);
      if (near > to) continue;
      const side = Math.floor(Math.random() * 4), dir = Math.random() < 0.5 ? 1 : -1;
      const pts = this.ways.lane(c, r, side, dir);
      if (!pts) continue;
      const i = Math.floor(Math.random() * (pts.length - 2));
      const [x, z] = pts[i];
      const d = Math.hypot(x - p.x, z - p.z);
      if (d < from || d > to || this.list.some((q) => q !== o && Math.hypot(q.x - x, q.z - z) < 1.6)) continue;
      if (from > 20 && k < 26 && ((x - p.x) * ahead.x + (z - p.z) * ahead.z) / d > 0.55 && d < to * 0.82) continue;
      const along = side < 2;
      const end = along ? [c, r, dir > 0 ? 1 : 0, side % 2] : [c, r, side % 2, dir > 0 ? 1 : 0];
      Object.assign(o, { x, z, y: CURB, path: pts, next: i + 1, to: end, way: along ? (dir > 0 ? 'e' : 'w') : dir > 0 ? 's' : 'n', state: 'walk', pause: 0, rest: 0, side: 0, px: 0, pz: 0, v: 1.2, shock: 0, scare: 0, moved: true });
      o.yaw = Math.atan2(pts[i + 1][0] - x, pts[i + 1][1] - z);
      this.play(o, 'walk', true);
      return true;
    }
    return false;
  }

  /** At a corner: carry on, turn, or wait to cross. */
  choose(o) {
    const all = this.ways.exits(...o.to).filter((x) => x.way !== BACK[o.way]);
    if (!all.length) {
      if (!this.spawn(o, G.player.pos, 48, this.reach)) o.path = null;
      return;
    }
    const go = all.find((x) => x.way === o.way && Math.random() < 0.62) || pick(all);
    o.way = go.way;
    o.to = go.to;
    if (go.kind === 'walk') {
      Object.assign(o, { state: 'walk', path: go.pts, next: 0 });
      if (Math.random() < 0.12) o.rest = rnd(5, 18); // stop on the way, look at the phone
      return;
    }
    // a spot at the kerb and a landing across the street, neither inside a mailbox
    const s = Math.sign(go.end - go.from);
    let path;
    for (let i = 0; i < 14; i++) {
      const w = go.line + rnd(-0.85, 0.85) * (1 + i * 0.06);
      const pt = (k) => (go.axis === 'x' ? [k, w] : [w, k]);
      path = [pt(go.from - s * rnd(0.5, 1.1 + i * 0.05)), pt(go.end + s * 1.6)];
      if (path.every((p) => this.ways.free(...p, 0.3))) break;
    }
    Object.assign(o, { state: 'wait', cross: go, path, next: 0 });
  }

  // ---- animation
  play(o, clip, hard = false) {
    if (o.clip === clip) return;
    const { clips } = this.pack;
    if (hard) o.old = null;
    else Object.assign(o, { old: o.clip, u: o.t, k: 0 });
    if (!(clips[clip].speed && clips[o.clip].speed)) o.t = clips[clip].loop ? Math.random() : 0;
    o.clip = clip;
  }

  sample(name, t, out) {
    const c = this.pack.clips[name], { frames, stride } = this.pack;
    const f = clamp(t, 0, 1) * (c.n - 1), i = Math.min(c.n - 2, Math.floor(f)), k = f - i;
    const a = (c.at + i) * stride, b = a + stride;
    for (let j = 0; j < stride; j++) out[j] = (frames[a + j] + (frames[b + j] - frames[a + j]) * k) / 16384;
  }

  /** Bones of one person into their row of the texture, relative to their feet. */
  pose(o) {
    const { a, b, rot, pos, bones, pack } = this;
    const rest = this.rest[o.sex];
    this.sample(o.clip, o.t, a);
    if (o.old) {
      this.sample(o.old, o.u, b);
      mix(b, a, smooth(0, 1, o.k), a, 0, pack.stride);
    }
    if (o.up > 0.01) {
      this.sample('brella', 0, b);
      for (const j of this.arm) mix(a, b, o.up, a, 3 + j * 4, 7 + j * 4);
    }
    const cy = Math.cos(o.yaw / 2), sy = Math.sin(o.yaw / 2), s = o.size;
    const D = this.stage.data, row = this.stage.row * o.i;
    for (let j = 0; j < bones; j++) {
      const q = 3 + j * 4, r = j * 4, p = pack.parent[j];
      let x = a[q], y = a[q + 1], z = a[q + 2], w = a[q + 3];
      const l = 1 / (Math.hypot(x, y, z, w) || 1);
      x *= l;
      y *= l;
      z *= l;
      w *= l;
      if (p < 0) {
        turn(rot, r, 0, sy, 0, cy, x, y, z, w);
        const hx = (rest[0] + a[0]) * s, hz = (rest[2] + a[2]) * s, c = Math.cos(o.yaw), n = Math.sin(o.yaw);
        pos[0] = hx * c + hz * n;
        pos[1] = (rest[1] + a[1]) * s;
        pos[2] = hz * c - hx * n;
      } else {
        const g = p * 4;
        turn(rot, r, rot[g], rot[g + 1], rot[g + 2], rot[g + 3], x, y, z, w);
        spin(rot, g, (rest[j * 3] - rest[p * 3]) * s, (rest[j * 3 + 1] - rest[p * 3 + 1]) * s, (rest[j * 3 + 2] - rest[p * 3 + 2]) * s, pos, j * 3);
        pos[j * 3] += pos[p * 3];
        pos[j * 3 + 1] += pos[p * 3 + 1];
        pos[j * 3 + 2] += pos[p * 3 + 2];
      }
      // look at whoever is close
      if (o.turn && (j === this.at.Neck || j === this.at.Head)) {
        const h = o.turn * (j === this.at.Neck ? 0.4 : 0.6) * 0.5;
        turn(rot, r, 0, Math.sin(h), 0, Math.cos(h), rot[r], rot[r + 1], rot[r + 2], rot[r + 3]);
      }
      bone(D, row + j * 12, rot, r, s, pos[j * 3], pos[j * 3 + 1], pos[j * 3 + 2], rest, j * 3);
    }
    // the umbrella and the phone each hang on a bone that can be put away
    const h = this.at['Hand.R'];
    spin(rot, h * 4, -0.02 * s, -0.075 * s, 0.02 * s, GRIP, 0);
    const gx = pos[h * 3] + GRIP[0], gy = pos[h * 3 + 1] + GRIP[1], gz = pos[h * 3 + 2] + GRIP[2];
    const lean = 0.05 * Math.min(1, o.v);
    turn(HELD, 0, 0, sy, 0, cy, Math.sin(lean), 0, 0, Math.cos(lean));
    bone(D, row + bones * 12, HELD, 0, smooth(0.35, 1, o.up), gx, gy, gz, ZERO, 0);
    // the phone's screen faces its owner, tipped back
    turn(HELD, 0, 0, Math.sin((o.yaw + Math.PI) / 2), 0, Math.cos((o.yaw + Math.PI) / 2), Math.sin(-0.32), 0, 0, Math.cos(-0.32));
    bone(D, row + (bones + 1) * 12, HELD, 0, o.clip === 'phone' && o.k > 0.6 ? 1 : 0, gx, gy + 0.03, gz, ZERO, 0);
  }

  // ---- behaviour
  /** Something came down hard or flew past: people nearby jump. */
  fright(p, reach) {
    for (const o of this.list) {
      const d = Math.hypot(o.x - p.x, o.z - p.z);
      if (d < reach && Math.abs(o.y - p.y) < 3 && !(o.shock > 0) && !(o.scare > 0)) o.scare = 0.02 + d * 0.03;
    }
  }

  /** Who is in reach and has something to say: [person, metres], or null. */
  listener(p) {
    let best = null, d = 2.6;
    for (const o of this.list) {
      if (!o.role || Math.abs(o.y - p.y) > 1.2) continue;
      const e = Math.hypot(o.x - p.x, o.z - p.z);
      if (e < d) [best, d] = [o, e];
    }
    return best && [best, d];
  }

  walk(o, dt, player) {
    let want = o.state === 'cross' ? o.hurry : 1.24 * o.pace;
    const goal = o.path[o.next];
    let dx = goal[0] - o.x, dz = goal[1] - o.z;
    let d = Math.hypot(dx, dz) || 1e-3;
    if (d < (o.state === 'walk' ? 0.55 : 0.3) + Math.abs(o.side)) {
      if (o.state === 'wait') {
        // at the kerb: go only with enough green left to reach the other side
        const { axis, from, end } = o.cross;
        const need = Math.abs(end - from) + 0.8, left = leftOf(axis, G.time);
        o.v = damp(o.v, 0, 7, dt);
        const face = axis === 'x' ? (end > from ? Math.PI / 2 : -Math.PI / 2) : end > from ? 0 : Math.PI;
        o.yaw += angleTo(o.yaw, face) * (1 - Math.exp(-4 * dt));
        if (left * 1.72 < need) return;
        // and nobody is standing on the zebra
        const [ax, az] = o.path[0], [bx, bz] = o.path[1];
        for (const b of this.world.movers) {
          for (let k = 0; k <= 1; k += 0.05) if (under(b, ax + (bx - ax) * k, az + (bz - az) * k, 0.6)) return;
        }
        o.hurry = clamp((need / left) * 1.06, 1.25 * o.pace, 1.8);
        o.state = 'cross';
        o.next = 1;
      } else if (++o.next >= o.path.length) {
        o.side = clamp(o.side, -0.4, 0.4);
        o.jam = 0;
        this.choose(o);
      }
      return;
    }
    if (o.rest && o.state === 'walk' && o.next > 6 && o.next < o.path.length - 6) {
      o.pause = o.rest;
      o.rest = 0;
    }
    if (o.pause > 0) {
      o.pause -= dt;
      want = 0;
    }
    // do not walk into the person ahead, or through the player
    const hx = Math.sin(o.yaw), hz = Math.cos(o.yaw);
    let step = 0;
    for (const q of this.list) {
      const ax = q.x - o.x, az = q.z - o.z;
      if (q === o || Math.abs(ax) > 1.7 || Math.abs(az) > 1.7) continue;
      const f = ax * hx + az * hz, s = ax * hz - az * hx;
      if (f < 0 || f > 1.6 || Math.abs(s) > 0.55) continue;
      if (q.v < 0.3 || Math.cos(q.yaw - o.yaw) < 0) step = s > 0 ? -1 : 1; // round someone who stands or comes towards us
      else want = Math.min(want, f < 0.8 ? 0.2 : q.v);
    }
    const p = player.pos, ax = p.x - o.x, az = p.z - o.z, f = ax * hx + az * hz, s = ax * hz - az * hx;
    if (Math.abs(p.y - o.y) < 1.6 && f > -0.3 && f < 3 && Math.abs(s) < 0.9) {
      step = s > 0 ? -1 : 1;
      if (f < 0.9 && Math.abs(s) < 0.5) want = 0;
    }
    if (o.state === 'cross') {
      // a car that is still rolling goes first
      let held = false;
      for (const b of this.world.movers) {
        if (b.prop.train) continue;
        if (b.vx * b.vx + b.vz * b.vz < 0.5) {
          // one that stopped in the way: wait a moment, then walk round the nearer end
          if (!under(b, o.x + hx * 0.8, o.z + hz * 0.8, 0.35)) continue;
          held = true;
          if (o.jam > 1.5) step = (b.prop.x - o.x) * hz - (b.prop.z - o.z) * hx > 0 ? -1 : 1;
          else want = 0;
          continue;
        }
        const cx = o.x + hx * 1.5, cz = o.z + hz * 1.5;
        const t = 0.9, x0 = Math.min(b.x0, b.x0 + b.vx * t) - 0.5, x1 = Math.max(b.x1, b.x1 + b.vx * t) + 0.5, z0 = Math.min(b.z0, b.z0 + b.vz * t) - 0.5, z1 = Math.max(b.z1, b.z1 + b.vz * t) + 0.5;
        if (cx > x0 && cx < x1 && cz > z0 && cz < z1) want = 0;
      }
      o.jam = held ? (o.jam || 0) + dt : Math.max(0, Math.min(o.jam || 0, 3) - dt);
      if (held && o.jam > 1.5) want = Math.min(want, 0.7);
    }
    const wide = o.state === 'cross' && o.jam > 0 ? 3.6 : 1.1;
    o.side = step ? clamp(o.side + step * 1.7 * dt, -wide, wide) : damp(o.side, 0, 1.2, dt);
    // steer for a point beside the lane; on a zebra that is a step ahead, not the far kerb
    if (o.state === 'cross') {
      const [ax, az] = o.path[0], [bx, bz] = o.path[1], l = Math.hypot(bx - ax, bz - az) || 1;
      const k = clamp(((o.x - ax) * (bx - ax) + (o.z - az) * (bz - az)) / l + 1.4, 0, l) / l;
      dx = ax + (bx - ax) * k - o.x;
      dz = az + (bz - az) * k - o.z;
      d = Math.hypot(dx, dz) || 1e-3;
    }
    const lx = dx;
    dx += (dz / d) * o.side;
    dz -= (lx / d) * o.side;
    const off = angleTo(o.yaw, Math.atan2(dx, dz));
    o.yaw += off * (1 - Math.exp(-5.5 * dt));
    if (Math.abs(off) > 1.2) want *= 0.25;
    o.v = damp(o.v, want, want > o.v ? 2.6 : 5, dt);
    const nx = o.x + Math.sin(o.yaw) * o.v * dt, nz = o.z + Math.cos(o.yaw) * o.v * dt;
    // a car door is not a door for everyone
    if (o.state === 'cross' && this.world.movers.some((b) => under(b, nx, nz, 0.2) && !under(b, o.x, o.z, 0.2))) return;
    if (o.side && !this.ways.clear(nx, nz, 0.2) && this.ways.clear(o.x, o.z, 0.2)) {
      o.side *= 0.5; // stepped aside into something: back towards the lane
      o.x += (goal[0] - o.x) * Math.min(1, (o.v * dt) / d);
      o.z += (goal[1] - o.z) * Math.min(1, (o.v * dt) / d);
    } else [o.x, o.z] = [nx, nz];
  }

  /** Nobody is walked through: the player is slowed and the other gives way. */
  bump(o, player) {
    const p = player.pos;
    if (player.state === 'held' || Math.abs(p.y - o.y) > 1.5) return;
    const dx = o.x - p.x, dz = o.z - p.z, d = Math.hypot(dx, dz) || 1e-3, r = BODY + 0.4;
    const nx = dx / d, nz = dz / d, into = player.vel.x * nx + player.vel.z * nz;
    if (into > 7.5 && d < 1.6 + into * 0.14 && !(o.shock > 0) && !(o.scare > 0)) o.scare = 0.01;
    if (d >= r) return;
    if (!o.role) {
      o.x += nx * (r - d);
      o.z += nz * (r - d);
      if (into > 0) {
        o.px += nx * Math.min(3.4, into * 0.55);
        o.pz += nz * Math.min(3.4, into * 0.55);
      }
    }
    if (into <= 0) return;
    player.vel.x -= nx * into * 0.72;
    player.vel.z -= nz * into * 0.72;
    if (into > 4 && !(o.hush > G.time)) {
      o.hush = G.time + 1.2;
      G.audio?.play('thud', clamp(into / 14, 0.2, 0.8));
      G.follow.shake = Math.max(G.follow.shake, into * 0.006);
    }
  }

  /** What someone does this frame, apart from being startled. */
  act(o, dt, player, close) {
    const p = player.pos;
    if (o.state !== 'post') {
      this.walk(o, dt, player);
      if (o.path) this.play(o, o.v > 0.12 ? (o.up > 0.3 ? 'stroll' : 'walk') : o.pause > 1.5 ? 'phone' : 'stand');
      return;
    }
    const talk = G.talk === o;
    const face = talk || (close < 2.4 && player.state === 'ground') ? Math.atan2(p.x - o.x, p.z - o.z) : o.home;
    o.yaw += angleTo(o.yaw, face) * (1 - Math.exp(-3.5 * dt));
    if (close > 30) o.waved = false;
    if (talk) this.play(o, 'talk');
    else if (close > 3 && close < 7.5 && !o.waved && player.state === 'ground' && Math.abs(p.y - o.y) < 1.5) {
      o.waved = true;
      this.play(o, 'wave');
    } else if (o.clip !== 'wave' || o.t >= 1) this.play(o, o.role.clip || 'stand');
  }

  update(dt, player) {
    const p = player.pos, cam = G.camera.position;
    this.frame++;
    if (this.was.distanceToSquared(p) > 1600) for (const o of this.walkers) this.spawn(o, p, 5, 85); // set down somewhere new
    this.was.copy(p);
    for (const q of G.props.loose) if (q.awake && q.far < 60 && q.v.x * q.v.x + q.v.z * q.v.z > 16) this.fright(q.c, 1.5);
    const raining = U.uRain.value > 0.3;
    for (const o of this.list) {
      o.far = Math.hypot(o.x - cam.x, o.y - cam.y, o.z - cam.z);
      const close = Math.hypot(o.x - p.x, o.z - p.z);
      if (!o.role && (close > this.reach + 10 || !o.path) && (this.frame + o.i) % 12 === 0) this.spawn(o, p, 48, this.reach);
      if (o.far > this.reach * 1.35 || (!o.role && !o.path)) {
        this.hide(o, true);
        continue;
      }
      this.hide(o, false);
      if (close < 6) this.bump(o, player);
      if (o.scare > 0 && (o.scare -= dt) <= 0) {
        this.play(o, 'startle');
        o.t = 0;
        o.shock = 1.9;
        if (!o.role) {
          o.px += ((o.x - p.x) / (close || 1)) * 1.6;
          o.pz += ((o.z - p.z) / (close || 1)) * 1.6;
        }
      }
      if (o.shock > 0) {
        o.shock -= dt;
        o.v = damp(o.v, 0, 8, dt);
        if (o.t >= 1) this.play(o, 'stand');
        if (close > 0.5) o.yaw += angleTo(o.yaw, Math.atan2(p.x - o.x, p.z - o.z)) * (1 - Math.exp(-5 * dt));
      } else this.act(o, dt, player, close);
      if (o.px || o.pz) {
        const nx = o.x + o.px * dt, nz = o.z + o.pz * dt;
        if (this.ways.free(nx, nz)) [o.x, o.z] = [nx, nz];
        const f = Math.exp(-5 * dt);
        o.px = Math.abs(o.px) < 0.02 ? 0 : o.px * f;
        o.pz = Math.abs(o.pz) < 0.02 ? 0 : o.pz * f;
      }
      if (!o.role) o.y = damp(o.y, this.ways.onBlock(o.x, o.z) ? CURB : 0.02, 14, dt);
      o.up = damp(o.up, o.brella && raining && !(o.shock > 0) && o.clip !== 'phone' ? 1 : 0, 4, dt);
      // eyes follow whoever stops close by, or swings past overhead
      const seen = close < (player.state === 'ground' ? 5.5 : 16) && player.state !== 'held' ? angleTo(o.yaw, Math.atan2(p.x - o.x, p.z - o.z)) : 9;
      o.turn = damp(o.turn, Math.abs(seen) < 1.9 ? clamp(seen, -1.05, 1.05) : 0, 5, dt);
      this.tick(o, dt);
      // the further away, the fewer poses a second
      const every = o.far < 24 ? 1 : o.far < 48 ? 2 : 4;
      if (o.moved || (this.frame + o.i) % every === 0) this.pose(o);
      o.moved = false;
      this.stage.move(o.i, o.x, o.y, o.z);
      this.batch.shade(o.shade, o.x, o.y - 0.012, o.z, 1);
    }
    if (this.frame % 8 === 1) this.levels();
    this.stage.tex.needsUpdate = true;
  }

  tick(o, dt) {
    const c = this.pack.clips[o.clip];
    // steps match the ground covered, so feet never slide
    const rate = c.speed ? o.v / (c.speed * o.size) : 1;
    o.t += (dt / c.dur) * rate;
    if (o.t > 1) o.t = c.loop ? o.t % 1 : 1;
    if (!o.old) return;
    const q = this.pack.clips[o.old];
    if (q.loop) o.u = (o.u + (dt / q.dur) * (q.speed ? o.v / (q.speed * o.size) : 1)) % 1;
    if ((o.k += dt / 0.28) >= 1) o.old = null;
  }

  hide(o, gone) {
    if (o.seen === !gone) return;
    o.seen = !gone;
    o.moved = true;
    this.stage.show(o.i, !gone);
    if (gone) this.batch.shade(o.shade, 0, -50, 0, 0);
  }

  /** The nearest few get the fine mesh. */
  levels() {
    const [[d0, n0], [d1, n1]] = this.near;
    const order = this.list.filter((o) => o.seen).sort((a, b) => a.far - b.far);
    order.forEach((o, i) => {
      const lod = i < n0 && o.far < d0 ? 0 : i < n0 + n1 && o.far < d1 ? 1 : 2;
      if (lod === o.lod) return;
      o.lod = lod;
      this.stage.level(o.i, o.look, lod);
    });
  }
}

// ---------------------------------------------------------------- quaternions
const DIR = new THREE.Vector3();
const GRIP = new Float32Array(3);
const HELD = new Float32Array(4);
const ZERO = new Float32Array(3);

/** Blend two poses, or part of them, taking each rotation the short way. */
function mix(a, b, k, out, i0, i1) {
  let i = i0;
  for (; i < Math.min(3, i1); i++) out[i] = a[i] + (b[i] - a[i]) * k;
  for (; i < i1; i += 4) {
    const s = a[i] * b[i] + a[i + 1] * b[i + 1] + a[i + 2] * b[i + 2] + a[i + 3] * b[i + 3] < 0 ? -1 : 1;
    for (let j = i; j < i + 4; j++) out[j] = a[j] + (b[j] * s - a[j]) * k;
  }
}

/** out[i..] = a * b */
function turn(out, i, ax, ay, az, aw, bx, by, bz, bw) {
  const x = aw * bx + ax * bw + ay * bz - az * by, y = aw * by - ax * bz + ay * bw + az * bx, z = aw * bz + ax * by - ay * bx + az * bw;
  out[i + 3] = aw * bw - ax * bx - ay * by - az * bz;
  out[i] = x;
  out[i + 1] = y;
  out[i + 2] = z;
}

/** Rotate a vector by the quaternion at q[i..]. */
function spin(q, i, x, y, z, out, o) {
  const qx = q[i], qy = q[i + 1], qz = q[i + 2], qw = q[i + 3];
  const tx = 2 * (qy * z - qz * y), ty = 2 * (qz * x - qx * z), tz = 2 * (qx * y - qy * x);
  out[o] = x + qw * tx + qy * tz - qz * ty;
  out[o + 1] = y + qw * ty + qz * tx - qx * tz;
  out[o + 2] = z + qw * tz + qx * ty - qy * tx;
}

/** Three rows of a matrix that takes the rest pose to this one. */
function bone(D, i, q, r, s, x, y, z, rest, j) {
  const a = q[r], b = q[r + 1], c = q[r + 2], w = q[r + 3];
  const m0 = (1 - 2 * (b * b + c * c)) * s, m1 = 2 * (a * b - w * c) * s, m2 = 2 * (a * c + w * b) * s;
  const m3 = 2 * (a * b + w * c) * s, m4 = (1 - 2 * (a * a + c * c)) * s, m5 = 2 * (b * c - w * a) * s;
  const m6 = 2 * (a * c - w * b) * s, m7 = 2 * (b * c + w * a) * s, m8 = (1 - 2 * (a * a + b * b)) * s;
  const u = rest[j], v = rest[j + 1], k = rest[j + 2];
  D[i] = m0;
  D[i + 1] = m1;
  D[i + 2] = m2;
  D[i + 3] = x - m0 * u - m1 * v - m2 * k;
  D[i + 4] = m3;
  D[i + 5] = m4;
  D[i + 6] = m5;
  D[i + 7] = y - m3 * u - m4 * v - m5 * k;
  D[i + 8] = m6;
  D[i + 9] = m7;
  D[i + 10] = m8;
  D[i + 11] = z - m6 * u - m7 * v - m8 * k;
}
