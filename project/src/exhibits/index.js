// Every screen inside a building, by the key it has in district.json. Live
// calculations are in demos.js; the boards here draw what content.js says.

import { CERTIFICATES, EDUCATION, IDENTITY, JOURNAL, MILESTONES, MUSIC, RECORD, STOPS, TIMELINE, project } from '../content.js';
import { MARKS } from '../scene/canvasArt.js';
import { G } from '../game/runtime.js';
import { DEMOS } from './demos.js';
import { C, W, box, clamp, dot, line, page, para, seeded, text } from './kit.js';

const still = (draw) => ({ fps: 0, make: () => ({}), draw });

// ---- Legacy Tower
const wins = still((g, H) => {
  page(g, H, 'Competitions');
  const step = (H - 124) / 3;
  RECORD.forEach((r, i) => {
    const x = 48 + (i % 2) * 612, y = 150 + Math.floor(i / 2) * step;
    text(g, r.metric, x, y + 34, i ? 46 : 60, i ? C.ink : C.amber, 900, 'left', 560);
    text(g, r.name, x, y + 74, 29, C.cyan, 700, 'left', 560);
    para(g, r.text, x, y + 108, 560, 24, 30, C.soft, 500, 2);
  });
});

const metrics = still((g, H) => {
  page(g, H, 'Engineering milestones');
  const step = (H - 116) / 2;
  MILESTONES.forEach((m, i) => {
    const x = 48 + (i % 4) * 302, y = 128 + Math.floor(i / 4) * step;
    text(g, m.metric, x, y + 86, 82, i ? C.ink : C.amber, 900, 'left', 270);
    text(g, m.name, x, y + 130, 29, C.cyan, 700);
    para(g, m.text, x, y + 166, 270, 25, 31, C.soft, 500, 2);
  });
});

/** Splits "Course name, Issuer" at its last comma. */
const issued = (c) => {
  const i = c.lastIndexOf(',');
  return i > 0 ? [c.slice(0, i), c.slice(i + 2)] : [c, ''];
};
const certs = still((g, H) => {
  page(g, H, 'Certifications');
  const w = 282, h = (H - 160) / 2;
  CERTIFICATES.forEach((c, i) => {
    const x = 48 + (i % 4) * 302, y = 122 + Math.floor(i / 4) * (h + 16);
    const [name, by] = issued(c);
    box(g, x, y, w, h, '#ece5d4');
    box(g, x + 9, y + 9, w - 18, h - 18, null, '#a9824a', 3);
    para(g, name, x + 24, y + 48, w - 48, 23, 28, '#1c1712', 750, 3);
    text(g, by, x + 24, y + h - 28, 19, '#7a5a2a', 700, 'left', w - 80);
    dot(g, x + w - 36, y + h - 36, 13, '#b8322c');
  });
});

const timeline = {
  fps: 12,
  make: () => ({}),
  draw(g, H, t) {
    page(g, H, 'Timeline');
    const y = H * 0.54, step = (W - 150) / (TIMELINE.length - 1);
    const run = (t * 0.12) % 1.25;
    line(g, [[60, y], [W - 60, y]], C.line, 6);
    line(g, [[60, y], [60 + (W - 120) * clamp(run), y]], C.cyan, 6);
    TIMELINE.forEach(([when, what], i) => {
      const x = 75 + i * step, on = run * (W - 120) > x - 60;
      g.save();
      g.translate(x, y);
      g.rotate(Math.PI / 4);
      box(g, -11, -11, 22, 22, on ? C.amber : C.night, C.amber, 4);
      g.restore();
      const left = clamp(x - 90, 40, W - 270), yy = i % 2 ? y + 62 : y - 116;
      text(g, when, left, yy, 34, on ? C.amber : C.soft, 850);
      para(g, what, left, yy + 32, 240, 22, 26, C.ink, 550, 3);
    });
  },
};

// ---- Residential block
const about = still((g, H) => {
  page(g, H, IDENTITY.name);
  let y = para(g, IDENTITY.tagline, 48, 168, 1160, 44, 54, C.ink, 700, 3) + 14;
  for (const r of IDENTITY.roles) {
    text(g, r, 48, y, 36, C.cyan, 700);
    y += 50;
  }
  text(g, `${IDENTITY.base}. ${IDENTITY.status}.`, 48, H - 104, 32, C.soft);
  text(g, `Studies ${EDUCATION.degree} at ${EDUCATION.school}`, 48, H - 48, 32, C.amber, 650);
});

