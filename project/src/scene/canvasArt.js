import * as THREE from 'three';
import { FIELD_LOG, IDENTITY, LINKS, POSTED, SKILLS } from '../content.js';

// Everything printed inside the 3D world: posters, adverts, front pages,
// cartridge labels, the phone screen and the opening hologram. Drawn to canvas from
// content.js so in-world copy always matches the panels.

export const SANS = 'Inter, "Helvetica Neue", Arial, sans-serif';
const INK = '#17120e';
const CYAN = '#5fe6ff';

function board(w, h) {
  const el = document.createElement('canvas');
  el.width = w;
  el.height = h;
  return [el, el.getContext('2d')];
}

function texture(el, srgb = true) {
  const t = new THREE.CanvasTexture(el);
  t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace;
  t.anisotropy = 8;
  t.generateMipmaps = true;
  t.minFilter = THREE.LinearMipmapLinearFilter;
  return t;
}

/** Largest size at which `text` fits `max` pixels wide. */
function fit(g, text, max, size, font) {
  let s = size;
  do g.font = font(s);
  while (g.measureText(text).width > max && (s -= 2) > 8);
  return s;
}

function wrap(g, text, x, y, max, lh, lines = 9) {
  let row = '';
  let n = 0;
  for (const word of text.split(' ')) {
    const next = row ? `${row} ${word}` : word;
    if (g.measureText(next).width > max && row) {
      if (++n >= lines) {
        g.fillText(`${row}…`, x, y);
        return y + lh;
      }
      g.fillText(row, x, y);
      y += lh;
      row = word;
    } else row = next;
  }
  g.fillText(row, x, y);
  return y + lh;
}

function paper(g, x, y, w, h, tint, seed) {
  g.fillStyle = tint;
  g.fillRect(x, y, w, h);
  let s = seed * 9301 + 49297;
  const rnd = () => (s = (s * 9301 + 49297) % 233280) / 233280;
  for (let i = 0; i < 320; i++) {
    g.fillStyle = `rgba(60,35,15,${rnd() * 0.055})`;
    g.fillRect(x + rnd() * w, y + rnd() * h, rnd() * 46, rnd() * 3 + 1);
  }
  const v = g.createRadialGradient(x + w / 2, y + h / 2, h * 0.3, x + w / 2, y + h / 2, w * 0.68);
  v.addColorStop(0, 'rgba(70,35,10,0)');
  v.addColorStop(1, 'rgba(70,35,10,.42)');
  g.fillStyle = v;
  g.fillRect(x, y, w, h);
}

