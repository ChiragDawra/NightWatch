import * as THREE from 'three';
import { G, clamp } from './runtime.js';

// Everything on the street that reacts. Loose objects are small rigid bodies,
// lamps and signals sway and flicker, hydrants burst, parked cars rock, slide
// and set off their alarms. Rendering lives in scene/Props.jsx; this file only
// moves matrices.

const GRAVITY = 21;
const BODY = 0.42; // the player's radius and height, as in player.js
const TALL = 1.75;

// half: half extents. m: mass in kg, roughly. b: bounce.
const LOOSE = {
  bin: { half: [0.33, 0.5, 0.33], m: 16, b: 0.28, s: 'clang' },
  newsbox: { half: [0.24, 0.59, 0.21], m: 30, b: 0.2, s: 'clang' },
  bag: { half: [0.33, 0.3, 0.33], m: 7, b: 0.05, s: 'thud' },
  crate: { half: [0.43, 0.39, 0.43], m: 12, b: 0.25, s: 'wood' },
  cone: { half: [0.2, 0.35, 0.2], m: 3, b: 0.4, s: 'thud' },
  barrel: { half: [0.3, 0.45, 0.3], m: 34, b: 0.25, s: 'clang' },
  board: { half: [0.32, 0.5, 0.26], m: 10, b: 0.2, s: 'wood' },
  // long ones are met along their whole length, not as a disc
  barrier: { half: [0.92, 0.66, 0.2], m: 17, b: 0.2, s: 'clang', long: 0.72 },
  bike: { half: [0.86, 0.52, 0.2], m: 24, b: 0.18, s: 'clang', long: 0.62 },
  ball: { half: [0.13, 0.13, 0.13], m: 1.4, b: 0.74, s: 'ball', round: true },
};
const SOLID = {
  lamp: [[-0.13, 0, -0.13, 0.13, 7.0, 0.13], [0, 6.85, -0.12, 2.7, 7.1, 0.12]],
  signal: [[-0.15, 0, -0.15, 0.15, 5.9, 0.15], [0, 5.7, -0.12, 4.8, 5.94, 0.12]],
  hydrant: [[-0.24, 0, -0.22, 0.24, 0.8, 0.22]],
  vend: [[-0.55, 0, -0.38, 0.55, 1.92, 0.4]],
  meter: [[-0.11, 0, -0.09, 0.11, 1.46, 0.09]],
  ubox: [[-0.52, 0, -0.3, 0.52, 1.39, 0.3]],
  mailbox: [[-0.28, 0, -0.26, 0.28, 1.25, 0.26]],
  terminal: [[-0.34, 0, -0.14, 0.34, 2.06, 0.14]],
  projector: [[-0.46, 0, -0.46, 0.46, 0.13, 0.46]],
  rack: [[-0.05, 0, -0.38, 0.05, 0.88, 0.38]],
  cart: [[-1.02, 0, -0.5, 1.02, 1.05, 0.5]],
};
// what drives here: half extents and the height one can stand at (city_vehicles.py)
export const CAR = {
  Sedan: { half: [2.42, 0.72, 0.96], y: [0, 1.42], paint: ['#0b0c10', '#14161c', '#1a2130', '#0e0f12', '#3a3e46', '#26080c'] },
  Hatch: { half: [2.02, 0.74, 0.92], y: [0, 1.47], paint: ['#8a1a1c', '#a2a6ad', '#23485a', '#a39e8f', '#343a47', '#a65a22', '#1b1d22'] },
  Cab: { half: [2.28, 0.83, 0.95], y: [0, 1.64], paint: ['#d8930c'] },
  Ev: { half: [2.32, 0.76, 0.96], y: [0, 1.51], paint: ['#adb2ba', '#434d5c', '#101319', '#18324f', '#7a828d', '#5c1f2b'] },
  Robo: { half: [2.12, 0.87, 0.95], y: [0, 1.74], paint: ['#b4b9c1'] },
  Van: { half: [2.72, 1.09, 1.03], y: [0, 2.17], paint: ['#a9a9a4', '#989da4', '#b0aea6'] },
  Bus: { half: [5.24, 1.52, 1.29], y: [0, 3.05], paint: ['#a7afba'] },
};
const PARKED = ['Sedan', 'Hatch', 'Ev', 'Sedan', 'Hatch', 'Ev', 'Hatch', 'Sedan', 'Robo', 'Hatch', 'Ev'];
const DETAIL = [14, 40]; // metres up to which the finer models are drawn
const NEWS = ['#8a1d1a', '#1c3f78', '#c08a14', '#1d5a3c', '#7a2f66'];
const BIKES = ['#c9452e', '#1f6f8b', '#d9a21b', '#3b3f46', '#4f8a4b'];