// sky, horizon and land; then how the land is cut: hills, sea, walls, towers
const VIEWS = [
  ['#7fa8c9', '#eef3f2', '#4d6470', 90, (r) => 0.3 + 0.34 * r],
  ['#f08a4b', '#ffd9a0', '#2f6f7a', 20, (r, x) => 0.5 + Math.sin(x * 0.03) * 0.01],
  ['#e58a7a', '#f6c98a', '#9a3f3a', 70, (r, x) => ((x / 70) % 2 ? 0.4 : 0.46)],
  ['#2b3a63', '#d98a6a', '#161c30', 70, (r) => 0.2 + 0.32 * r],
];
const journal = {
  fps: 0.5,
  make: () => ({}),
  draw(g, H, t) {
    const n = Math.floor(t / 6) % JOURNAL.length;
    const [place, year, words] = JOURNAL[n];
    const [sky, low, land, step, cut] = VIEWS[n];
    const f = g.createLinearGradient(0, 0, 0, H * 0.6);
    f.addColorStop(0, sky);
    f.addColorStop(1, low);
    g.fillStyle = f;
    g.fillRect(0, 0, W, H);
    const r = seeded(n + 4);
    g.fillStyle = land;
    g.beginPath();
    g.moveTo(0, H);
    for (let x = 0; x <= W + step; x += step) {
      const y = H * cut(r(), x);
      g.lineTo(x, y);
      if (n > 1) g.lineTo(x + step, y); // walls and towers have flat tops
    }
    g.lineTo(W, H);
    g.fill();
    box(g, 0, H * 0.58, W, H * 0.42, 'rgba(8,8,14,.7)');
    g.textBaseline = 'alphabetic';
    text(g, place, 56, H * 0.58 + 104, 104, '#fff', 900);
    text(g, year, W - 56, H * 0.58 + 96, 56, C.amber, 800, 'right');
    para(g, words, 56, H * 0.58 + 164, 1160, 36, 46, '#f3ead9', 550, 2);
  },
};

const music = {
  fps: 12,
  make: () => ({}),
  draw(g, H, t) {
    page(g, H, 'On the turntable');
    const n = Math.floor(t / 5) % MUSIC.artists.length;
    text(g, MUSIC.artists[n], 48, 230, 104, C.amber, 900, 'left', 1180);
    text(g, 'From the shelf upstairs', 52, 284, 34, C.soft, 600);
    for (let i = 0; i < 40; i++) {
      const v = Math.abs(Math.sin(t * (2.1 + (i % 7) * 0.4) + i * 1.3) * Math.sin(t * 0.9 + i * 0.37));
      const h = 16 + v * (H - 380);
      box(g, 48 + i * 30, H - 46 - h, 21, h, i % 9 === 4 ? C.pink : C.cyan);
    }
  },
};

const menu = still((g, H) => {
  box(g, 0, 0, W, H, '#17120f');
  g.textBaseline = 'alphabetic';
  text(g, 'Today', 56, 108, 84, '#ffe3b0', 900);
  ['Filter coffee', 'Masala chai', 'Cold brew', 'Toast and jam', 'Samosa'].forEach((x, i) => text(g, x, 60, 206 + i * 84, 54, '#f6ead6', 650));
  para(g, 'The person upstairs counts every cup, in a Caffeine Tracker built with SwiftUI.', 760, 206, 460, 38, 50, '#ffb454', 600, 6);
});

// ---- Research Institute
const school = still((g, H) => {
  page(g, H, EDUCATION.school);
  text(g, EDUCATION.degree, 48, 176, 58, C.amber, 850);
  text(g, EDUCATION.years, 48, 222, 32, C.soft);
  text(g, EDUCATION.role, 48, 268, 30, C.soft);
  EDUCATION.courses.forEach((c, i) => {
    const x = 48 + (i % 2) * 600, y = 304 + Math.floor(i / 2) * 76;
    box(g, x, y, 580, 60, C.wash, C.line);
    text(g, c, x + 22, y + 40, 28, C.ink, 650, 'left', 540);
  });
  text(g, 'Certificates', 48, 510, 32, C.cyan, 750);
  CERTIFICATES.forEach((c, i) => text(g, c, 48 + (i % 2) * 600, 552 + Math.floor(i / 2) * 38, 23, C.soft, 500, 'left', 570));
});