// One line-art mark per project, drawn in ink.
export const MARKS = {
  patchproof(g, s) {
    g.beginPath();
    g.moveTo(0, -s);
    g.lineTo(s * 0.82, -s * 0.62);
    g.quadraticCurveTo(s * 0.86, s * 0.42, 0, s);
    g.quadraticCurveTo(-s * 0.86, s * 0.42, -s * 0.82, -s * 0.62);
    g.closePath();
    g.stroke();
    g.beginPath();
    g.moveTo(-s * 0.36, 0);
    g.lineTo(-s * 0.06, s * 0.32);
    g.lineTo(s * 0.42, -s * 0.34);
    g.stroke();
  },
  satat(g, s) {
    g.beginPath();
    g.arc(0, 0, s * 0.6, 0, 7);
    g.stroke();
    for (const k of [0.25, 0.58]) {
      g.beginPath();
      g.ellipse(0, 0, s * 0.6, s * 0.6 * k, 0, 0, 7);
      g.stroke();
    }
    g.save();
    g.rotate(-0.5);
    g.beginPath();
    g.ellipse(0, 0, s * 1.08, s * 0.36, 0, 0.35, 5.9);
    g.stroke();
    g.fillRect(s * 0.88, -s * 0.34, s * 0.2, s * 0.2);
    g.restore();
  },
  cyvora(g, s) {
    g.beginPath();
    g.arc(-s * 0.42, s * 0.18, s * 0.42, 1.57, 4.5);
    g.arc(0, -s * 0.24, s * 0.52, 3.6, 5.9);
    g.arc(s * 0.5, s * 0.16, s * 0.44, 4.9, 1.57);
    g.closePath();
    g.stroke();
    for (let i = -1; i < 2; i++) {
      g.beginPath();
      g.moveTo(i * s * 0.36, s * 0.6);
      g.lineTo(i * s * 0.36, s * (0.86 + 0.14 * (i === 0)));
      g.stroke();
    }
  },
  'second-act'(g, s) {
    g.beginPath();
    g.moveTo(-s, s * 0.8);
    for (let i = 0; i < 4; i++) {
      g.lineTo(-s + (i + 0.5) * s * 0.5, s * (0.8 - i * 0.42));
      g.lineTo(-s + (i + 1) * s * 0.5, s * (0.8 - i * 0.42));
      if (i < 3) g.lineTo(-s + (i + 1) * s * 0.5, s * (0.38 - i * 0.42));
    }
    g.stroke();
    g.beginPath();
    g.arc(s * 0.74, -s * 0.8, s * 0.17, 0, 7);
    g.stroke();
  },
  bodyholics(g, s) {
    g.beginPath();
    g.moveTo(-s * 0.55, 0);
    g.lineTo(s * 0.55, 0);
    g.stroke();
    for (const k of [-1, 1]) {
      g.strokeRect(k * s * 0.72 - s * 0.13, -s * 0.62, s * 0.26, s * 1.24);
      g.strokeRect(k * s * 0.99 - s * 0.09, -s * 0.38, s * 0.18, s * 0.76);
    }
  },
  'sentinel-ops'(g, s) {
    for (const [x, y] of [[-1, -1], [1, -1], [-1, 1], [1, 1]]) {
      g.beginPath();
      g.moveTo(x * s * 0.95, y * s * 0.45);
      g.lineTo(x * s * 0.95, y * s * 0.95);
      g.lineTo(x * s * 0.45, y * s * 0.95);
      g.stroke();
      g.beginPath();
      g.arc(x * s * 0.46, y * s * 0.36, s * 0.2, 0, 7);
      g.stroke();
      g.beginPath();
      g.moveTo(x * s * 0.3, y * s * 0.22);
      g.lineTo(0, 0);
      g.stroke();
    }
    g.fillRect(-s * 0.12, -s * 0.12, s * 0.24, s * 0.24);
  },
};

// Six project posters, then eight flyers that belong to the city itself.
export const SHEETS = [4, 4];

// ground, ink, accent for each project poster
const STOCK = [
  ['#e8402c', '#170a08', '#ffe9d2'],
  ['#f2b632', '#1a1206', '#fff6dc'],
  ['#6a3cc8', '#0e0724', '#ffd9f0'],
  ['#ff7a3d', '#1c0b04', '#fff0df'],
  ['#e9e2d2', '#14110d', '#d8261c'],
  ['#d61f69', '#1b0410', '#ffe1ec'],
];

/** Ink that did not quite take, and grit from the wall behind. */
function wear(g, w, h, seed) {
  let s = seed * 9301 + 49297;
  const rnd = () => (s = (s * 9301 + 49297) % 233280) / 233280;
  for (let i = 0; i < 240; i++) {
    g.fillStyle = rnd() > 0.5 ? `rgba(255,245,230,${rnd() * 0.07})` : `rgba(10,6,4,${rnd() * 0.09})`;
    g.fillRect(rnd() * w, rnd() * h, rnd() * 60, rnd() * 2.4 + 0.6);
  }
}

