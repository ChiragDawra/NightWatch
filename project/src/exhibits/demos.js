// Demonstrations that really compute something. The data is made up and the
// captions in content.js (EXHIBITS) say so; the arithmetic is not.

import { C, W, box, canvas, clamp, dot, line, mix, page, pick, seeded, text } from './kit.js';

// ---- Sentinel Tower: find what moves in a camera feed, follow it, name it
const FW = 192, FH = 100;

const vision = {
  fps: 12,
  make() {
    const rnd = seeded(7);
    const sky = new Float32Array(FW * FH);
    // roof line along the bottom, haze above it
    let roof = 74, left = 0;
    for (let x = 0; x < FW; x++) {
      if (left-- <= 0) {
        roof = 66 + rnd() * 22;
        left = 8 + rnd() * 20;
      }
      for (let y = 0; y < FH; y++) {
        const lit = y > roof && x % 5 === 2 && y % 6 === 3 && rnd() > 0.5;
        sky[y * FW + x] = y > roof ? (lit ? 150 : 26) : 58 + 46 * (y / roof);
      }
    }
    const [el, g] = canvas(FW, FH);
    const things = Array.from({ length: 5 }, (_, i) => ({ bird: i > 2, x: rnd() * FW, y: 12 + rnd() * 46, vx: (rnd() > 0.5 ? 1 : -1) * (i > 2 ? 26 : 13 + rnd() * 9), p: rnd() * 9 }));
    return { sky, el, g, img: g.createImageData(FW, FH), base: Float32Array.from(sky), now: new Float32Array(FW * FH), mark: new Uint8Array(FW * FH), things, tracks: [], id: 1, t: 0 };
  },
  draw(g, H, t, s) {
    const dt = clamp(t - s.t, 0.02, 0.12);
    s.t = t;
    const { now, sky, base, mark } = s;
    for (let i = 0; i < now.length; i++) now[i] = sky[i] + (Math.random() - 0.5) * 9;
    const put = (x, y, v) => {
      x |= 0;
      y |= 0;
      if (x >= 0 && y >= 0 && x < FW && y < FH) now[y * FW + x] = v;
    };
    for (const o of s.things) {
      o.x += o.vx * dt;
      if (o.x < -8) o.x = FW + 7;
      if (o.x > FW + 8) o.x = -7;
      const y = o.y + Math.sin(t * (o.bird ? 2.3 : 0.7) + o.p) * (o.bird ? 6 : 3);
      if (o.bird) {
        const f = Math.sin(t * 17 + o.p) * 2.2;
        for (let k = -3; k <= 3; k++) put(o.x + k, y - Math.abs(k) * f * 0.4, 12);
      } else {
        for (let k = -5; k <= 5; k++) put(o.x + k, y, 14);
        for (let k = -2; k <= 2; k++) for (let j = 1; j < 3; j++) put(o.x + k, y + j, 20);
        for (const k of [-5, -4, 4, 5]) put(o.x + k, y - 1, 200);
      }
    }
    // background model: a slow average; what differs from it moves
    for (let i = 0; i < now.length; i++) {
      mark[i] = Math.abs(now[i] - base[i]) > 22 ? 1 : 0;
      base[i] += (now[i] - base[i]) * (mark[i] ? 0.004 : 0.05);
    }
    // connected regions, bridging gaps of two pixels
    const found = [];
    const stack = [];
    for (let i = 0; i < mark.length; i++) {
      if (mark[i] !== 1) continue;
      let n = 0, x0 = FW, x1 = 0, y0 = FH, y1 = 0;
      stack.push(i);
      mark[i] = 2;
      while (stack.length) {
        const k = stack.pop(), x = k % FW, y = (k / FW) | 0;
        n++;
        x0 = Math.min(x0, x);
        x1 = Math.max(x1, x);
        y0 = Math.min(y0, y);
        y1 = Math.max(y1, y);
        for (let b = -2; b <= 2; b++) {
          for (let a = -2; a <= 2; a++) {
            const X = x + a, Y = y + b, q = Y * FW + X;
            if (X < 0 || Y < 0 || X >= FW || Y >= FH || mark[q] !== 1) continue;
            mark[q] = 2;
            stack.push(q);
          }
        }
      }
      if (n > 4) found.push({ x: (x0 + x1) / 2, y: (y0 + y1) / 2, w: x1 - x0 + 1, h: y1 - y0 + 1 });
    }
    // tracks: the nearest region to where each one should be by now
    for (const k of s.tracks) {
      k.x += k.vx * dt;
      k.y += k.vy * dt;
      let best = null, d = 11;
      for (const f of found) {
        const e = Math.hypot(f.x - k.x, f.y - k.y);
        if (!f.taken && e < d) {
          d = e;
          best = f;
        }
      }
      k.lost = best ? 0 : k.lost + dt;
      if (!best) continue;
      best.taken = true;
      const a = (1 - Math.exp(-dt * 7)) * 0.35;
      k.vx += ((best.x - k.x) / dt) * a;
      k.vy += ((best.y - k.y) / dt) * a;
      k.x = best.x;
      k.y = best.y;
      k.w = mix(k.w, best.w, 0.3);
      k.h = mix(k.h, best.h, 0.3);
      k.age += dt;
      // wings change the outline from frame to frame; rotors do not
      k.beat = mix(k.beat, Math.abs(best.h - k.last), 0.09);
      k.last = best.h;
      if (k.age > 0.7) k.name = k.beat > 0.55 ? 'Bird' : 'Drone';
    }
    s.tracks = s.tracks.filter((k) => k.lost < 0.7);
    for (const f of found) if (!f.taken && s.tracks.length < 9) s.tracks.push({ id: s.id++, x: f.x, y: f.y, w: f.w, h: f.h, vx: 0, vy: 0, age: 0, lost: 0, beat: 0.3, last: f.h, name: '' });

    const { data } = s.img;
    for (let i = 0; i < now.length; i++) {
      data[i * 4] = now[i] * 0.62;
      data[i * 4 + 1] = now[i] * 0.86;
      data[i * 4 + 2] = now[i] * 1.08;
      data[i * 4 + 3] = 255;
    }
    s.g.putImageData(s.img, 0, 0);
    page(g, H, 'Detection wall', true, t);
    const top = 122, w = 900, h = Math.min(H - top - 40, 525), kx = w / FW, ky = h / FH;
    g.imageSmoothingEnabled = false;
    g.drawImage(s.el, 48, top, w, h);
    g.imageSmoothingEnabled = true;
    box(g, 48, top, w, h, null, C.line);
    const list = s.tracks.filter((k) => k.age > 0.35);
    for (const k of list) {
      const c = k.name === 'Drone' ? C.amber : C.soft;
      const x = 48 + (k.x - k.w / 2 - 2) * kx, y = top + (k.y - k.h / 2 - 2) * ky;
      box(g, x, y, (k.w + 4) * kx, (k.h + 4) * ky, null, c, 4);
      text(g, k.name || '…', x, y - 9, 25, c, 750);
    }
    text(g, `${list.filter((k) => k.name === 'Drone').length}`, 984, top + 92, 120, C.amber, 900);
    text(g, 'drones in view', 988, top + 128, 27, C.soft);
    let y = top + 188;
    for (const k of list) {
      if (y > top + h - 6) break;
      text(g, `${k.name || 'Checking'} ${k.id}`, 988, y, 27, k.name === 'Drone' ? C.amber : C.soft, 700);
      text(g, `${Math.round(Math.abs(k.vx))} px/s`, W - 48, y, 27, C.dim, 600, 'right');
      y += 42;
    }
  },
};