const satellite = {
  fps: 12,
  make() {
    const r = seeded(9);
    const site = () => ({ x: r() * 0.86 + 0.07, y: r() * 0.78 + 0.11, hot: r(), dots: Array.from({ length: 6 + Math.floor(r() * 14) }, () => [(r() - 0.5) * 0.055, (r() - 0.5) * 0.09]) });
    return { sites: Array.from({ length: 26 }, site) };
  },
  draw(g, H, t, s) {
    page(g, H, 'SATAT: heat from orbit');
    const x0 = 48, y0 = 124, w = 660, h = H - 170;
    box(g, x0, y0, w, h, '#04141c', C.line);
    const sweep = (t * 0.16) % 1.15;
    for (const q of s.sites) {
      const seen = sweep > q.x, X = x0 + q.x * w, Y = y0 + q.y * h;
      for (const [a, b] of q.dots) box(g, X + a * w, Y + b * h, 5, 5, seen ? `rgb(255,${Math.round(200 - 110 * q.hot)},70)` : 'rgba(163,192,207,.34)');
      if (seen && q.hot > 0.72) {
        g.strokeStyle = C.amber;
        g.lineWidth = 3;
        g.beginPath();
        g.arc(X, Y, 34, 0, 7);
        g.stroke();
      }
    }
    if (sweep < 1) line(g, [[x0 + sweep * w, y0], [x0 + sweep * w, y0 + h]], C.cyan, 3);
    text(g, '45,498', 752, 200, 84, C.ink, 900);
    text(g, 'detections against 3,838 facilities', 756, 238, 25, C.soft, 600, 'left', 480);
    const bar = (y, name, v, shown, c) => {
      text(g, name, 756, y, 28, C.ink, 700);
      box(g, 756, y + 16, 340, 30, C.wash);
      box(g, 756, y + 16, 340 * (v - 0.5) * 2, 30, c);
      text(g, shown, W - 48, y + 44, 38, c, 850, 'right');
    };
    bar(306, 'Random split: too good', 0.99, '0.99', C.dim);
    bar(402, 'Split by site: honest', 0.951, '0.951', C.green);
    para(g, 'ROC AUC. The first number was leakage; finding it was the point.', 756, 500, 460, 27, 35, C.soft, 500, 3);
  },
};

// ---- Innovation Exchange
const STAGES = [['Normalize', 'names, addresses, phones'], ['Retrieve', 'several channels, sparse'], ['Prune', 'about 100 candidates left'], ['Compare', 'features for each pair'], ['Rank', 'two-stage LightGBM'], ['Decide', 'one owner per record']];
const pipeline = {
  fps: 15,
  make: () => ({}),
  draw(g, H, t) {
    page(g, H, 'From messy records to one answer');
    const w = 176, gap = (W - 96 - w * 6) / 5, y = 160, h = 176;
    STAGES.forEach(([a, b], i) => {
      const x = 48 + i * (w + gap), on = Math.floor(t * 1.2) % 6 === i;
      box(g, x, y, w, h, on ? 'rgba(95,230,255,.20)' : C.wash, on ? C.cyan : C.line, 3);
      text(g, a, x + 16, y + 48, 30, C.ink, 800, 'left', w - 30);
      para(g, b, x + 16, y + 88, w - 30, 22, 28, C.soft, 500, 3);
      // fewer and fewer pairs travel on
      const n = i < 5 ? 7 - i : 0;
      for (let k = 0; k < n; k++) box(g, x + w + ((t * 0.8 + k / n) % 1) * (gap - 7), y + 30 + ((k * 53) % 118), 7, 7, C.amber);
    });
    [['0.991', 'recall, US records', C.ink], ['0.985', 'recall, India records', C.ink], ['0.54', 'India, matching names only', C.dim]].forEach(([n, name, c], i) => {
      text(g, n, 48 + i * 392, 470, 104, c, 900);
      text(g, name, 52 + i * 392, 510, 28, C.soft);
    });
    text(g, 'CPU only. Under 2.5 GB of memory. Stops and resumes anywhere.', 48, H - 48, 29, C.amber, 650);
  },
};