/** Project posters: one number, one mark, one name, big enough for a street. */
function poster(g, p, i, W, H) {
  const [ground, ink, accent] = STOCK[i];
  g.fillStyle = ground;
  g.fillRect(0, 0, W, H);
  const name = p.name.toUpperCase();
  g.textAlign = 'left';
  g.textBaseline = 'alphabetic';
  const mark = (x, y, s, w, c) => {
    g.save();
    g.translate(x, y);
    g.strokeStyle = g.fillStyle = c;
    g.lineWidth = w;
    g.lineJoin = g.lineCap = 'round';
    MARKS[p.id](g, s);
    g.restore();
  };
  if (i % 3 === 0) {
    // slab of ink on top, mark breaking out of it
    g.fillStyle = ink;
    g.fillRect(0, 0, W, H * 0.56);
    mark(W * 0.5, H * 0.33, 150, 20, accent);
    g.fillStyle = ink;
    const n = fit(g, name, W - 56, 200, (k) => `900 ${k}px ${SANS}`);
    g.fillText(name, 26, H * 0.56 + n * 0.86);
    fit(g, p.metric, W * 0.5, 104, (k) => `900 ${k}px ${SANS}`);
    g.fillText(p.metric, 28, H - 74);
  } else if (i % 3 === 1) {
    // the number carries it
    fit(g, p.metric, W - 44, 300, (k) => `900 ${k}px ${SANS}`);
    g.fillStyle = ink;
    g.letterSpacing = '-6px';
    g.fillText(p.metric, 18, 236);
    g.letterSpacing = '0px';
    mark(W * 0.62, H * 0.56, 132, 16, ink);
    g.fillStyle = ink;
    g.fillRect(0, H - 214, W, 214);
    g.fillStyle = ground;
    const n = fit(g, name, W - 56, 150, (k) => `900 ${k}px ${SANS}`);
    g.fillText(name, 26, H - 214 + 26 + n * 0.8);
  } else {
    // name up the side, mark filling the rest
    g.fillStyle = accent;
    g.beginPath();
    g.arc(W * 0.6, H * 0.4, 196, 0, 7);
    g.fill();
    mark(W * 0.6, H * 0.4, 122, 18, ink);
    g.save();
    g.translate(110, H - 170);
    g.rotate(-Math.PI / 2);
    g.fillStyle = ink;
    fit(g, name, H - 210, 118, (k) => `900 ${k}px ${SANS}`);
    g.fillText(name, 0, 0);
    g.restore();
    g.fillStyle = ink;
    fit(g, p.metric, W * 0.5, 92, (k) => `900 ${k}px ${SANS}`);
    g.fillText(p.metric, 28, H - 76);
  }
  g.fillStyle = i % 3 === 1 ? ground : ink;
  fit(g, p.sub, W - 56, 27, (k) => `700 ${k}px ${SANS}`);
  g.fillText(p.sub, 28, H - 26);
  fit(g, p.metricLabel, W - 56, 23, (k) => `600 ${k}px ${SANS}`);
  g.fillText(p.metricLabel, 28, H - 56 + (i % 3 === 1 ? -2 : 6));
}

/** The figure people keep reporting: hood, narrow visor, line overhead. */
function figure(g, x, y, s, c, visor) {
  g.save();
  g.translate(x, y);
  g.scale(s, s);
  g.fillStyle = c;
  g.beginPath(); // hood and shoulders
  g.moveTo(0, -60);
  g.bezierCurveTo(30, -60, 40, -34, 37, -6);
  g.bezierCurveTo(60, 4, 86, 16, 92, 70);
  g.lineTo(-92, 70);
  g.bezierCurveTo(-86, 16, -60, 4, -37, -6);
  g.bezierCurveTo(-40, -34, -30, -60, 0, -60);
  g.fill();
  g.fillStyle = visor;
  g.beginPath(); // one slim band, no eyes
  g.moveTo(-26, -22);
  g.lineTo(26, -22);
  g.lineTo(20, -13);
  g.lineTo(-20, -13);
  g.fill();
  g.restore();
}

