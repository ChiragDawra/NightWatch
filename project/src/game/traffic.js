import * as THREE from 'three';
import { G, clamp } from './runtime.js';
import { detail, spring, springs, vehicle } from './props.js';

// Everything that travels: cars on their rounds, the elevated train, drones.
// Cars keep to the right, stop at red, brake for anything in front of them,
// and are solid: they knock the player over and can be stood on.

export const XS = { '-182': 12, '-121': 9, '-63': 9, 0: 14, 63: 9, 121: 9, 182: 12 }; // north-south streets and their half widths
export const ZS = { '-179.5': 13, '-116': 9, '-58': 9, 0: 9, 58: 9, 116: 9, 179.5: 13 };
const CYCLE = 36; // long enough to walk across the avenue
const TURN = 7; // corner radius
const TRACK = { x: -121, y: 8.98, end: 262, speed: 17 };

// who is on the road, over and over; the seventh and the seventeenth are buses
const FLEET = ['Cab', 'Sedan', 'Ev', 'Van', 'Cab', 'Hatch', 'Bus', 'Sedan', 'Cab', 'Robo', 'Hatch', 'Ev', 'Cab', 'Sedan', 'Van', 'Cab', 'Bus', 'Ev', 'Sedan', 'Cab', 'Hatch', 'Robo', 'Sedan', 'Van', 'Cab', 'Ev'];

// clockwise rounds drive on the inner lane, the others on the outer one
const ROUNDS = [
  [-59.5, -54.5, 59.5, 54.5, 1],
  [-66.5, -61.5, 66.5, 61.5, 0],
  [-117.5, -112.5, 117.5, 112.5, 1],
  [-124.5, -119.5, 124.5, 119.5, 0],
  [-178.5, -176, 178.5, 176, 1],
  [10.2, -176, 178.5, 176, 1],
  [-178.5, -176, -10.2, 176, 1],
  [3.4, -112.5, 59.5, 112.5, 1],
  [-59.5, -112.5, -3.4, 112.5, 1],
  [66.5, 3.5, 117.5, 54.5, 1],
  [-117.5, -54.5, -66.5, -3.5, 1],
];

const UP = new THREE.Vector3(0, 1, 0);
const v = new THREE.Vector3();
const q = new THREE.Quaternion();
const e = new THREE.Euler();
const m = new THREE.Matrix4();
const ONE = new THREE.Vector3(1, 1, 1);
const col = new THREE.Color();
const pool = new THREE.Vector3();

/** Light shown to traffic along an axis: g, a or r. */
export function signalAt(axis, time) {
  const t = (time + (axis === 'z' ? CYCLE / 2 : 0)) % CYCLE;
  return t < 15 ? 'g' : t < 17 ? 'a' : 'r';
}

/** Seconds until the cross street gets its green, if this axis has it now. */
export function leftOf(axis, time) {
  const t = (time + (axis === 'z' ? CYCLE / 2 : 0)) % CYCLE;
  return t < 15 ? CYCLE / 2 - t : 0;
}

/** A rounded rectangle as points with running length, plus its stop lines. */
function round([x0, z0, x1, z1, cw]) {
  const c = [[x0, z0], [x1, z0], [x1, z1], [x0, z1]];
  if (!cw) c.reverse();
  const pts = [];
  const legs = [];
  for (let i = 0; i < 4; i++) {
    const [ax, az] = c[(i + 3) % 4], [bx, bz] = c[i], [nx, nz] = c[(i + 1) % 4];
    const ix = Math.sign(bx - ax), iz = Math.sign(bz - az), ox = Math.sign(nx - bx), oz = Math.sign(nz - bz);
    // corner arc from the incoming to the outgoing leg
    const cx = bx - ix * TURN + ox * TURN, cz = bz - iz * TURN + oz * TURN;
    for (let k = 0; k <= 8; k++) {
      const a = (k / 8) * Math.PI * 0.5;
      pts.push([cx - ox * TURN * Math.cos(a) + ix * TURN * Math.sin(a), cz - oz * TURN * Math.cos(a) + iz * TURN * Math.sin(a), k > 0 && k < 8]);
    }
    legs.push([bx, bz, nx, nz, ox, oz]);
  }
  pts.push(pts[0]);
  const at = [0];
  for (let i = 1; i < pts.length; i++) at.push(at[i - 1] + Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]));
  const stops = [];
  legs.forEach(([bx, bz, nx, nz, ox, oz], i) => {
    const start = at[i * 9 + 8];
    const from = ox ? bx + ox * TURN : bz + oz * TURN;
    const len = at[i * 9 + 9] - start;
    const streets = ox ? XS : ZS;
    for (const k in streets) {
      const s = (Number(k) - from) * (ox || oz) - streets[k] - 3.4;
      if (s > 2 && s < len) stops.push({ s: start + s, axis: ox ? 'x' : 'z' });
    }
  });
  return { pts, at, len: at.at(-1), stops };
}

