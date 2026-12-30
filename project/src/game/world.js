// Collision world: axis-aligned boxes exported from Blender (district.json),
// plus the solid street objects and everything that drives. The city is
// axis-aligned throughout, so a uniform grid and slab tests replace a physics
// engine (ADR-004).
//
// Box kinds: b building (the line attaches to it), p solid object, g ground,
// c vehicle. A box may carry `prop`, the street object it stands for.

const CELL = 16;
const N = 30; // 480 m across
const OFF = (CELL * N) / 2;

const MOVER_REACH = 12;

export class World {
  constructor(data) {
    this.boxes = [];
    this.grid = Array.from({ length: N * N }, () => []);
    this.movers = []; // vehicles and the train, moved by their owners
    this.stamp = 0;
    this.found = [];
    this.pits = data.pits || []; // [x0, z0, x1, z1, y]: ground below street level
    this.rooms = Object.entries(data.inside || {}).map(([key, r]) => ({ key, ...r }));
    for (const c of data.colliders) this.add({ x0: c[0], y0: c[1], z0: c[2], x1: c[3], y1: c[4], z1: c[5], kind: c[6] });
    this.buildings = this.boxes.filter((b) => b.kind === 'b' && b.y1 - b.y0 > 4);
  }

  add(b) {
    b.stamp = 0;
    b.id = this.boxes.length;
    this.boxes.push(b);
    this.cells(b, (list) => list.push(b));
    return b;
  }

  /** Take a box out of play, e.g. a hydrant that has been knocked off. */
  drop(b) {
    this.cells(b, (list) => {
      const i = list.indexOf(b);
      if (i >= 0) list.splice(i, 1);
    });
  }

  /** Remove every street object and vehicle, keeping the city itself. */
  strip() {
    this.boxes = this.boxes.filter((b) => !b.prop);
    this.grid.forEach((list) => (list.length = 0));
    for (const b of this.boxes) this.cells(b, (list) => list.push(b));
    this.movers.length = 0;
  }

  cells(b, f) {
    const [i0, i1] = [this.cell(b.x0 - 1), this.cell(b.x1 + 1)];
    const [j0, j1] = [this.cell(b.z0 - 1), this.cell(b.z1 + 1)];
    for (let i = i0; i <= i1; i++) for (let j = j0; j <= j1; j++) f(this.grid[i * N + j]);
  }

  cell(v) {
    return Math.min(N - 1, Math.max(0, Math.floor((v + OFF) / CELL)));
  }

  near(x, z) {
    return this.grid[this.cell(x) * N + this.cell(z)];
  }

  /** Static boxes near a point followed by the vehicles near it. */
  around(x, z) {
    const out = this.found;
    out.length = 0;
    for (const b of this.near(x, z)) out.push(b);
    for (const b of this.movers) {
      if (x > b.x0 - MOVER_REACH && x < b.x1 + MOVER_REACH && z > b.z0 - MOVER_REACH && z < b.z1 + MOVER_REACH) out.push(b);
    }
    return out;
  }

  /** Height of the bare ground: the street, or the bottom of a pit. */
  ground(x, z) {
    for (const p of this.pits) if (x > p[0] && x < p[2] && z > p[1] && z < p[3]) return p[4];
    return 0;
  }

  /** The room that holds a point, or null. */
  room(x, y, z, m = 0) {
    for (const r of this.rooms) {
      const b = r.room;
      if (x > b[0] - m && x < b[3] + m && z > b[2] - m && z < b[5] + m && y > b[1] - 0.6 && y < b[4]) return r;
    }
    return null;
  }

  /** Below the street there is nowhere to be but in a pit. */
  hold(p, r) {
    if (p.y > -0.3 || !this.pits.length) return;
    let best = null, d = Infinity;
    for (const b of this.pits) {
      const e = Math.hypot(Math.max(b[0] - p.x, 0, p.x - b[2]), Math.max(b[1] - p.z, 0, p.z - b[3]));
      if (e < d) {
        d = e;
        best = b;
      }
    }
    p.x = Math.min(best[2] - r, Math.max(best[0] + r, p.x));
    p.z = Math.min(best[3] - r, Math.max(best[1] + r, p.z));
  }

  /** Highest surface under a point, at or below `y`. */
  floor(x, y, z, r = 0.25) {
    let top = this.ground(x, z);
    for (const b of this.near(x, z)) {
      if (b.y1 <= y && b.y1 > top && x > b.x0 - r && x < b.x1 + r && z > b.z0 - r && z < b.z1 + r) top = b.y1;
    }
    for (const b of this.movers) {
      if (b.y1 <= y && b.y1 > top && x > b.x0 - r && x < b.x1 + r && z > b.z0 - r && z < b.z1 + r) top = b.y1;
    }
    return top;
  }