const FLYERS = [
  (g, W, H) => {
    g.fillStyle = '#e2c592';
    g.fillRect(0, 0, W, H);
    g.fillStyle = INK;
    g.textAlign = 'center';
    fit(g, 'WANTED', W - 60, 150, (n) => `900 ${n}px ${SANS}`);
    g.fillText('WANTED', W / 2, 136);
    g.fillRect(44, 164, W - 88, 300);
    figure(g, W / 2, 340, 1.75, '#46301c', '#e2c592');
    g.fillStyle = INK;
    g.font = `800 33px ${SANS}`;
    g.fillText('For leaving by the window', W / 2, 522);
    g.font = `500 25px ${SANS}`;
    g.fillText('Hood, dark suit, blue light at the wrists.', W / 2, 566);
    g.fillText('Do not follow onto the roof.', W / 2, 600);
    g.font = `900 40px ${SANS}`;
    g.fillText('CALL NIGHTWATCH', W / 2, 660);
  },
  (g, W, H) => {
    g.fillStyle = '#17070f';
    g.fillRect(0, 0, W, H);
    g.lineWidth = 12;
    for (let i = 0; i < 6; i++) {
      g.strokeStyle = `rgba(255,95,165,${1 - i * 0.15})`;
      g.beginPath();
      g.ellipse(W / 2 + i * 12, 300 - i * 16, 170 - i * 27, 170 - i * 27, 0, 0, 7);
      g.stroke();
    }
    g.fillStyle = '#ffe1ec';
    g.textAlign = 'left';
    fit(g, 'NIGHT RUN', W - 52, 130, (n) => `900 ${n}px ${SANS}`);
    g.fillText('NIGHT RUN', 24, 590);
    g.font = `600 27px ${SANS}`;
    g.fillText('Seventeen gates. First one is pink,', 26, 632);
    g.fillText('over the avenue. Beat your time.', 26, 664);
  },
  (g, W, H) => {
    g.fillStyle = '#f0783c';
    g.fillRect(0, 0, W, H);
    g.fillStyle = '#1b0d06';
    g.beginPath();
    g.arc(W * 0.66, 210, 176, 0, 7);
    g.fill();
    g.strokeStyle = '#f0783c';
    g.lineWidth = 9;
    for (const [a, b, r] of [[0, 0, 0], [-190, 0, 176], [190, 0, 176]]) {
      g.beginPath();
      if (r) g.arc(W * 0.66 + a, 210 + b, r, a < 0 ? -0.95 : 2.2, a < 0 ? 0.95 : 4.1);
      else {
        g.moveTo(W * 0.66 - 176, 210);
        g.lineTo(W * 0.66 + 176, 210);
      }
      g.stroke();
    }
    g.fillStyle = '#1b0d06';
    g.textAlign = 'left';
    g.font = `900 96px ${SANS}`;
    g.fillText('OLD', 24, 480);
    g.fillText('TOWN', 24, 564);
    g.fillText('COURT', 24, 648);
  },
  (g, W, H) => {
    g.fillStyle = '#3a1160';
    g.fillRect(0, 0, W, H);
    for (let i = 0; i < 9; i++) {
      const x = 40 + (i % 3) * 172 + (Math.floor(i / 3) % 2) * 30, y = 90 + Math.floor(i / 3) * 104;
      g.fillStyle = ['#ff9a3d', '#ff5f8f', '#ffd257'][i % 3];
      g.beginPath();
      g.ellipse(x + 30, y, 42, 48, 0, 0, 7);
      g.fill();
      g.fillRect(x + 12, y + 46, 36, 10);
    }
    g.fillStyle = '#ffe9c8';
    g.textAlign = 'left';
    fit(g, 'NIGHT MARKET', W - 52, 120, (n) => `900 ${n}px ${SANS}`);
    g.fillText('NIGHT MARKET', 24, 510);
    g.font = `700 44px ${SANS}`;
    g.fillText('Lanterns on at dusk', 26, 570);
    g.font = `500 28px ${SANS}`;
    g.fillText('Under the elevated line, south end', 26, 650);
  },
  (g, W, H) => {
    g.fillStyle = '#efe7d6';
    g.fillRect(0, 0, W, H);
    g.fillStyle = '#c3221a';
    g.fillRect(0, 0, W, 128);
    g.fillStyle = '#efe7d6';
    g.textAlign = 'center';
    fit(g, 'NOTICE', W - 90, 116, (n) => `900 ${n}px ${SANS}`);
    g.fillText('NOTICE', W / 2, 104);
    g.fillStyle = INK;
    fit(g, 'DO NOT CROSS', W - 60, 84, (n) => `900 ${n}px ${SANS}`);
    g.fillText('DO NOT CROSS', W / 2, 228);
    g.fillText('THE WALL', W / 2, 300);
    g.fillStyle = '#c3221a';
    g.font = `900 210px ${SANS}`;
    g.fillText('25', W / 2, 512);
    g.fillStyle = INK;
    g.font = `700 32px ${SANS}`;
    g.fillText('seconds of signal beyond it', W / 2, 566);
    g.font = `500 25px ${SANS}`;
    g.fillText('After that we come and get you.', W / 2, 640);
  },
  (g, W, H) => {
    g.fillStyle = '#143d34';
    g.fillRect(0, 0, W, H);
    g.fillStyle = '#ffd257';
    g.fillRect(0, 330, W, 16);
    for (let i = 0; i < 3; i++) {
      g.fillStyle = '#e9efe6';
      g.fillRect(-40 + i * 206, 190, 194, 118);
      g.fillStyle = '#143d34';
      for (let k = 0; k < 4; k++) g.fillRect(-26 + i * 206 + k * 44, 212, 32, 40);
    }
    g.fillStyle = '#ffd257';
    g.textAlign = 'left';
    fit(g, 'ELEVATED', W - 52, 130, (n) => `900 ${n}px ${SANS}`);
    g.fillText('ELEVATED', 24, 120);
    g.fillStyle = '#e9efe6';
    g.font = `800 60px ${SANS}`;
    g.fillText('No fare.', 26, 456);
    g.fillText('No doors.', 26, 526);
    g.fillText('Hold on.', 26, 596);
  },
  (g, W, H) => {
    g.fillStyle = '#f4f1ea';
    g.fillRect(0, 0, W, H);
    g.fillStyle = INK;
    g.textAlign = 'center';
    fit(g, 'LOST DRONE', W - 60, 110, (n) => `900 ${n}px ${SANS}`);
    g.fillText('LOST DRONE', W / 2, 112);
    g.fillStyle = '#d6cfc0';
    g.fillRect(56, 150, W - 112, 270);
    g.strokeStyle = INK;
    g.lineWidth = 10;
    for (const [x, y] of [[-1, -1], [1, -1], [-1, 1], [1, 1]]) {
      g.beginPath();
      g.moveTo(W / 2, 285);
      g.lineTo(W / 2 + x * 112, 285 + y * 66);
      g.stroke();
      g.beginPath();
      g.ellipse(W / 2 + x * 112, 285 + y * 66, 50, 20, 0, 0, 7);
      g.stroke();
    }
    g.fillStyle = INK;
    g.fillRect(W / 2 - 40, 258, 80, 54);
    g.font = `600 30px ${SANS}`;
    g.fillText('Orange. Carries a parcel.', W / 2, 480);
    g.fillText('Circles above the rooftops.', W / 2, 520);
    g.fillText('Finder keeps the parcel.', W / 2, 560);
    g.lineWidth = 2;
    for (let i = 0; i < 9; i++) {
      g.beginPath();
      g.moveTo(24 + i * 58, 606);
      g.lineTo(24 + i * 58, H);
      g.stroke();
    }
  },
  (g, W, H) => {
    g.fillStyle = '#101820';
    g.fillRect(0, 0, W, H);
    g.strokeStyle = '#ffb454';
    g.lineWidth = 7;
    g.beginPath();
    for (let i = 0; i < 40; i++) {
      const u = i / 39;
      g[i ? 'lineTo' : 'moveTo'](24 + u * (W - 48), 250 + Math.sin(u * 38) * 92 * Math.sin(u * 3.14));
    }
    g.stroke();
    g.fillStyle = '#ffb454';
    g.textAlign = 'left';
    fit(g, 'SIGNAL', W - 52, 190, (n) => `900 ${n}px ${SANS}`);
    g.fillText('SIGNAL', 22, 500);
    fit(g, 'SHARDS', W - 52, 190, (n) => `900 ${n}px ${SANS}`);
    g.fillText('SHARDS', 22, 620);
    g.font = `600 26px ${SANS}`;
    g.fillText('Twelve in the city. Each says one thing.', 26, 664);
  },
];