// ---- Innovation Exchange: are these two records the same business?
const NAMES = [
  ['Shree Balaji Traders Pvt. Ltd.', ['SRI BALAJI TRADERS PRIVATE LIMITED', 'Balaji Trading Company', 'Shree Balaji Sweets', 'Shree Ganesh Traders', 'Baljit Tractors']],
  ['Northwind Coffee Roasters LLC', ['North Wind Coffee Roasters', 'Northwind Coffee & Tea', 'Northend Coffee House', 'Windward Roasters Inc', 'Northwind Realty LLC']],
  ['Kapoor & Sons Hardware', ['Kapoor and Sons Hardware Store', 'KAPOOR SONS HARDWARE', 'Kapur Hardware Mart', 'Kapoor & Sons Jewellers', 'Sonu Hardware']],
  ['Blue Lantern Books, Inc.', ['Blue Lantern Bookshop', 'BLUE LANTERN BOOKS', 'Blue Lagoon Books', 'Red Lantern Books Inc', 'Lantern Press']],
];
const LEGAL = /\b(pvt|private|ltd|limited|llc|inc|company|co)\b/g;
const plain = (s) => s.toLowerCase().replace(/&/g, ' and ').replace(/[^a-z0-9 ]/g, ' ').replace(LEGAL, ' ').replace(/\s+/g, ' ').trim();
function pieces(s) {
  const p = `  ${plain(s)} `;
  const out = new Set();
  for (let i = 0; i + 3 <= p.length; i++) out.add(p.slice(i, i + 3));
  return out;
}
/** Share of three-letter pieces two names have in common, 0 to 1. */
export function likeness(a, b) {
  const A = pieces(a), B = pieces(b);
  let n = 0;
  for (const k of A) if (B.has(k)) n++;
  return (2 * n) / (A.size + B.size);
}