// ---- Cloud center: service, then where it stands on the board
const NODES = { bridge: ['EventBridge', 144, 0.42], pull: ['Lambda', 380, 0.42], raw: ['S3', 620, 0.2], table: ['DynamoDB', 620, 0.6], alert: ['Lambda', 870, 0.78], sns: ['SNS', 1130, 0.78], api: ['API Gateway', 870, 0.36], cdn: ['CloudFront', 1130, 0.36] };
const WIRES = [['bridge', 'pull'], ['pull', 'raw'], ['pull', 'table'], ['table', 'alert'], ['alert', 'sns'], ['table', 'api'], ['api', 'cdn']];
const flow = {
  fps: 15,
  make: () => ({}),
  draw(g, H, t) {
    page(g, H, 'Cyvora: nothing runs until something arrives');
    const at = (k) => [NODES[k][1], 100 + (H - 190) * NODES[k][2]];
    WIRES.forEach(([a, b], i) => {
      const [x0, y0] = at(a), [x1, y1] = at(b);
      line(g, [[x0, y0], [x1, y1]], C.line, 5);
      const u = (((t * 0.42 - i * 0.16) % 1.4) + 1.4) % 1.4;
      if (u < 1) box(g, x0 + (x1 - x0) * u - 8, y0 + (y1 - y0) * u - 8, 16, 16, b === 'sns' ? C.red : C.amber);
    });
    for (const k in NODES) {
      const [x, y] = at(k), hot = Math.sin(t * 2.6 - x * 0.01) > 0.6;
      box(g, x - 96, y - 38, 192, 76, hot ? '#0c3a4a' : '#072231', hot ? C.cyan : C.line, 3);
      text(g, NODES[k][0], x, y + 11, 30, C.ink, 750, 'center', 176);
    }
    text(g, 'Terraform', 48, H - 40, 30, C.amber, 700);
    text(g, 'GitHub Actions with OIDC', 226, H - 40, 30, C.soft, 600);
    text(g, '111 tests, about $0 a month', W - 48, H - 40, 30, C.soft, 600, 'right');
  },
};

// ---- Sentinel Tower: the table in the middle of the lobby, seen from above
const airspace = {
  fps: 15,
  make: () => ({}),
  draw(g, H, t) {
    page(g, H, 'Airspace over the city', true, t);
    const R = (H - 170) / 2, x0 = 60 + R, y0 = 128 + R, half = G.data?.half ?? 216;
    for (const k of [1, 0.66, 0.33]) {
      g.strokeStyle = C.line;
      g.lineWidth = 3;
      g.beginPath();
      g.arc(x0, y0, R * k, 0, 7);
      g.stroke();
    }
    line(g, [[x0, y0], [x0 + Math.cos(t * 1.4) * R, y0 + Math.sin(t * 1.4) * R]], C.cyan, 4);
    const list = G.traffic?.drones ?? [];
    list.forEach((o, i) => {
      const down = o.fall > 0, c = down ? C.red : C.amber, y = 172 + i * 46;
      dot(g, x0 + (o.x / half) * R, y0 + (o.z / half) * R, 9, c);
      text(g, `Drone ${i + 1}`, x0 + R + 70, y, 30, C.ink, 700);
      text(g, down ? 'Down' : `${Math.round(o.y)} m up`, W - 48, y, 30, down ? C.red : C.soft, 600, 'right');
    });
  },
};