/** Everything pasted to the walls, on one sheet of 4 by 4. */
export function posters(big) {
  const W = 512, H = 692;
  const k = big ? 1 : 0.5;
  const [el, g] = board(W * 4 * k, H * 4 * k);
  g.scale(k, k);
  const cell = (i, draw) => {
    g.save();
    g.translate((i % 4) * W, Math.floor(i / 4) * H);
    g.beginPath();
    g.rect(0, 0, W, H);
    g.clip();
    draw();
    wear(g, W, H, i + 5);
    g.restore();
  };
  POSTED.forEach((p, i) => cell(i, () => poster(g, p, i, W, H)));
  FLYERS.forEach((f, i) => cell(i + 6, () => f(g, W, H)));
  return texture(el);
}

export const SLIDES = [3, 4];

/** Adverts for the big screens. Nothing here that content.js does not say. */
export function adverts(big) {
  const W = 512, H = 288;
  const k = big ? 1 : 0.5;
  const [el, g] = board(W * 3 * k, H * 4 * k);
  g.scale(k, k);
  const cell = (i, a, b, draw) => {
    g.save();
    g.translate((i % 3) * W, Math.floor(i / 3) * H);
    g.beginPath();
    g.rect(0, 0, W, H);
    g.clip();
    const f = g.createLinearGradient(0, 0, W, H);
    f.addColorStop(0, a);
    f.addColorStop(1, b);
    g.fillStyle = f;
    g.fillRect(0, 0, W, H);
    g.textAlign = 'left';
    draw();
    g.restore();
  };
  const hues = [['#ff3d5e', '#5a0d3c'], ['#ffa62e', '#a02c10'], ['#8a4bff', '#2a0e6a'], ['#ff6a3d', '#6a1030'], ['#e8dcc4', '#b0906a'], ['#e0207a', '#3a0a50']];
  POSTED.forEach((p, i) => cell(i, ...hues[i], () => {
    g.save();
    g.translate(W - 104, 104);
    g.strokeStyle = g.fillStyle = i === 4 ? '#2a1a10' : 'rgba(255,255,255,.9)';
    g.lineWidth = 11;
    g.lineJoin = g.lineCap = 'round';
    MARKS[p.id](g, 64);
    g.restore();
    g.fillStyle = i === 4 ? '#1c120a' : '#fff';
    fit(g, p.metric, 290, 130, (n) => `900 ${n}px ${SANS}`);
    g.fillText(p.metric, 22, 124);
    fit(g, p.metricLabel, 300, 26, (n) => `700 ${n}px ${SANS}`);
    g.fillText(p.metricLabel, 26, 162);
    fit(g, p.name, W - 48, 84, (n) => `900 ${n}px ${SANS}`);
    g.fillText(p.name, 22, 262);
  }));
  const words = (i, a, b, ink, lines) => cell(i, a, b, () => {
    g.fillStyle = ink;
    let y = 0;
    for (const l of lines) {
      const n = fit(g, l, W - 44, lines.length > 1 ? 230 / lines.length : 170, (m) => `900 ${m}px ${SANS}`);
      y += Math.max(n, H / (lines.length + 0.6)) * 0.98;
      g.fillText(l, 20, Math.min(H - 18, y));
    }
  });
  words(6, '#ffd257', '#ff7a2e', '#1c0c04', IDENTITY.name.split(' '));
  words(7, '#e8203a', '#7a0a30', '#ffe9d8', IDENTITY.status.split(' to ').map((t, i) => (i ? `to ${t}` : t)));
  words(8, '#5a2ad0', '#160838', '#ffd9f0', ['Backend', 'Cloud', 'AI / ML', 'Security']);
  words(9, '#1a0a14', '#4a0c3a', '#ff6fa8', ['Arcade', 'six cartridges']);
  words(10, '#efe7d6', '#c8b890', '#1a120a', ['Field log', 'out now']);
  words(11, '#ff5a2e', '#c0143c', '#fff3e0', ['Look up']);
  return texture(el, false);
}