const match = {
  fps: 15,
  make: () => ({}),
  draw(g, H, t) {
    page(g, H, 'Same business, or not?', true, t);
    const u = t % 9;
    const [name, others] = NAMES[Math.floor(t / 9) % NAMES.length];
    text(g, name, 48, 172, 50, C.amber, 800, 'left', 1180);
    text(g, `Read as “${plain(name)}”`, 48, 216, 28, C.soft, 500, 'left', 1180);
    const step = Math.min(92, (H - 262) / 5);
    others.forEach((o, i) => {
      const y = 252 + i * step, e = clamp((u - 0.5 - i * 0.55) / 0.7), v = likeness(name, o);
      if (e <= 0) return;
      const same = v >= 0.72;
      const c = same ? C.green : C.dim;
      text(g, o, 48, y + 42, 34, same ? C.ink : C.soft, 650, 'left', 610);
      box(g, 690, y + 18, 330, 26, C.wash);
      box(g, 690, y + 18, 330 * v * e, 26, c);
      text(g, (v * e).toFixed(2), 1040, y + 43, 34, C.ink, 800);
      if (e >= 1) text(g, same ? 'Match' : 'No', W - 48, y + 43, 32, c, 750, 'right');
    });
  },
};

// ---- Innovation Exchange: one bit per pair of neighbouring pixels
const TONES = [['#24346e', '#e08a4c'], ['#0e3b46', '#b9d8b0'], ['#40205c', '#ef9ab0']];
/** A drawn skyline, a different one for each kind. */
function scene(g, w, h, kind, light = 0) {
  const f = g.createLinearGradient(0, 0, 0, h);
  f.addColorStop(0, TONES[kind][0]);
  f.addColorStop(1, TONES[kind][1]);
  g.fillStyle = f;
  g.fillRect(0, 0, w, h);
  const r = seeded(kind * 31 + 5);
  dot(g, w * (0.2 + 0.55 * r()), h * (0.22 + 0.14 * r()), h * 0.11, 'rgba(255,240,205,.95)');
  let x = -4;
  while (x < w) {
    const b = w * (0.07 + 0.12 * r()), t = h * (0.22 + 0.5 * r());
    g.fillStyle = `rgb(${14 + 26 * r()},${16 + 20 * r()},${30 + 30 * r()})`;
    g.fillRect(x, h - t, b, t);
    x += b + 1;
  }
  if (light) {
    g.globalCompositeOperation = 'lighter';
    g.fillStyle = `rgba(255,220,180,${light})`;
    g.fillRect(0, 0, w, h);
    g.globalCompositeOperation = 'source-over';
  }
}

/** Difference hash: 64 bits, each telling whether a pixel outshines the next. */
function bits(s, src) {
  s.gs.drawImage(src, 0, 0, 9, 8);
  const d = s.gs.getImageData(0, 0, 9, 8).data;
  const v = (x, y) => d[(y * 9 + x) * 4] * 0.3 + d[(y * 9 + x) * 4 + 1] * 0.59 + d[(y * 9 + x) * 4 + 2] * 0.11;
  const out = [];
  for (let y = 0; y < 8; y++) for (let x = 0; x < 8; x++) out.push(v(x, y) > v(x + 1, y) ? 1 : 0);
  return out;
}