export class Traffic {
  constructor(world, batch, props, count, high) {
    this.world = world;
    this.batch = batch;
    this.props = props;
    this.rounds = ROUNDS.map(round);
    this.cars = Array.from({ length: count }, (_, i) => this.car(i));
    this.train = this.rail();
    this.drones = Array.from({ length: high ? 9 : 5 }, (_, i) => this.drone(i));
    this.check = 0;
    G.signal = (axis) => signalAt(axis, G.time);
  }

  car(i) {
    const r = this.rounds[i % this.rounds.length];
    const o = springs({ k: 'car', moving: true, i, r: 0, round: r, s: ((i * 0.618) % 1) * r.len, seg: 0, v: 8, max: 9 + ((i * 7) % 5), hx: 1, hz: 0, x: 0, y: 0.02, z: 0, stuck: 0, shock: 0, honk: 0, far: 0, size: 1.6 });
    vehicle(this.batch, o, FLEET[i % FLEET.length], i * 5, 1);
    o.beam = this.batch.spot('Beam');
    o.wheel = o.m === 'Bus' ? 0.46 : 0.35;
    o.turns = 0;
    if (o.m === 'Bus') o.max = 9;
    o.box = { kind: 'c', prop: o, x0: 0, y0: 0, z0: 0, x1: 0, y1: o.car.y[1], z1: 0, vx: 0, vz: 0, stamp: 0 };
    this.world.movers.push(o.box);
    this.locate(o);
    return o;
  }

  locate(o) {
    const { pts, at, len } = o.round;
    o.s = ((o.s % len) + len) % len;
    if (at[o.seg] > o.s) o.seg = 0;
    while (at[o.seg + 1] < o.s) o.seg++;
    const a = pts[o.seg], b = pts[o.seg + 1];
    const l = at[o.seg + 1] - at[o.seg] || 1;
    const k = (o.s - at[o.seg]) / l;
    o.x = a[0] + (b[0] - a[0]) * k;
    o.z = a[1] + (b[1] - a[1]) * k;
    o.hx = (b[0] - a[0]) / l;
    o.hz = (b[1] - a[1]) / l;
    o.bend = a[2] || b[2];
  }

  /** Where a car will be after another d metres. */
  point(o, d) {
    const { pts, at, len } = o.round;
    const s = (o.s + d + len) % len;
    let i = at[o.seg] > s ? 0 : o.seg;
    while (at[i + 1] < s) i++;
    const k = (s - at[i]) / (at[i + 1] - at[i] || 1);
    return [pts[i][0] + (pts[i + 1][0] - pts[i][0]) * k, pts[i][1] + (pts[i + 1][1] - pts[i][1]) * k];
  }