const UP = new THREE.Vector3(0, 1, 0);
const ONE = new THREE.Vector3(1, 1, 1);
const v = new THREE.Vector3();
const v2 = new THREE.Vector3();
const n = new THREE.Vector3();
const t = new THREE.Vector3();
const q = new THREE.Quaternion();
const q2 = new THREE.Quaternion();
const e = new THREE.Euler();
const m = new THREE.Matrix4();
const m2 = new THREE.Matrix4();
const col = new THREE.Color();
const rnd = (a, b) => a + Math.random() * (b - a);
const model = (k) => `SM_${k[0].toUpperCase()}${k.slice(1)}`;

export class Props {
  constructor(data, world, batch) {
    this.world = world;
    this.batch = batch;
    this.loose = [];
    this.poles = [];
    this.cars = [];
    this.hydrants = [];
    this.vends = [];
    this.fixed = []; // bolted down, but they rattle
    this.jets = [];
    this.lively = new Set(); // poles and cars that are still moving
    this.hoops = data.hoops || [];
    this.all = data.props.map((d, i) => this.make(d, i));
    let lamp = 0;
    for (const o of this.poles) if (o.k === 'lamp') o.halo = lamp++; // same order as data.lamps
  }

  make(d, i) {
    const [x, y, z] = d.p;
    const o = { i, k: d.k, d, x, y, z, r: d.r, far: 0, q0: new THREE.Quaternion().setFromAxisAngle(UP, d.r) };
    const spec = LOOSE[d.k];
    if (spec) {
      Object.assign(o, { spec, reach: Math.max(...spec.half), v: new THREE.Vector3(), w: new THREE.Vector3(), awake: false, rest: 0, lost: 0 });
      o.home = new THREE.Vector3(x, y + spec.half[1], z);
      o.c = o.home.clone();
      o.q = o.q0.clone();
      const paint = d.k === 'bike' ? BIKES[d.c % BIKES.length] : d.k === 'newsbox' ? NEWS[(d.c ?? Math.abs(Math.round(x * 7 + z * 3))) % NEWS.length] : null;
      o.h = this.batch.add(model(d.k), paint && col.set(paint), 1);
      this.loose.push(o);
    } else if (d.k === 'car' || d.k === 'van') {
      const n = Math.abs(Math.round(x * 3 + z * 5)) + d.c;
      vehicle(this.batch, o, d.k === 'van' ? 'Van' : d.t ? 'Cab' : PARKED[n % PARKED.length], n, 0.035);
      springs(o);
      const s = o.car;
      const along = Math.abs(Math.cos(d.r)) > 0.7;
      const hx = along ? s.half[0] : s.half[2], hz = along ? s.half[2] : s.half[0];
      o.box = this.world.add({ x0: x - hx, y0: y, z0: z - hz, x1: x + hx, y1: y + s.y[1], z1: z + hz, kind: 'c', prop: o });
      this.cars.push(o);
    } else {
      o.h = this.batch.add(model(d.k), null, 1);
      o.boxes = (SOLID[d.k] || []).map((b, j) => this.solid(o, b, j));
      if (d.k === 'lamp' || d.k === 'signal') {
        Object.assign(o, { sway: 0, age: 9, dir: new THREE.Vector3(1, 0, 0), flick: 0, dark: 0, on: 1 });
        this.poles.push(o);
        if (d.k === 'signal') o.lights = this.batch.add('SIGNAL', null, 1);
      } else if (d.k === 'hydrant') this.hydrants.push(o);
      else {
        Object.assign(o, { sway: 0, age: 9, dir: new THREE.Vector3(1, 0, 0) });
        (d.k === 'vend' ? this.vends : this.fixed).push(o);
      }
    }
    this.rest(o);
    return o;
  }