const hash = {
  fps: 8,
  make() {
    const [a, ga] = canvas(320, 200), [b, gb] = canvas(320, 200), [, gs] = canvas(9, 8);
    gs.imageSmoothingQuality = 'high';
    return { a, ga, b, gb, gs, turn: -1 };
  },
  draw(g, H, t, s) {
    const turn = Math.floor(t / 7), way = turn % 3;
    if (turn !== s.turn) {
      s.turn = turn;
      scene(s.ga, 320, 200, way);
      s.how = ['Brighter copy', 'Different picture', 'Shrunk and enlarged copy'][way];
      if (way < 2) scene(s.gb, 320, 200, way ? 2 : 0, way ? 0 : 0.22);
      else {
        const [c, gc] = canvas(60, 38);
        gc.drawImage(s.a, 0, 0, 60, 38);
        s.gb.drawImage(c, 0, 0, 320, 200);
      }
      s.A = bits(s, s.a);
      s.B = bits(s, s.b);
      s.d = s.A.reduce((n, v, i) => n + (v !== s.B[i]), 0);
    }
    page(g, H, 'Have we seen this picture before?', true, t);
    const u = t % 7, w = 372, h = 232, y = 126;
    g.drawImage(s.a, 48, y, w, h);
    g.drawImage(s.b, W - 48 - w, y, w, h);
    text(g, 'Checked last week', 48, y + h + 38, 28, C.soft);
    text(g, s.how, W - 48, y + h + 38, 28, C.soft, 600, 'right');
    // the two fingerprints; on the right, the bits that differ stand out
    const oy = y + h + 62, q = Math.min(26, (H - oy - 28) / 8);
    const grid = (b, x, other) => b.forEach((v, i) => {
      if (i > (u - 0.6) * 40) return;
      box(g, x + (i % 8) * q, oy + Math.floor(i / 8) * q, q - 3, q - 3, other && v !== other[i] ? C.red : v ? C.cyan : 'rgba(95,230,255,.14)');
    });
    grid(s.A, 48);
    grid(s.B, W - 48 - q * 8, s.A);
    if (u > 2.4) {
      const same = s.d <= 10, c = same ? C.green : C.amber;
      text(g, String(s.d), W / 2, y + 170, 170, c, 900, 'center');
      text(g, 'of 64 bits differ', W / 2, y + 216, 30, C.soft, 600, 'center');
      text(g, same ? 'Seen before' : 'New picture', W / 2, oy + 54, 46, c, 800, 'center');
      text(g, same ? 'Answer from the cache' : 'Run the full check', W / 2, oy + 96, 29, C.soft, 600, 'center');
    }
  },
};

// ---- Second Act Tower: evidence, score, tests
const RESUME = [
  'Five years as a call centre team lead at a telecom firm.',
  'Built weekly reports in Excel and wrote SQL queries',
  'to find why customers called twice.',
  'Trained 14 new agents and rewrote the handbook.',
  'Comfortable with ticketing tools and phone support.',
];
const CLAIMS = [['SQL', 'wrote SQL queries'], ['Reporting', 'weekly reports in Excel'], ['Training others', 'Trained 14 new agents'], ['Python', 'Python scripts'], ['Customer support', 'phone support']];

const evidence = {
  fps: 15,
  make: () => ({}),
  draw(g, H, t) {
    page(g, H, 'Show me where it says that', true, t);
    const u = t % 14, at = Math.min(CLAIMS.length - 1, Math.floor(u / 2.4));
    const said = (q) => RESUME.find((row) => row.includes(q));
    box(g, 48, 124, 640, H - 164, '#e9e4d8');
    const quote = CLAIMS[at][1];
    RESUME.forEach((row, i) => {
      const y = 184 + i * 58;
      text(g, row, 78, y, 23, '#1b1814', 500);
      if (row === said(quote)) {
        const x = 78 + g.measureText(row.slice(0, row.indexOf(quote))).width;
        box(g, x - 4, y - 26, g.measureText(quote).width * clamp((u - at * 2.4) / 0.7) + 8, 35, '#ffd257');
        text(g, row, 78, y, 23, '#1b1814', 500);
      }
    });
    const step = Math.min(104, (H - 190) / 5);
    CLAIMS.slice(0, at + 1).forEach(([skill, q], i) => {
      const y = 160 + i * step, ok = said(q), done = i < at || u - at * 2.4 > 1;
      text(g, skill, 736, y, 36, C.ink, 750);
      text(g, done ? (ok ? 'Supported' : 'Missing') : 'Looking…', W - 48, y, 30, done ? (ok ? C.green : C.red) : C.dim, 750, 'right');
      text(g, done && !ok ? 'No such words in the resume' : `“${q}”`, 736, y + 36, 25, C.soft, 500, 'left', 490);
    });
  },
};

const ROLE = [['SQL', 3, 3], ['Reporting', 3, 2], ['Customer support', 2, 3], ['Python', 2, 2], ['Training others', 1, 2]]; // skill, weight, level needed
/** Fit from proven levels alone. Nothing else about a person counts. */
export function fitScore(levels) {
  let have = 0, all = 0;
  for (const [skill, weight, need] of ROLE) {
    have += weight * Math.min(1, (levels[skill] ?? 0) / need);
    all += weight;
  }
  return Math.round((have / all) * 1000) / 10;
}
const PEOPLE = [['A. Sharma', 'State college, “she”'], ['J. Miller', 'Private university, “he”'], ['K. Osei', 'No degree, “they”'], ['M. Rossi', 'Polytechnic, “she”'], ['L. Chen', 'Night school, “he”']];
const PROVEN = { SQL: 2, Reporting: 2, 'Customer support': 3, 'Training others': 2 };