/** 6x1 strip of newspaper front pages for the newsstand. */
export function frontPages(big) {
  const W = big ? 330 : 220;
  const H = Math.round(W * 1.48);
  const [el, g] = board(W * 6, H);
  const k = W / 330;
  FIELD_LOG.forEach((f, i) => {
    g.save();
    g.translate(i * W, 0);
    g.scale(k, k);
    paper(g, 0, 0, 330, H / k, '#d9d2c2', i + 11);
    g.fillStyle = INK;
    g.textAlign = 'center';
    g.font = `800 15px ${SANS}`;
    g.fillText(`FIELD LOG  ${f.year}`, 165, 34);
    g.fillRect(18, 44, 294, 3);
    let y = 92;
    for (const word of f.name.toUpperCase().split(' ')) {
      const s = fit(g, word, 292, 54, (n) => `900 ${n}px ${SANS}`);
      g.fillText(word, 165, y);
      y += s * 0.98;
    }
    g.fillRect(18, y - 26, 294, 2);
    g.font = `700 17px ${SANS}`;
    g.fillStyle = '#8a1f14';
    g.fillText(f.result, 165, y);
    g.fillStyle = INK;
    g.textAlign = 'left';
    g.font = `500 14.5px ${SANS}`;
    wrap(g, f.body, 22, y + 32, 286, 21, Math.floor((H / k - y - 44) / 21));
    g.restore();
  });
  return texture(el);
}

