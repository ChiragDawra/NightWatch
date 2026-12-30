// Precomputes which city chunks can be seen from where, so the runtime can skip
// chunks hidden behind other buildings. Run after build_district.py:
//
//   npm run visibility
//
// The district is cut into 16 m cells at several heights. From points inside
// each cell, rays are cast at every chunk; one clear ray marks it visible. The
// result is one hex string per cell, bit = index in district.json `chunks`,
// four chunks to a digit, lowest bit first.
import fs from 'node:fs';
import { fileURLToPath } from 'node:url';
import { isMainThread, parentPort, Worker, workerData } from 'node:worker_threads';
import { World } from '../src/game/world.js';

const DATA = new URL('../public/data/', import.meta.url);
const CELL = 16;
const N = 28; // cells per side, 448 m
const HEIGHTS = [0, 8, 18, 30, 44, 60, 80, 104]; // floors of each layer
const TOP = 142; // above the deck of the clock tower
const VIEWS = 40; // camera points per cell
const RAYS = 150; // rays per camera point and chunk
const WORKERS = 4;

function seeded(a) {
  return () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function solve(first, step) {
  const data = JSON.parse(fs.readFileSync(new URL('district.json', DATA)));
  const world = new World(data);
  const all = data.chunks.length;
  const targets = data.chunks.map(() => []);
  const area = data.chunks.map((c) => c.box);
  for (const b of world.boxes) {
    if (b.kind !== 'b') continue;
    const x = (b.x0 + b.x1) / 2, z = (b.z0 + b.z1) / 2;
    area.forEach((a, k) => x > a[0] && x < a[2] && z > a[1] && z < a[3] && targets[k].push(b));
  }
  const occluders = world.buildings;
  // the glazed front of a lobby stops the player, not the eye
  for (const b of world.boxes) if (b.kind === 'b' && b.y1 < 9 && Math.min(b.x1 - b.x0, b.z1 - b.z0) < 0.5) b.kind = 'glass';
  const o = { x: 0, y: 0, z: 0 };
  const d = { x: 0, y: 0, z: 0 };
  const out = [];
  for (let id = first; id < N * N * HEIGHTS.length; id += step) {
    const rnd = seeded(id * 7919 + 1);
    const layer = Math.floor(id / (N * N));
    const cx = (id % N) * CELL - (N * CELL) / 2;
    const cz = (Math.floor(id / N) % N) * CELL - (N * CELL) / 2;
    const y0 = HEIGHTS[layer];
    const y1 = HEIGHTS[layer + 1] ?? TOP;
    const mask = new Uint8Array(all);
    let views = 0, hits = 0;
    for (let v = 0; v < VIEWS && hits < all; v++) {
      // two metres of overlap, so a mask still holds just past its own edge
      o.x = cx - 2 + rnd() * (CELL + 4);
      o.y = y0 + 0.3 + rnd() * (y1 - y0 + 1.5);
      o.z = cz - 2 + rnd() * (CELL + 4);
      if (occluders.some((b) => o.x > b.x0 && o.x < b.x1 && o.z > b.z0 && o.z < b.z1 && o.y > b.y0 && o.y < b.y1)) continue;
      views++;
      for (let k = 0; k < all; k++) {
        if (mask[k]) continue;
        const list = targets[k], a = area[k];
        if (o.x > a[0] && o.x < a[2] && o.z > a[1] && o.z < a[3]) {
          mask[k] = 1;
          hits++;
          continue;
        }
        for (let i = 0; i < RAYS; i++) {
          let x, y, z;
          if (i % 4 === 0 || !list.length) {
            // trees, signs and street furniture around the buildings
            x = a[0] + rnd() * (a[2] - a[0]);
            y = 0.5 + rnd() * rnd() * 14;
            z = a[1] + rnd() * (a[3] - a[1]);
          } else {
            const b = list[Math.floor(rnd() * list.length)];
            x = b.x0 + rnd() * (b.x1 - b.x0);
            y = b.y0 + rnd() * (b.y1 - b.y0);
            z = b.z0 + rnd() * (b.z1 - b.z0);
            const f = rnd();
            if (f < 0.4) y = b.y1 + 0.1;
            else if (f < 0.7) x = o.x < (b.x0 + b.x1) / 2 ? b.x0 - 0.05 : b.x1 + 0.05;
            else z = o.z < (b.z0 + b.z1) / 2 ? b.z0 - 0.05 : b.z1 + 0.05;
          }
          const l = Math.hypot(x - o.x, y - o.y, z - o.z) || 1;
          d.x = (x - o.x) / l;
          d.y = (y - o.y) / l;
          d.z = (z - o.z) / l;
          if (!world.ray(o, d, l - 0.2, 'b')) {
            mask[k] = 1;
            hits++;
            break;
          }
        }
      }
    }
    // a cell with no view point draws everything
    let text = '';
    for (let k = 0; k < all; k += 4) text += (views ? mask[k] | (mask[k + 1] << 1) | (mask[k + 2] << 2) | (mask[k + 3] << 3) : 15).toString(16);
    out.push([id, text]);
  }
  return out;
}

if (isMainThread) {
  const t = performance.now();
  const parts = await Promise.all(
    Array.from({ length: WORKERS }, (_, i) => new Promise((ok, fail) => {
      new Worker(fileURLToPath(import.meta.url), { workerData: { first: i } }).on('message', ok).on('error', fail);
    })),
  );
  const masks = new Array(N * N * HEIGHTS.length);
  for (const [id, m] of parts.flat()) masks[id] = m;
  const text = JSON.stringify({ cell: CELL, n: N, heights: HEIGHTS, digits: masks[0].length, top: TOP, masks: masks.join('') });
  fs.writeFileSync(new URL('visibility.json', DATA), text);
  const bits = masks.map((m) => [...m].reduce((a, c) => a + parseInt(c, 16).toString(2).replaceAll('0', '').length, 0));
  const mean = (l) => (bits.slice(l * N * N, (l + 1) * N * N).reduce((a, b) => a + b, 0) / (N * N)).toFixed(1);
  console.log(`visibility.json ${(text.length / 1024).toFixed(1)} KB in ${((performance.now() - t) / 1000).toFixed(1)} s`);
  console.log(`chunks visible per layer, of 48: ${HEIGHTS.map((h, l) => `${h} m ${mean(l)}`).join(', ')}`);
} else {
  parentPort.postMessage(solve(workerData.first, WORKERS));
}