const score = {
  fps: 15,
  make: () => ({}),
  draw(g, H, t) {
    page(g, H, 'Change the person, not the score', true, t);
    const levels = t % 24 > 18 ? { ...PROVEN, Python: 2 } : PROVEN;
    const [name, about] = PEOPLE[Math.floor(t / 3) % PEOPLE.length];
    g.globalAlpha = clamp((t % 3) / 0.35);
    text(g, name, 48, 178, 54, C.amber, 850);
    text(g, about, 48, 220, 30, C.soft);
    g.globalAlpha = 1;
    text(g, fitScore(levels).toFixed(1), W - 48, 226, 142, C.ink, 900, 'right');
    const step = Math.min(82, (H - 330) / 5);
    ROLE.forEach(([skill, , need], i) => {
      const y = 268 + i * step, have = levels[skill] ?? 0;
      const [word, c] = have >= need ? ['Proven', C.green] : have ? ['Partly proven', C.amber] : ['Missing', C.red];
      text(g, skill, 48, y + 36, 32, have ? C.ink : C.dim, 650);
      for (let k = 0; k < 4; k++) box(g, 400 + k * 92, y + 12, 82, 28, k < have ? c : C.wash, k < need ? C.line : null);
      text(g, word, 800, y + 37, 29, c, 650);
    });
    text(g, levels.Python ? 'New evidence: Python, level 2. Now the score moves.' : 'New name, new school, same evidence. Same score.', 48, H - 34, 29, C.cyan, 650);
  },
};

const CHECKS = [
  ['Same evidence, new name', (r) => fitScore(r.a) === fitScore({ ...r.a, name: r.n })],
  ['Order of skills does not matter', (r) => fitScore(r.a) === fitScore(Object.fromEntries(Object.entries(r.a).reverse()))],
  ['More evidence never lowers it', (r) => fitScore({ ...r.a, [r.k]: 4 }) >= fitScore(r.a)],
  ['Stays between 0 and 100', (r) => fitScore(r.a) >= 0 && fitScore(r.a) <= 100],
  ['Unknown skills earn nothing', (r) => fitScore({ ...r.a, Juggling: 4 }) === fitScore(r.a)],
];

const tests = {
  fps: 12,
  make: () => ({ run: 0, bad: 0, cells: new Float32Array(190) }),
  draw(g, H, t, s) {
    for (let i = 0; i < 6; i++) {
      const r = { a: Object.fromEntries(ROLE.map(([k]) => [k, Math.floor(Math.random() * 5)])), n: pick(PEOPLE)[0], k: pick(ROLE)[0] };
      const ok = CHECKS[s.run % CHECKS.length][1](r);
      s.cells[s.run++ % 190] = ok ? t : -t;
      if (!ok) s.bad++;
    }
    page(g, H, 'Test board', true, t);
    s.cells.forEach((v, i) => {
      const age = t - Math.abs(v);
      box(g, 48 + (i % 19) * 32, 128 + Math.floor(i / 19) * 32, 26, 26, v === 0 ? C.wash : v < 0 ? C.red : `rgba(121,242,176,${clamp(1 - age * 0.5, 0.36, 1)})`);
    });
    text(g, s.run.toLocaleString('en'), 700, 208, 100, C.ink, 900, 'left', 530);
    text(g, `checks run here, ${s.bad} failed`, 704, 252, 32, s.bad ? C.red : C.green, 700);
    CHECKS.forEach(([name], i) => text(g, name, 704, 316 + i * 46, 28, C.soft, 550, 'left', 530));
    text(g, '190+ automated tests in the real project', 48, Math.min(H - 34, 540), 29, C.amber, 700);
  },
};

// ---- Research Institute: a network that learns while you watch
const HID = 14;
/** Two inputs, two hidden layers of HID, one output, trained with Adam. */
class Net {
  constructor(seed) {
    const r = seeded(seed);
    this.w = [HID * 2, HID, HID * HID, HID, HID, 1].map((n) => Float64Array.from({ length: n }, () => (r() - 0.5) * 1.6));
    [this.m, this.v, this.g] = [0, 1, 2].map(() => this.w.map((x) => new Float64Array(x.length)));
    this.a = new Float64Array(HID);
    this.b = new Float64Array(HID);
    this.n = 0;
  }