// ---- Transit Exchange: where each stop is on the board
export const BOARD = { neon: [0.8, 0.17], circuit: [0.9, 0.47], oldtown: [0.1, 0.17], midtown: [0.46, 0.47], institute: [0.24, 0.66], southgate: [0.6, 0.84], depot: [0.9, 0.84] };
export const ROUTES = [['#0a87ad', ['oldtown', 'midtown', 'southgate', 'depot']], ['#d9790c', ['institute', 'midtown', 'neon']], ['#c92f73', ['neon', 'circuit', 'depot']]];
const lines = still((g, H) => {
  box(g, 0, 0, W, H, '#e9ebe6');
  box(g, 0, 0, W, 92, '#10141a');
  g.textBaseline = 'alphabetic';
  text(g, 'NightWatch lines', 40, 64, 48, '#fff', 850);
  const at = (k) => [BOARD[k][0] * W, 92 + BOARD[k][1] * (H - 110)];
  g.lineJoin = 'round';
  for (const [c, stops] of ROUTES) line(g, stops.map(at), c, 17);
  for (const k in BOARD) {
    const [x, y] = at(k), right = BOARD[k][0] > 0.7;
    dot(g, x, y, k === 'midtown' ? 25 : 19, '#10141a');
    dot(g, x, y, k === 'midtown' ? 17 : 12, '#fff');
    text(g, STOPS[k], x + (right ? -30 : 30), y - 24, 34, '#10141a', 800, right ? 'right' : 'left');
  }
});

// ---- Title card of a project, for a terminal with no recording to play
const MORE = {
  'entity-forge'(g, s) {
    for (const [x, y] of [[-0.8, -0.5], [-0.8, 0.5], [0.72, 0]]) {
      g.beginPath();
      g.arc(x * s, y * s, s * 0.24, 0, 7);
      g.stroke();
      if (x > 0) continue;
      line(g, [[(x + 0.26) * s, y * s * 0.86], [0.46 * s, 0.08 * s * Math.sign(y)]], C.cyan, 13);
    }
  },
  fakeshield(g, s) {
    g.strokeRect(-s * 0.8, -s * 0.62, s * 1.6, s * 1.24);
    g.beginPath();
    g.arc(-s * 0.3, -s * 0.18, s * 0.17, 0, 7);
    g.stroke();
    line(g, [[-s * 0.72, s * 0.5], [-s * 0.1, s * 0.12], [s * 0.2, s * 0.34], [s * 0.6, -s * 0.06]], C.cyan, 13);
  },
};
const card = (id) => ({
  fps: 10,
  make: () => ({}),
  draw(g, H, t) {
    const p = project(id);
    page(g, H, p.name);
    g.save();
    g.translate(W - 210, 280);
    g.strokeStyle = g.fillStyle = C.cyan;
    g.globalAlpha = 0.75 + 0.2 * Math.sin(t * 1.5);
    g.lineWidth = 13;
    g.lineJoin = g.lineCap = 'round';
    (MARKS[id] || MORE[id])(g, 118);
    g.restore();
    text(g, p.metric, 44, 268, 158, C.amber, 900, 'left', 800);
    text(g, p.metricLabel, 52, 316, 34, C.soft, 600, 'left', 800);
    para(g, p.sub, 52, 398, 860, 44, 54, C.ink, 700, 2);
    text(g, p.stack.join('   '), 52, H - 48, 29, C.soft, 600, 'left', 1170);
  },
});

/** What the cards floating in the Legacy Tower say, one after another. */
export const FLOATING = { 'card:wins': RECORD, 'card:metrics': MILESTONES };
export function floating(g, item) {
  g.clearRect(0, 0, 640, 480);
  box(g, 0, 0, 640, 480, 'rgba(3,20,30,.82)');
  g.textBaseline = 'alphabetic';
  text(g, item.metric, 40, 190, 128, C.ink, 900, 'left', 560);
  text(g, item.name, 42, 268, 40, C.cyan, 750, 'left', 560);
  para(g, item.text, 42, 324, 556, 32, 42, C.soft, 550, 3);
}

const BOARDS = { wins, metrics, certs, timeline, about, journal, music, menu, school, satellite, pipeline, flow, airspace, lines };
/** The painter for a screen key, or null. */
export const painter = (k) => (k.startsWith('video:') ? card(k.slice(6)) : BOARDS[k] || DEMOS[k] || null);

/**
 * A canvas with a painter attached, `px` wide. `paint(t)` draws the picture at
 * t seconds; when `fps` is 0 once is enough.
 */
export function surface(key, px, ratio, el = document.createElement('canvas')) {
  const p = painter(key);
  if (!p) return null;
  el.width = px;
  el.height = Math.round(px * ratio);
  const g = el.getContext('2d');
  const state = p.make();
  return {
    canvas: el,
    fps: p.fps,
    paint(t) {
      g.setTransform(px / W, 0, 0, px / W, 0, 0);
      p.draw(g, W * ratio, t, state);
    },
  };
}