  /** World box of a part given in the prop's own frame (turned by r). */
  solid(o, [ax, ay, az, bx, by, bz], j) {
    const c = Math.cos(o.r), s = Math.sin(o.r);
    const xs = [ax * c + az * s, bx * c + bz * s, ax * c + bz * s, bx * c + az * s].map((k) => k + o.x);
    const zs = [-ax * s + az * c, -bx * s + bz * c, -ax * s + bz * c, -bx * s + az * c].map((k) => k + o.z);
    const slim = o.k === 'lamp' || o.k === 'signal';
    return this.world.add({ x0: Math.min(...xs), y0: o.y + ay, z0: Math.min(...zs), x1: Math.max(...xs), y1: o.y + by, z1: Math.max(...zs), kind: 'p', prop: o, thin: slim, perch: slim && j === 1 });
  }

  /** Write the matrix of an object at rest. */
  rest(o) {
    if (o.spec) this.pose(o);
    else {
      m.compose(v.set(o.x, o.y, o.z), o.q0, ONE);
      this.batch.set(o.h, m);
      this.batch.shade(o.h, o.x, o.y, o.z, 1, o.q0);
      if (o.lights) this.signal(o, m);
    }
  }

  pose(o) {
    m.compose(o.c, o.q, ONE);
    m.multiply(m2.makeTranslation(0, -o.spec.half[1], 0));
    this.batch.set(o.h, m);
    // the shadow stays on the ground and shrinks as the object leaves it
    const y = o.awake ? o.under ?? 0 : o.c.y - o.spec.half[1];
    const turn = o.spec.long ? q2.setFromAxisAngle(UP, Math.atan2(2 * (o.q.w * o.q.y - o.q.x * o.q.z), 1 - 2 * (o.q.y * o.q.y + o.q.z * o.q.z))) : undefined;
    this.batch.shade(o.h, o.c.x, y, o.c.z, clamp(1.15 - (o.c.y - o.spec.half[1] - y) * 0.3, 0, 1), turn);
  }

  signal(o, base) {
    const s = G.signal?.(o.d.ax) ?? 'g';
    o.shown = s;
    m2.makeTranslation(0, s === 'r' ? 5.58 : s === 'a' ? 5.22 : 4.86, 0).premultiply(base);
    this.batch.set(o.lights, m2);
    this.batch.light(o.lights, s === 'r' ? col.setRGB(1, 0.07, 0.05) : s === 'a' ? col.setRGB(1, 0.5, 0.05) : col.setRGB(0.1, 1, 0.45), o.on);
  }

  // ---- impulses

  /** Throw a loose object: a velocity change, and how much it tumbles. */
  kick(o, x, y, z, spin = 1) {
    o.awake = true;
    o.rest = 0;
    o.v.x += x;
    o.v.y += y;
    o.v.z += z;
    n.set(x, 0, z);
    const s = n.length();
    if (s > 0.1) o.w.addScaledVector(t.crossVectors(UP, n.divideScalar(s)), (s / o.reach) * 0.55 * spin);
    o.w.x += rnd(-1, 1) * spin;
    o.w.y += rnd(-2.5, 2.5) * spin;
    o.w.z += rnd(-1, 1) * spin;
    const l = o.w.length();
    if (l > 16) o.w.multiplyScalar(16 / l);
  }

  /** Something hit a solid object: the player, a car, a line or a shockwave. */
  hit(o, power, dx, dz, by = 'body') {
    if (power < 1.5 && by === 'body') return;
    const k = o.k;
    if (k === 'lamp' || k === 'signal') {
      o.dir.set(dx || 1e-3, 0, dz).normalize();
      o.sway = Math.max(o.sway * Math.exp(-o.age * 1.6), clamp(power * 0.0065, 0.012, 0.16));
      o.age = 0;
      o.flick = Math.max(o.flick, clamp(power * 0.11, 0.25, 2.6));
      if (power > 17) {
        o.dark = 16;
        G.burst?.('spark', o.x + Math.cos(o.r) * 2.2, o.y + 6.9, o.z - Math.sin(o.r) * 2.2, 26);
        G.audio?.play('zap');
      }
      this.lively.add(o);
      G.audio?.play('pole', clamp(power / 14, 0.25, 1.4));
    } else if (k === 'hydrant') {
      if (power > 7 && !o.open) this.open(o, dx, dz, power);
      else G.audio?.play('clang', 0.4);
    } else if (k === 'vend') {
      G.audio?.play('clang', 0.8);
      this.rattle(o, 0.02, dx, dz);
      G.onVend?.(o.d.i);
    } else if (o.dir) {
      this.rattle(o, clamp(power * (k === 'meter' ? 0.011 : 0.0035), 0.01, k === 'meter' ? 0.2 : 0.06), dx, dz);
      G.audio?.play(k === 'meter' || k === 'rack' ? 'pole' : 'clang', clamp(power / 16, 0.2, 1));
      if (k === 'cart' && power > 9) G.burst?.('dust', o.x, o.y + 1.2, o.z, 8);
    } else if (o.car) this.rock(o, power, dx, dz);
  }