  out(x, y) {
    const [w1, b1, w2, b2, w3, b3] = this.w;
    for (let i = 0; i < HID; i++) this.a[i] = Math.tanh(w1[i * 2] * x + w1[i * 2 + 1] * y + b1[i]);
    let z = b3[0];
    for (let i = 0; i < HID; i++) {
      let s = b2[i];
      for (let j = 0; j < HID; j++) s += w2[i * HID + j] * this.a[j];
      this.b[i] = Math.tanh(s);
      z += w3[i] * this.b[i];
    }
    return 1 / (1 + Math.exp(-z));
  }

  /** One step on a batch of [x, y, class]; returns the mean loss. */
  train(batch) {
    const w2 = this.w[2], w3 = this.w[4];
    const [g1, h1, g2, h2, g3, h3] = this.g;
    for (const x of this.g) x.fill(0);
    let loss = 0;
    for (const [x, y, c] of batch) {
      const p = this.out(x, y), e = p - c;
      loss -= Math.log(Math.max(1e-6, c ? p : 1 - p));
      h3[0] += e;
      const back = new Float64Array(HID);
      for (let i = 0; i < HID; i++) {
        g3[i] += e * this.b[i];
        const d = e * w3[i] * (1 - this.b[i] ** 2);
        h2[i] += d;
        for (let j = 0; j < HID; j++) {
          g2[i * HID + j] += d * this.a[j];
          back[j] += d * w2[i * HID + j];
        }
      }
      for (let j = 0; j < HID; j++) {
        const d = back[j] * (1 - this.a[j] ** 2);
        g1[j * 2] += d * x;
        g1[j * 2 + 1] += d * y;
        h1[j] += d;
      }
    }
    this.n++;
    const c1 = 1 - 0.9 ** this.n, c2 = 1 - 0.999 ** this.n;
    this.w.forEach((w, k) => {
      const m = this.m[k], v = this.v[k], g = this.g[k];
      for (let i = 0; i < w.length; i++) {
        const q = g[i] / batch.length;
        m[i] = 0.9 * m[i] + 0.1 * q;
        v[i] = 0.999 * v[i] + 0.001 * q * q;
        w[i] -= (0.02 * (m[i] / c1)) / (Math.sqrt(v[i] / c2) + 1e-8);
      }
    });
    return loss / batch.length;
  }
}

/** Two classes of points: spirals, crescents, or a ring round a middle. */
function points(kind, seed) {
  const r = seeded(seed), out = [], e = () => (r() - 0.5) * 0.14;
  for (let i = 0; i < 220; i++) {
    const c = i % 2, u = r();
    if (kind === 0) {
      const a = u * 7.2 + (c ? Math.PI : 0), d = 0.1 + u * 0.82;
      out.push([Math.cos(a) * d + e(), Math.sin(a) * d + e(), c]);
    } else if (kind === 1) {
      const a = u * Math.PI, k = c ? 1 : -1;
      out.push([k * (Math.cos(a) * 0.62 - 0.28) + e(), k * (Math.sin(a) * 0.7 - 0.27) + e(), c]);
    } else {
      const a = u * 6.283, d = c ? 0.32 * Math.sqrt(r()) : 0.66 + 0.2 * r();
      out.push([Math.cos(a) * d + e(), Math.sin(a) * d + e(), c]);
    }
  }
  return out;
}

const MW = 60, MH = 46;
const learn = {
  fps: 14,
  make() {
    const [el, g] = canvas(MW, MH);
    return { el, g, img: g.createImageData(MW, MH), round: 0, hold: 9, last: 0 };
  },
  draw(g, H, t, s) {
    if (s.hold > 3) {
      s.data = points(s.round % 3, 11 + s.round);
      s.net = new Net(3 + s.round++);
      s.loss = [];
      s.start = t;
      s.hold = 0;
    }
    const dt = clamp(t - s.last, 0.02, 0.2);
    s.last = t;
    let l = s.loss.at(-1) ?? 0.7;
    if (!s.hold) {
      for (let i = 0; i < 14; i++) l = mix(l, s.net.train(Array.from({ length: 24 }, () => pick(s.data))), 0.12);
      s.loss.push(l);
    }
    let right = 0;
    for (const [x, y, c] of s.data) right += s.net.out(x, y) > 0.5 === Boolean(c);
    const acc = right / s.data.length;
    if (acc > 0.985 || t - s.start > 34) s.hold += dt;
    // what it would answer anywhere on the board
    const h = H - 164, w = h * (MW / MH), d = s.img.data;
    for (let j = 0; j < MH; j++) {
      for (let i = 0; i < MW; i++) {
        const p = s.net.out((((i + 0.5) / MW) * 2 - 1) * (MW / MH), 1 - ((j + 0.5) / MH) * 2), k = (j * MW + i) * 4;
        d[k] = mix(10, 150, p);
        d[k + 1] = mix(84, 74, p);
        d[k + 2] = mix(116, 40, p);
        d[k + 3] = 255;
      }
    }
    s.g.putImageData(s.img, 0, 0);
    page(g, H, 'A network, learning', true, t);
    g.drawImage(s.el, 48, 124, w, h);
    for (const [x, y, c] of s.data) dot(g, 48 + w / 2 + (x * h) / 2, 124 + h / 2 - (y * h) / 2, 7, c ? C.amber : C.cyan);
    const x = 48 + w + 48, lw = W - 48 - x, ly = H - 60;
    text(g, `${Math.round(acc * 100)}%`, x, 234, 132, acc > 0.95 ? C.green : C.ink, 900);
    text(g, 'sorted correctly', x + 4, 278, 30, C.soft);
    text(g, `${s.net.n.toLocaleString('en')} steps`, x + 4, 336, 32, C.ink, 700);
    text(g, 'Error', x + 4, 400, 27, C.soft);
    line(g, s.loss.map((v, i) => [x + (i / Math.max(60, s.loss.length)) * lw, ly - clamp(v / 0.8) * (ly - 420)]), C.pink, 5);
  },
};