/** 3x2 atlas of cartridge labels. */
export function cartridgeLabels() {
  const W = 340, H = 320;
  const [el, g] = board(W * 3, H * 2);
  const hues = [['#ff3d78', '#5a0d3c'], ['#ff9a2e', '#5c1f0d'], ['#a45bff', '#241057'], ['#ff5140', '#4d0b1c'], ['#ffc24a', '#5b2a08'], ['#6f7dff', '#141a5a']];
  SKILLS.forEach((s, i) => {
    g.save();
    g.translate((i % 3) * W, Math.floor(i / 3) * H);
    const [a, b] = hues[i];
    const f = g.createLinearGradient(0, 0, 0, H);
    f.addColorStop(0, a);
    f.addColorStop(1, b);
    g.fillStyle = f;
    g.fillRect(0, 0, W, H);
    g.fillStyle = 'rgba(0,0,0,.20)';
    for (let y = 0; y < H; y += 10) g.fillRect(0, y, W, 4);
    g.fillStyle = 'rgba(255,255,255,.92)';
    g.beginPath();
    g.arc(W / 2, 112, 58, 0, 7);
    g.fill();
    g.fillStyle = b;
    g.textAlign = 'center';
    g.font = `900 74px ${SANS}`;
    g.fillText(String(i + 1), W / 2, 139);
    g.fillStyle = '#fff';
    fit(g, s.name.toUpperCase(), 296, 52, (n) => `900 ${n}px ${SANS}`);
    g.fillText(s.name.toUpperCase(), W / 2, 232);
    fit(g, s.tools.slice(0, 3).join('  '), 300, 21, (n) => `600 ${n}px ${SANS}`);
    g.fillText(s.tools.slice(0, 3).join('  '), W / 2, 274);
    g.restore();
  });
  return texture(el);
}