  rattle(o, by, dx, dz) {
    o.dir.set(dx || 1e-3, 0, dz).normalize();
    o.sway = Math.max(o.sway * Math.exp(-o.age * 3), by);
    o.age = 0;
    this.lively.add(o);
  }

  rock(o, power, dx, dz) {
    const heavy = o.m === 'Bus' ? 0.12 : o.m === 'Van' ? 0.6 : 1;
    const c = Math.cos(o.r), s = Math.sin(o.r);
    const along = dx * c - dz * s, side = dx * s + dz * c;
    o.vt -= along * power * 0.03 * heavy;
    o.vr += side * power * 0.05 * heavy;
    o.vh -= power * 0.03 * heavy;
    if (!o.moving) {
      o.vx += dx * power * 0.16 * heavy;
      o.vz += dz * power * 0.16 * heavy;
    }
    if (power > 6) {
      if (o.moving) o.shock = 1.8;
      else o.alarm = 7;
      if (power > 15) {
        o.dent = Math.max(0.86, o.dent - 0.05);
        G.burst?.('glass', o.x + o.dx, o.y + 1.1, o.z + o.dz, 22);
        G.audio?.play('glass');
      }
    }
    G.audio?.play('car', clamp(power / 13, 0.3, 1.5));
    if (!o.moving) this.lively.add(o); // traffic.js runs the springs of moving cars
  }

  open(o, dx, dz, power) {
    o.open = 26;
    o.boxes.forEach((b) => this.world.drop(b));
    // the cast body flies off as a loose object
    Object.assign(o, {
      spec: { half: [0.23, 0.4, 0.23], m: 40, b: 0.2, s: 'clang' },
      reach: 0.4,
      v: new THREE.Vector3(),
      w: new THREE.Vector3(),
      awake: true,
      rest: 0,
      lost: 0,
      c: new THREE.Vector3(o.x, o.y + 0.5, o.z),
      q: o.q0.clone(),
      home: new THREE.Vector3(o.x, o.y + 0.4, o.z),
    });
    const f = Math.min(9, power * 0.45);
    this.kick(o, dx * f, 7.5, dz * f);
    this.jets.push(o);
    G.audio?.play('burst');
    G.audio?.play('clang', 1);
  }

  /** Ground slam or a vehicle crash: push everything within reach outward. */
  slam(p, reach, power) {
    for (const o of this.loose) {
      const dx = o.c.x - p.x, dz = o.c.z - p.z, d = Math.hypot(dx, dz);
      if (d > reach || Math.abs(o.c.y - p.y) > 3) continue;
      const f = (1 - d / reach) * power * clamp(22 / (o.spec.m + 8), 0.4, 1.3);
      this.kick(o, (dx / (d || 1)) * f, f * 0.8 + 2, (dz / (d || 1)) * f);
    }
    for (const list of [this.poles, this.cars, this.hydrants, this.fixed]) {
      for (const o of list) {
        const dx = o.x + (o.dx || 0) - p.x, dz = o.z + (o.dz || 0) - p.z, d = Math.hypot(dx, dz);
        if (d > reach + 1.5 || Math.abs(o.y - p.y) > 3) continue;
        const f = (1 - d / (reach + 1.5)) * power;
        if (o.box) o.vh += f * 0.16;
        this.hit(o, f, dx / (d || 1), dz / (d || 1), 'slam');
      }
    }
  }