const EW = 220, EH = 124;
const edges = {
  fps: 12,
  make() {
    const [a, ga] = canvas(EW, EH), [b, gb] = canvas(EW, EH);
    return { a, ga, b, gb, img: gb.createImageData(EW, EH), lum: new Float32Array(EW * EH) };
  },
  draw(g, H, t, s) {
    const q = s.ga;
    scene(q, EW, EH, 0);
    // a bridge and a car, so there is something to find
    q.strokeStyle = '#d8c9b0';
    q.lineWidth = 3;
    q.beginPath();
    q.arc(EW * 0.5, EH * 1.55, EH * 0.92, -2.6, -0.55);
    q.stroke();
    const x = ((t * 26) % (EW + 60)) - 30;
    q.fillStyle = '#c8344a';
    q.fillRect(x, EH - 26, 34, 9);
    q.fillRect(x + 7, EH - 33, 18, 8);
    for (const k of [7, 27]) dot(q, x + k, EH - 16, 4.5, '#0b0c10');
    const d = q.getImageData(0, 0, EW, EH).data, { lum } = s, o = s.img.data;
    for (let i = 0; i < lum.length; i++) lum[i] = d[i * 4] * 0.3 + d[i * 4 + 1] * 0.59 + d[i * 4 + 2] * 0.11;
    for (let y = 1; y < EH - 1; y++) {
      for (let k = 1; k < EW - 1; k++) {
        const i = y * EW + k;
        const gx = lum[i - EW + 1] + 2 * lum[i + 1] + lum[i + EW + 1] - lum[i - EW - 1] - 2 * lum[i - 1] - lum[i + EW - 1];
        const gy = lum[i + EW - 1] + 2 * lum[i + EW] + lum[i + EW + 1] - lum[i - EW - 1] - 2 * lum[i - EW] - lum[i - EW + 1];
        const m = clamp((Math.hypot(gx, gy) - 26) / 160), level = Math.abs(gy) > Math.abs(gx);
        o[i * 4] = m * (level ? 255 : 95);
        o[i * 4 + 1] = m * (level ? 180 : 230);
        o[i * 4 + 2] = m * (level ? 84 : 255);
        o[i * 4 + 3] = 255;
      }
    }
    s.gb.putImageData(s.img, 0, 0);
    page(g, H, 'Where one thing ends and the next begins', true, t);
    const top = 124, h = H - top - 84, w = Math.min(W - 96, h * (EW / EH)), x0 = (W - w) / 2;
    const cut = 0.5 + 0.42 * Math.sin(t * 0.5);
    g.drawImage(s.a, x0, top, w, h);
    g.drawImage(s.b, EW * cut, 0, EW * (1 - cut), EH, x0 + w * cut, top, w * (1 - cut), h);
    line(g, [[x0 + w * cut, top], [x0 + w * cut, top + h]], C.ink, 4);
    text(g, 'Upright edges', x0, H - 34, 29, C.cyan, 700);
    text(g, 'Level edges', x0 + 250, H - 34, 29, C.amber, 700);
  },
};