  drive(o, dt, player) {
    // distance that is free ahead
    let clear = 60;
    const { stops, len } = o.round;
    const nose = o.car.half[0];
    if (!(o.push > 0)) {
      for (const k of this.cars) {
        if (k === o) continue;
        const dx = k.x - o.x, dz = k.z - o.z;
        const f = dx * o.hx + dz * o.hz;
        if (f > 0 && f < 26 && Math.abs(dx * o.hz - dz * o.hx) < 2) clear = Math.min(clear, f - nose - k.car.half[0] - 0.9);
      }
    } else o.push -= dt;
    let red = false;
    for (const s of stops) {
      const d = ((s.s - o.s + len) % len) - nose + 2.27;
      if (d > 24 || d < 0) continue;
      const c = signalAt(s.axis, G.time);
      if (c === 'r' || (c === 'a' && d > 7)) {
        clear = Math.min(clear, d);
        red = true;
      }
    }
    const p = player.pos;
    const dx = p.x - o.x, dz = p.z - o.z;
    const f = dx * o.hx + dz * o.hz;
    let person = false;
    if (f > 1.5 && f < 15 + nose && p.y < 1.2 && Math.abs(dx * o.hz - dz * o.hx) < 1.5) {
      clear = Math.min(clear, f - nose - 2.1);
      person = true;
    }
    for (const w of G.people?.walkers ?? []) {
      if (w.state !== 'cross' || w.far > 170) continue;
      if (Math.abs(w.x - o.x) > 22 || Math.abs(w.z - o.z) > 22) continue;
      // where they are, and where they will be in a second and in two
      const sx = Math.sin(w.yaw) * Math.max(w.v, 0.8), sz = Math.cos(w.yaw) * Math.max(w.v, 0.8);
      // along the way the car will really take, round the corner too
      for (let d = nose + 0.2; d < nose + 15; d += 1.6) {
        const [x, z] = this.point(o, d);
        const ax = w.x - x, az = w.z - z;
        if (Math.min(Math.hypot(ax, az), Math.hypot(ax + sx, az + sz), d > nose + 4 ? Math.hypot(ax + sx * 2, az + sz * 2) : 9) > 1.9) continue;
        clear = Math.min(clear, d - nose - 2.1);
        red = true; // wait for them without sounding the horn
        break;
      }
    }
    o.shock -= dt;
    let want = o.max * clamp(clear / 9, 0, 1);
    if (o.bend) want = Math.min(want, 6);
    if (o.shock > 0) want = 0;
    const was = o.v;
    o.v += (want - o.v) * (1 - Math.exp(-(want < o.v ? 4.6 : 0.9) * dt));
    if (o.v < 0.15 && want < 0.2) o.v = 0;
    o.vt -= (o.v - was) * 0.018;
    o.stuck = o.v < 0.3 && !red && !person ? o.stuck + dt : 0;
    if (o.stuck > 6) {
      o.push = 2.5;
      o.stuck = 0;
    }
    if ((person || o.shock > 1) && o.v < 2.5 && (o.honk -= dt) < 0) {
      o.honk = 2.4;
      if (o.far < 45) G.audio?.play('horn', 1 - o.far / 60);
    }
    const x = o.x, z = o.z;
    o.s += o.v * dt;
    this.locate(o);
    // both axles follow the line, so a long vehicle swings through the corner
    const { half } = o.car;
    const [ax, az] = this.point(o, half[0] * 0.6), [bx, bz] = this.point(o, -half[0] * 0.6);
    const l = Math.hypot(ax - bx, az - bz) || 1, cx = (ax - bx) / l, cz = (az - bz) / l;
    o.x = (ax + bx) / 2;
    o.z = (az + bz) / 2;
    const ex = Math.abs(cx) * half[0] + Math.abs(cz) * half[2], ez = Math.abs(cz) * half[0] + Math.abs(cx) * half[2];
    const b = o.box;
    b.x0 = o.x - ex;
    b.x1 = o.x + ex;
    b.z0 = o.z - ez;
    b.z1 = o.z + ez;
    b.vx = dt > 0 ? (o.x - x) / dt : 0;
    b.vz = dt > 0 ? (o.z - z) / dt : 0;
    if (Math.hypot(b.vx, b.vz) > 25) b.vx = b.vz = 0; // it was moved, not driven
    o.r = Math.atan2(-cz, cx);
    spring(o, dt);
    this.props.car(o, v.set(o.x, o.y, o.z), q.setFromAxisAngle(UP, o.r));
    o.turns = (o.turns + (o.v * dt) / (6.2832 * o.wheel)) % 1;
    this.batch.drive(o.h, o.turns, o.m !== 'Robo', want < was - 0.4 || o.v < 0.3 ? 2.8 : 1);
    const d = half[0] + 4.1;
    this.batch.shade(o.beam, pool.x = o.x + cx * d, o.y, pool.z = o.z + cz * d, o.show === false ? 0 : 1, q, 2);
  }

  /** Keep the fleet around the player: distant cars rejoin just out of sight. */
  recycle(p) {
    const o = this.cars[this.check++ % this.cars.length];
    if (o.far < 150) return;
    for (let i = 0; i < 12; i++) {
      const r = this.rounds[Math.floor(Math.random() * this.rounds.length)];
      const k = Math.floor(Math.random() * (r.pts.length - 1));
      const u = Math.random();
      const x = r.pts[k][0] + (r.pts[k + 1][0] - r.pts[k][0]) * u, z = r.pts[k][1] + (r.pts[k + 1][1] - r.pts[k][1]) * u;
      const d = Math.hypot(x - p.x, z - p.z);
      if (d < 100 || d > 140 || this.cars.some((c) => c !== o && Math.hypot(c.x - x, c.z - z) < 14)) continue;
      Object.assign(o, { round: r, seg: k, s: r.at[k] + (r.at[k + 1] - r.at[k]) * u, v: 7 });
      this.locate(o);
      return;
    }
  }