  /**
   * What a line shot along `dir` would catch: { o, x, y, z } or null. The aim
   * is forgiving, because these are small targets from a moving character.
   */
  aim(from, dir, max, extra = []) {
    const wall = this.world.ray(from, dir, max);
    const stop = wall ? wall.t + 1.2 : max;
    let best = null, score = 1;
    const test = (o, x, y, z, r) => {
      const dx = x - from.x, dy = y - from.y, dz = z - from.z;
      const k = dx * dir.x + dy * dir.y + dz * dir.z;
      if (k < 2 || k > max || (k > stop && wall?.box.prop !== o)) return;
      const off = Math.sqrt(Math.max(0, dx * dx + dy * dy + dz * dz - k * k));
      const s = off / (r + 0.35 + k * 0.022) + k * 0.004;
      if (s < score) {
        score = s;
        best = { o, x, y, z };
      }
    };
    const near = (x, z) => Math.abs(x - from.x) < max && Math.abs(z - from.z) < max;
    for (const o of this.loose) if (near(o.c.x, o.c.z)) test(o, o.c.x, o.c.y, o.c.z, o.reach);
    for (const o of this.cars) if (near(o.x, o.z)) test(o, o.x + o.dx, o.y + 0.8, o.z + o.dz, 1.5);
    for (const o of this.poles) if (near(o.x, o.z)) test(o, o.x, clamp(from.y + dir.y * 12, o.y + 0.6, o.y + 6.6), o.z, 0.4);
    for (const o of this.hydrants) if (!o.open && near(o.x, o.z)) test(o, o.x, o.y + 0.5, o.z, 0.4);
    for (const o of this.vends) if (near(o.x, o.z)) test(o, o.x, o.y + 1.1, o.z, 0.8);
    for (const o of this.fixed) if (near(o.x, o.z)) test(o, o.x, o.y + 0.8, o.z, o.k === 'cart' ? 0.9 : 0.4);
    for (const o of extra) test(o, o.x, o.y, o.z, o.size);
    return best;
  }

  /** The line reaches its target: yank it in, or fling it away when close. */
  yank(o, player, dir) {
    if (!o.spec) {
      const x = o.x + (o.dx || 0) - player.x, z = o.z + (o.dz || 0) - player.z, d = Math.hypot(x, z) || 1;
      this.hit(o, 12, -x / d, -z / d, 'line');
      return;
    }
    v.set(player.x - o.c.x, 0, player.z - o.c.z);
    const d = v.length() || 1;
    const light = clamp(20 / (o.spec.m + 6), 0.55, 1.2);
    const f = Math.min(19, d * 1.05) * light;
    if (d < 7) this.kick(o, dir.x * 21 * light, 5 + Math.max(0, dir.y) * 16 * light, dir.z * 21 * light);
    else this.kick(o, (v.x / d) * f, 6.5, (v.z / d) * f);
    G.audio?.play(o.spec.s, 0.6);
  }

  // ---- per frame

  update(dt, player, movers) {
    for (const o of this.loose) this.contact(o, player, movers, dt);
    for (const o of this.jets) this.contact(o, player, movers, dt);
    this.water(dt, player);
    for (const o of this.lively) if (o.box ? this.settle(o, dt) : this.swing(o, dt)) this.lively.delete(o);
    for (const o of this.poles) {
      if (!o.lights || o.far > 220 || o.shown === G.signal?.(o.d.ax)) continue;
      m.compose(v.set(o.x, o.y, o.z), o.q0, ONE);
      this.signal(o, m);
    }
  }