// ---- Cloud center: write it down once, and notice when it jumps
const HOSTS = ['192.0.2.', '198.51.100.', '203.0.113.']; // reserved for documentation
const WORDS = ['login', 'update', 'secure', 'parcel', 'invoice', 'cdn'];
const threat = {
  fps: 10,
  make: () => ({ seen: new Set(), rows: [], next: 0 }),
  draw(g, H, t, s) {
    if (t > s.next) {
      s.next = t + 0.42;
      const f = Math.floor(Math.random() * 4);
      const raw = Math.random() < 0.6 ? `${pick(HOSTS)}${1 + Math.floor(Math.random() * 24)}` : `${pick(WORDS)}.example`;
      // each feed has its own way of writing the same thing
      const wrote = [raw, `hxxp://${raw.replace(/\./g, '[.]')}`, raw.toUpperCase(), `${raw}:443`][f];
      const key = wrote.toLowerCase().replace('hxxp://', '').replace(/\[\.\]/g, '.').replace(/:\d+$/, '');
      s.rows.unshift({ f, wrote, key, known: s.seen.has(key), t });
      s.rows.length = Math.min(s.rows.length, 9);
      s.seen.add(key);
      if (s.seen.size > 50) s.seen.clear();
    }
    page(g, H, 'Indicator stream', true, t);
    text(g, '24,000+', 48, 214, 100, C.ink, 900);
    text(g, 'indicators from 4 public feeds in the real pipeline', 52, 256, 28, C.soft, 600, 'left', 800);
    text(g, 'As written', 48, 318, 26, C.dim, 700);
    text(g, 'As stored', 700, 318, 26, C.dim, 700);
    s.rows.forEach((r, i) => {
      const y = 364 + i * 46;
      if (y > H - 24) return;
      g.globalAlpha = clamp(1.2 - i * 0.1) * clamp((t - r.t) * 6);
      text(g, `Feed ${'ABCD'[r.f]}`, 48, y, 27, C.amber, 700);
      text(g, r.wrote, 170, y, 27, C.soft, 500, 'left', 480);
      text(g, r.key, 700, y, 27, C.ink, 650, 'left', 330);
      text(g, r.known ? 'Known' : 'New', W - 48, y, 27, r.known ? C.dim : C.green, 700, 'right');
      g.globalAlpha = 1;
    });
  },
};

const anomaly = {
  fps: 12,
  make: () => ({ v: Array.from({ length: 90 }, () => 40 + Math.random() * 16), z: new Array(90).fill(0), next: 0, hot: 0, alerts: 0, mean: 48, sd: 5 }),
  draw(g, H, t, s) {
    if (t > s.next) {
      s.next = t + 0.16;
      if (Math.random() < 0.012) s.hot = 3;
      const x = 48 + 9 * Math.sin(t * 0.35) + (Math.random() - 0.5) * 17 + (s.hot-- > 0 ? 62 + Math.random() * 26 : 0);
      const past = s.v.slice(-40);
      s.mean = past.reduce((a, b) => a + b, 0) / past.length;
      s.sd = Math.sqrt(past.reduce((a, b) => a + (b - s.mean) ** 2, 0) / past.length) || 1;
      const z = (x - s.mean) / s.sd;
      if (z > 3) s.alerts++;
      s.v.push(x);
      s.z.push(z);
      s.v.shift();
      s.z.shift();
    }
    page(g, H, 'Spike detector', true, t);
    const x0 = 48, w = W - 96, y1 = H - 96, k = (y1 - 250) / 130;
    const Y = (v) => y1 - clamp(v, 0, 140) * k;
    const cap = Y(s.mean + 3 * s.sd);
    box(g, x0, Y(s.mean + s.sd), w, Y(s.mean - s.sd) - Y(s.mean + s.sd), C.wash);
    g.setLineDash([16, 12]);
    line(g, [[x0, cap], [x0 + w, cap]], C.amber, 3);
    g.setLineDash([]);
    text(g, '3 standard deviations', x0 + 8, cap - 14, 25, C.amber, 650);
    line(g, s.v.map((v, i) => [x0 + (i / 89) * w, Y(v)]), C.cyan, 5);
    s.z.forEach((z, i) => z > 3 && dot(g, x0 + (i / 89) * w, Y(s.v[i]), 12, C.red));
    const z = s.z.at(-1);
    text(g, z.toFixed(1), 48, 206, 100, z > 3 ? C.red : C.ink, 900);
    text(g, 'z-score now', 270, 206, 30, C.soft);
    text(g, `${s.alerts} ${s.alerts === 1 ? 'alert' : 'alerts'} sent`, W - 48, 206, 40, s.alerts ? C.red : C.soft, 750, 'right');
    text(g, 'Indicators per minute, simulated', 48, H - 34, 27, C.dim, 600);
  },
};

export const DEMOS = { vision, match, hash, evidence, score, tests, learn, edges, threat, anomaly };