  // ---- the elevated line
  rail() {
    const cars = [0, 1, 2].map((i) => {
      const o = { k: 'train', i, train: true, h: this.batch.add('SM_Train', col.set('#7e8796'), 1), box: null };
      o.box = { kind: 'c', prop: o, x0: TRACK.x - 1.5, x1: TRACK.x + 1.5, y0: TRACK.y + 0.1, y1: TRACK.y + 3.7, z0: 0, z1: 0, vx: 0, vz: 0, stamp: 0 };
      this.world.movers.push(o.box);
      return o;
    });
    return { cars, z: -TRACK.end, dir: 1, wait: 6, v: 0 };
  }

  roll(dt) {
    const t = this.train;
    if (t.wait > 0) {
      t.wait -= dt;
      t.v = 0;
    } else {
      t.v = TRACK.speed;
      t.z += t.dir * t.v * dt;
      if (t.z * t.dir > TRACK.end) {
        t.dir *= -1;
        t.wait = 11;
      }
    }
    q.setFromAxisAngle(UP, -Math.PI / 2);
    t.cars.forEach((o, i) => {
      const z = t.z + (i - 1) * 14;
      o.box.z0 = z - 6.9;
      o.box.z1 = z + 6.9;
      o.box.vz = t.dir * t.v;
      m.compose(v.set(TRACK.x, TRACK.y + Math.sin(t.z * 0.9 + i) * 0.012, z), q, ONE);
      this.batch.set(o.h, m);
    });
  }

  // ---- drones: the first three carry a parcel
  drone(i) {
    const spots = [[28, 38, 28, 17], [-92, 30, -30, 15], [92, 33, 88, 16], [0, 24, -90, 26], [60, 44, -60, 30], [-60, 40, 60, 28], [120, 26, 0, 22], [-20, 58, 0, 34], [0, 30, 150, 20]];
    const [x, y, z, r] = spots[i];
    const o = { k: 'drone', courier: i < 3 ? i : -1, home: [x, y, z], r, x, y, z, size: 1, phase: i * 1.7, fall: 0, vx: 0, vy: 0, vz: 0, far: 0 };
    o.h = this.batch.add('SM_Drone', col.set(i < 3 ? '#ffb454' : '#5b6474'), 1);
    if (i < 3) this.batch.light(o.h, col.setRGB(1, 0.62, 0.2), 1.8);
    return o;
  }

  fly(o, dt) {
    if (o.fall > 0) {
      o.fall -= dt;
      o.vy -= 14 * dt;
      o.x += o.vx * dt;
      o.y = Math.max(this.world.floor(o.x, o.y + 0.5, o.z) + 0.3, o.y + o.vy * dt);
      o.z += o.vz * dt;
      q.setFromEuler(e.set(o.fall * 9, o.fall * 13, 0));
      if (o.fall <= 0) G.burst?.('spark', o.x, o.y, o.z, 20);
    } else {
      const t = G.time * (3.4 / o.r) + o.phase;
      const k = 1 - Math.exp(-1.4 * dt);
      o.x += (o.home[0] + Math.cos(t) * o.r - o.x) * k;
      o.y += (o.home[1] + Math.sin(t * 2.3) * 1.6 - o.y) * k;
      o.z += (o.home[2] + Math.sin(t) * o.r - o.z) * k;
      q.setFromEuler(e.set(0.12, -t, 0.05 * Math.sin(G.time * 3 + o.phase)));
    }
    m.compose(v.set(o.x, o.y, o.z), q, ONE);
    this.batch.set(o.h, m);
  }

  /** A line caught a drone: it comes down, and a courier drops its parcel. */
  catch(o, player) {
    const dx = player.x - o.x, dy = player.y - o.y, dz = player.z - o.z, d = Math.hypot(dx, dy, dz) || 1;
    Object.assign(o, { fall: 1.6, vx: (dx / d) * 16, vy: (dy / d) * 10 + 5, vz: (dz / d) * 16 });
    G.burst?.('spark', o.x, o.y, o.z, 18);
    G.audio?.play('zap');
    if (o.courier >= 0) G.onDrone?.(o.courier);
  }

  update(dt, player) {
    for (const o of this.cars) {
      o.far = Math.hypot(o.x - player.pos.x, o.z - player.pos.z);
      this.drive(o, dt, player);
    }
    this.recycle(player.pos);
    this.roll(dt);
    for (const o of this.drones) this.fly(o, dt);
  }

  cull(cam, range) {
    for (const list of [this.cars, this.drones]) {
      for (const o of list) {
        const far = Math.hypot(o.x - cam.x, o.z - cam.z);
        const show = far < range * 1.9;
        if (show && o.car) detail(this.batch, o, Math.hypot(far, cam.y));
        if (show === o.show) continue;
        o.show = show;
        this.batch.show(o.h, show);
      }
    }
  }
}