  contact(o, player, movers, dt) {
    const p = player.pos, pv = player.vel;
    let dx = o.c.x - p.x, dz = o.c.z - p.z;
    if (o.spec.long && dx * dx + dz * dz < 6) {
      // nearest point along the object's own long axis
      const ax = 1 - 2 * (o.q.y * o.q.y + o.q.z * o.q.z), az = 2 * (o.q.x * o.q.z - o.q.w * o.q.y);
      const k = clamp(-(dx * ax + dz * az), -o.spec.long, o.spec.long);
      dx += ax * k;
      dz += az * k;
    }
    const flat = dx * dx + dz * dz;
    if (flat < 5 && player.state !== 'held') {
      const r = Math.min(o.spec.half[0], o.spec.half[2]) + BODY;
      const top = o.c.y + o.spec.half[1], low = o.c.y - o.spec.half[1];
      if (flat < r * r && p.y < top && p.y + TALL > low) {
        const d = Math.sqrt(flat) || 1e-3;
        const nx = dx / d, nz = dz / d;
        const into = (pv.x - o.v.x) * nx + (pv.z - o.v.z) * nz;
        const drop = p.y > o.c.y ? Math.max(0, -pv.y - 4) * 0.4 : 0;
        const f = Math.max(into, 0) + drop;
        o.c.x += nx * (r - d);
        o.c.z += nz * (r - d);
        if (f > 0.4) {
          const lift = f > 3 ? 1.2 + f * 0.26 : 0;
          this.kick(o, nx * f * 1.22, lift, nz * f * 1.22, clamp(f / 7, 0.05, 1));
          const cost = Math.max(into, 0) * (o.spec.m / (o.spec.m + 78));
          pv.x -= nx * cost;
          pv.z -= nz * cost;
          if (f > 3) {
            G.audio?.play(o.spec.s, clamp(f / 11, 0.25, 1));
            if (f > 8) G.follow.shake = Math.max(G.follow.shake, f * 0.006);
          }
        } else if (!o.awake) this.pose(o);
      }
    }
    // traffic runs street clutter over
    if (o.awake || flat < 3600) {
      for (const b of movers) {
        if (o.c.x < b.x0 - 0.3 || o.c.x > b.x1 + 0.3 || o.c.z < b.z0 - 0.3 || o.c.z > b.z1 + 0.3 || o.c.y > b.y1 || o.c.y < b.y0) continue;
        const s = Math.hypot(b.vx, b.vz);
        if (s < 1) continue;
        this.kick(o, b.vx * 1.15 - o.v.x + rnd(-2, 2), 3 + s * 0.3, b.vz * 1.15 - o.v.z + rnd(-2, 2));
        o.c.x += (b.vx / s) * 0.5;
        o.c.z += (b.vz / s) * 0.5;
        if (flat < 2500) G.audio?.play(o.spec.s, 0.7);
      }
    }
    if (o.awake) this.fly(o, dt);
    else if (o.lost > 0 && (o.lost -= dt) <= 0) {
      // put it back once nobody is around to see
      if (flat < 6000) o.lost = 6;
      else {
        o.c.copy(o.home);
        o.q.copy(o.q0);
        this.pose(o);
      }
    }
  }

  fly(o, dt) {
    const { half, b, round } = o.spec;
    const c = o.c, vel = o.v, w = o.w;
    vel.y -= GRAVITY * dt;
    c.addScaledVector(vel, dt);
    const spin = w.length();
    if (spin > 0.01) o.q.premultiply(q.setFromAxisAngle(t.copy(w).divideScalar(spin), spin * dt)).normalize();

    // distance from the centre to the lowest corner, for the current tumble
    const a = m.makeRotationFromQuaternion(o.q).elements;
    const low = round ? half[1] : Math.abs(a[1]) * half[0] + Math.abs(a[5]) * half[1] + Math.abs(a[9]) * half[2];
    const floor = (o.under = this.world.floor(c.x, c.y + 0.12, c.z, 0.04));
    let touch = false;
    if (c.y - low < floor) {
      c.y = floor + low;
      touch = true;
      const hit = -vel.y;
      if (hit > 0) vel.y = hit > 1.6 ? hit * b : 0;
      if (hit > 4 && o.far < 40) G.audio?.play(o.spec.s, clamp(hit / 16, 0.08, 0.6));
      const f = Math.exp(-(round ? 0.45 : 5.5) * dt - (hit > 1 && !round ? 0.12 : 0));
      vel.x *= f;
      vel.z *= f;
      if (round) w.set(vel.z / half[1], w.y * 0.98, -vel.x / half[1]);
      else {
        // fall onto the nearest face
        const up = [a[1], a[5], a[9]].map(Math.abs);
        const i = up.indexOf(Math.max(...up));
        const s = Math.sign(a[i * 4 + 1]) || 1;
        t.set(a[i * 4] * s, a[i * 4 + 1] * s, a[i * 4 + 2] * s).cross(UP);
        w.multiplyScalar(Math.exp(-5 * dt)).addScaledVector(t, 46 * dt);
      }
    }
    // walls
    const r = Math.min(half[0], half[2]) * 0.95;
    for (const x of this.world.near(c.x, c.z)) {
      if (x.prop === o || c.y - low * 0.5 > x.y1 || c.y + half[1] < x.y0) continue;
      const nx = c.x - clamp(c.x, x.x0, x.x1), nz = c.z - clamp(c.z, x.z0, x.z1);
      const d = Math.hypot(nx, nz);
      if (d >= r) continue;
      if (d < 1e-4) {
        // centre inside the box: leave by the nearest side
        const s = [c.x - x.x0, x.x1 - c.x, c.z - x.z0, x.z1 - c.z];
        const k = s.indexOf(Math.min(...s));
        if (k === 0) c.x = x.x0 - r;
        else if (k === 1) c.x = x.x1 + r;
        else if (k === 2) c.z = x.z0 - r;
        else c.z = x.z1 + r;
        if (k < 2) vel.x *= -b;
        else vel.z *= -b;
        continue;
      }
      const ux = nx / d, uz = nz / d;
      c.x += ux * (r - d);
      c.z += uz * (r - d);
      const into = vel.x * ux + vel.z * uz;
      if (into < 0) {
        vel.x -= ux * into * (1 + b);
        vel.z -= uz * into * (1 + b);
        w.multiplyScalar(0.7);
        if (into < -5 && x.prop && !x.prop.spec) this.hit(x.prop, -into * clamp(o.spec.m / 40, 0.2, 1), -ux, -uz, 'prop');
      }
    }
    if (o.k === 'ball') this.basket(o);
    if (touch && vel.lengthSq() < 0.05 && w.lengthSq() < 0.12) {
      if ((o.rest += dt) > 0.35) {
        o.awake = false;
        o.lost = 45;
        vel.set(0, 0, 0);
        w.set(0, 0, 0);
      }
    } else o.rest = 0;
    this.pose(o);
  }