export function phoneScreen() {
  const [el, g] = board(384, 600);
  g.fillStyle = '#041018';
  g.fillRect(0, 0, 384, 600);
  g.fillStyle = CYAN;
  g.textAlign = 'center';
  g.font = `900 40px ${SANS}`;
  g.fillText('CALL ME', 192, 84);
  g.font = `600 19px ${SANS}`;
  g.fillText(IDENTITY.status, 192, 122);
  LINKS.forEach((l, i) => {
    const y = 176 + i * 128;
    g.strokeStyle = 'rgba(95,230,255,.7)';
    g.lineWidth = 3;
    g.strokeRect(34, y, 316, 100);
    g.font = `800 29px ${SANS}`;
    g.fillText(l.label, 192, y + 44);
    g.font = `500 21px ${SANS}`;
    g.fillText(l.handle, 192, y + 76);
  });
  return texture(el);
}

/** The opening about-me projection. */
export function aboutHologram(big) {
  const [el, g] = board(1200, 900);
  if (!big) {
    el.width = 800;
    el.height = 600;
    g.scale(800 / 1200, 600 / 900);
  }
  g.fillStyle = '#021019';
  g.fillRect(0, 0, 1200, 900);
  g.strokeStyle = 'rgba(95,230,255,.09)';
  g.lineWidth = 1;
  for (let i = 0; i < 1200; i += 40) {
    g.beginPath();
    g.moveTo(i, 0);
    g.lineTo(i, 900);
    g.moveTo(0, i);
    g.lineTo(1200, i);
    g.stroke();
  }
  g.strokeStyle = g.fillStyle = CYAN;
  g.lineWidth = 5;
  for (const [x, y] of [[0, 0], [1, 0], [0, 1], [1, 1]]) {
    const X = 30 + x * 1140, Y = 30 + y * 840, a = x ? -1 : 1, b = y ? -1 : 1;
    g.beginPath();
    g.moveTo(X + a * 90, Y);
    g.lineTo(X, Y);
    g.lineTo(X, Y + b * 90);
    g.stroke();
  }
  g.textAlign = 'left';
  g.fillStyle = '#e9fbff';
  const s = fit(g, IDENTITY.name, 1040, 156, (n) => `900 ${n}px ${SANS}`);
  g.fillText(IDENTITY.name, 78, 90 + s * 0.8);
  g.fillStyle = CYAN;
  g.font = `700 45px ${SANS}`;
  IDENTITY.roles.forEach((r, i) => g.fillText(r, 82, 296 + i * 60));
  g.fillRect(82, 462, 1036, 3);
  g.fillStyle = '#d8f6ff';
  g.font = `500 44px ${SANS}`;
  const y = wrap(g, IDENTITY.tagline, 82, 534, 1020, 60, 4);
  g.font = `600 31px ${SANS}`;
  let x = 82;
  for (const d of IDENTITY.disciplines) {
    const w = g.measureText(d).width + 44;
    g.strokeStyle = 'rgba(95,230,255,.75)';
    g.lineWidth = 3;
    g.strokeRect(x, y + 6, w, 62);
    g.fillStyle = CYAN;
    g.fillText(d, x + 22, y + 48);
    x += w + 20;
  }
  g.font = `600 31px ${SANS}`;
  g.fillText(`${IDENTITY.status}  /  ${IDENTITY.base}`, 82, 816);
  return texture(el);
}