  /**
   * Nearest hit along a ray, as { t, box, nx, ny, nz } or null. Walks the grid
   * cell by cell and stops at the first cell that holds a hit. `only` limits
   * it to one kind of box; 'still' leaves out traffic.
   */
  ray(o, d, max, only = null) {
    const stamp = ++this.stamp;
    const ix = 1 / (d.x || 1e-9);
    const iy = 1 / (d.y || 1e-9);
    const iz = 1 / (d.z || 1e-9);
    let t = max;
    let hit = null;
    let face = 0;
    const test = (b) => {
      if (b.stamp === stamp) return;
      b.stamp = stamp;
      // from below, the street is a ceiling
      const slab = b.kind === 'g';
      if ((slab && (o.y > 0 || d.y <= 0)) || b.thin || (only && (only === 'still' ? b.kind === 'c' && (b.prop?.moving || b.prop?.train) : b.kind !== only))) return;
      const ax = (b.x0 - o.x) * ix, bx = (b.x1 - o.x) * ix;
      const ay = (b.y0 - o.y) * iy, by = (b.y1 - o.y) * iy;
      const az = (b.z0 - o.z) * iz, bz = (b.z1 - o.z) * iz;
      const tx = Math.min(ax, bx), ty = Math.min(ay, by), tz = Math.min(az, bz);
      const near = Math.max(tx, ty, tz);
      const far = Math.min(Math.max(ax, bx), Math.max(ay, by), Math.max(az, bz));
      if (near > far || near < 0 || near >= t || (slab && near !== ty)) return;
      t = near;
      hit = b;
      face = near === tx ? 0 : near === ty ? 1 : 2;
    };
    let i = this.cell(o.x), j = this.cell(o.z);
    const si = d.x >= 0 ? 1 : -1, sj = d.z >= 0 ? 1 : -1;
    const edge = (k, s) => (k + (s > 0 ? 1 : 0)) * CELL - OFF;
    for (let n = 0; n < N * 2; n++) {
      const list = this.grid[i * N + j];
      for (let k = 0; k < list.length; k++) test(list[k]);
      const tx = (edge(i, si) - o.x) * ix, tz = (edge(j, sj) - o.z) * iz;
      const next = Math.min(tx, tz);
      if (next >= t) break;
      if (tx < tz) i += si;
      else j += sj;
      if (i < 0 || j < 0 || i >= N || j >= N) break;
    }
    if (!only || only === 'c') for (const b of this.movers) test(b);
    if (!hit) return null;
    return { t, box: hit, nx: face === 0 ? -Math.sign(d.x) : 0, ny: face === 1 ? -Math.sign(d.y) : 0, nz: face === 2 ? -Math.sign(d.z) : 0 };
  }

  /**
   * Best point to swing from. The tether always attaches to real geometry:
   * the spot on a nearby facade closest to an ideal point ahead and above.
   */
  anchor(pos, dir, speed, lastSide) {
    const reach = 13 + speed * 0.34;
    const ix = pos.x + dir.x * reach;
    const iy = pos.y + 25;
    const iz = pos.z + dir.z * reach;
    let best = null;
    let score = Infinity;
    for (const b of this.buildings) {
      if (b.y1 < pos.y + 7 || b.x0 > ix + 56 || b.x1 < ix - 56 || b.z0 > iz + 56 || b.z1 < iz - 56) continue;
      let x = Math.min(b.x1, Math.max(b.x0, ix));
      let z = Math.min(b.z1, Math.max(b.z0, iz));
      const y = Math.min(b.y1 - 0.4, iy);
      if (y < b.y0) continue;
      if (x === ix && z === iz) {
        // ideal point is inside the tower: use its nearest wall
        const e = [ix - b.x0, b.x1 - ix, iz - b.z0, b.z1 - iz];
        const m = Math.min(...e);
        if (m === e[0]) x = b.x0;
        else if (m === e[1]) x = b.x1;
        else if (m === e[2]) z = b.z0;
        else z = b.z1;
      }
      const dx = x - pos.x, dy = y - pos.y, dz = z - pos.z;
      const h = Math.hypot(dx, dz);
      const len = Math.hypot(h, dy);
      if (len < 9 || len > 54 || dy < 6.5) continue;
      const ahead = (dx * dir.x + dz * dir.z) / (h || 1);
      if (ahead < -0.1) continue;
      const side = Math.sign(dx * -dir.z + dz * dir.x) || 1; // + is to the right
      const s = Math.hypot(x - ix, (y - iy) * 0.7, z - iz) - ahead * 7 + (side === lastSide ? 11 : 0);
      if (s < score) {
        score = s;
        best = { x, y, z, len, side };
      }
    }
    return best;
  }
}