  basket(o) {
    for (const [x, y, z] of this.hoops) {
      const d = Math.hypot(o.c.x - x, o.c.z - z);
      if (o.v.y < 0 && d < 0.42 && Math.abs(o.c.y - y) < 0.22 && !(o.cool > G.time)) {
        o.cool = G.time + 2;
        G.onHoop?.();
      }
      // a little help: the rim draws in shots that were nearly right
      if (o.v.y < 1 && d < 1.3 && o.c.y > y - 0.1 && o.c.y < y + 1.6) {
        o.v.x += (x - o.c.x) * 0.22;
        o.v.z += (z - o.c.z) * 0.22;
      }
    }
  }

  water(dt, player) {
    for (let i = this.jets.length - 1; i >= 0; i--) {
      const o = this.jets[i];
      o.open -= dt;
      const far = Math.hypot(player.pos.x - o.x, player.pos.z - o.z);
      if (o.open > 0) {
        const k = clamp(o.open / 3, 0.25, 1);
        if (far < 90) G.burst?.('water', o.x, o.y + 0.2, o.z, 2, k);
        if (far < 0.95 && player.pos.y < o.y + 6 * k && player.state !== 'held') {
          if (player.vel.y < 6) G.audio?.play('burst', 0.5);
          player.launch(19 * k);
        }
      } else if (far > 70) {
        // the city sends someone to fix it
        this.jets.splice(i, 1);
        o.open = 0;
        o.spec = o.c = undefined;
        o.awake = false;
        o.boxes.forEach((b) => this.world.cells(b, (l) => l.push(b)));
        this.rest(o);
      }
    }
  }

  /** Poles: a damped sway, and a lamp that takes a moment to recover. */
  swing(o, dt) {
    o.age += dt;
    if (!o.on) {
      // no lamp in it: a short hard rattle
      q.setFromAxisAngle(t.crossVectors(UP, o.dir), o.sway * Math.exp(-o.age * 3) * Math.sin(o.age * 26)).multiply(o.q0);
      this.batch.set(o.h, m.compose(v.set(o.x, o.y, o.z), q, ONE));
      return o.age > 1.8;
    }
    o.flick -= dt;
    o.dark -= dt;
    const a = o.sway * Math.exp(-o.age * 1.6) * Math.sin(o.age * 13);
    const on = o.dark > 0 ? (o.dark > 15.2 && Math.random() > 0.5 ? 1.6 : 0.02) : o.flick > 0 ? (Math.random() > 0.45 ? 1 : 0.15) : 1;
    o.on = on;
    q.setFromAxisAngle(t.crossVectors(UP, o.dir), a).multiply(o.q0);
    m.compose(v.set(o.x, o.y, o.z), q, ONE);
    this.batch.set(o.h, m);
    if (o.k === 'lamp') {
      this.batch.light(o.h, col.setRGB(1, 1, 1), on);
      if (G.halos && o.halo < G.halos.count) {
        G.halos.setX(o.halo, on);
        G.halos.needsUpdate = true;
      }
    } else this.signal(o, m);
    return o.age > 3.2 && o.flick < 0 && o.dark < 0;
  }

  /** Cars: springs for heave, pitch and roll, friction for the slide. */
  settle(o, dt) {
    spring(o, dt);
    const f = Math.exp(-7 * dt);
    o.vx *= f;
    o.vz *= f;
    const x = clamp(o.dx + o.vx * dt, -0.95, 0.95), z = clamp(o.dz + o.vz * dt, -0.95, 0.95);
    const b = o.box;
    b.x0 += x - o.dx;
    b.x1 += x - o.dx;
    b.z0 += z - o.dz;
    b.z1 += z - o.dz;
    o.dx = x;
    o.dz = z;
    this.car(o, v.set(o.x + x, o.y, o.z + z), o.q0);
    o.alarm -= dt;
    const blink = o.alarm > 0 && Math.sin(o.alarm * 14) > 0;
    this.batch.light(o.h, col.setRGB(1, blink ? 0.75 : 1, blink ? 0.4 : 1), blink ? 1.5 : 0.035);
    if (o.alarm > 0 && o.far < 70 && (o.beep = (o.beep || 0) - dt) < 0) {
      o.beep = 0.46;
      G.audio?.play('alarm', clamp(1 - o.far / 70, 0, 1));
    }
    return o.alarm <= 0 && Math.abs(o.heave) + Math.abs(o.tip) + Math.abs(o.roll) < 0.002 && Math.abs(o.vh) + Math.abs(o.vt) + Math.abs(o.vr) < 0.02;
  }

  /** Draw a car at a point, turned by `yaw`, leaning on its springs. */
  car(o, at, yaw) {
    q.copy(yaw).multiply(q2.setFromEuler(e.set(clamp(o.roll, -0.16, 0.16), 0, clamp(o.tip, -0.12, 0.12))));
    at.y += clamp(o.heave, -0.12, 0.5);
    m.compose(at, q, v2.set(1, o.dent, 1));
    this.batch.set(o.h, m);
    this.batch.shade(o.h, at.x, o.y, at.z, 1, yaw);
  }

  /** Hide what is out of sight range and remember distances for sound. */
  cull(cam, range) {
    for (const o of this.all) {
      const x = o.c ? o.c.x : o.x, z = o.c ? o.c.z : o.z;
      o.far = Math.hypot(x - cam.x, z - cam.z);
      // lamps and signals carry the street into the distance
      const reach = o.k === 'lamp' || o.k === 'signal' ? range * 2.1 : o.box ? range * 1.35 : range;
      const show = o.far + Math.max(0, cam.y - 30) * 0.5 < reach;
      if (show && o.car) detail(this.batch, o, Math.hypot(o.far, cam.y - o.y));
      if (show === o.show) continue;
      o.show = show;
      this.batch.show(o.h, show);
      if (o.lights) this.batch.show(o.lights, show);
    }
  }
}

/** Give an object the body of a car. `n` picks the paint. */
export function vehicle(batch, o, name, n, light) {
  const car = CAR[name];
  return Object.assign(o, { m: name, car, lod: 0, h: batch.add(`SM_${name}`, col.set(car.paint[n % car.paint.length]), light) });
}

/** Swap in the model that fits the distance. */
export function detail(batch, o, far) {
  const k = G.tier?.name === 'low' ? 0.42 : 1;
  const lod = far < DETAIL[0] * k ? 0 : far < DETAIL[1] * k ? 1 : 2;
  if (lod === o.lod) return;
  o.lod = lod;
  batch.level(o.h, `SM_${o.m}${lod || ''}`);
}

/** Suspension state shared by parked cars and traffic. */
export function springs(o) {
  return Object.assign(o, { dx: 0, dz: 0, vx: 0, vz: 0, heave: 0, vh: 0, tip: 0, vt: 0, roll: 0, vr: 0, alarm: 0, dent: 1 });
}

export function spring(o, dt) {
  o.vh += (-o.heave * 190 - o.vh * 7) * dt;
  o.heave += o.vh * dt;
  o.vt += (-o.tip * 120 - o.vt * 5) * dt;
  o.tip += o.vt * dt;
  o.vr += (-o.roll * 130 - o.vr * 5) * dt;
  o.roll += o.vr * dt;
}
