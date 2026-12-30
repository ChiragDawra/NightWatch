// Drawing kit for everything shown on a screen inside a building. A painter is
//
//   { fps, make(), draw(g, H, t, state) }
//
// and always draws on a surface 1280 units wide and H units high, so the same
// painter fills a wall in the game and a box in a panel. fps 0 draws once.

import { SANS } from '../scene/canvasArt.js';

export const W = 1280;
export const C = {
  ink: '#eaf6fb',
  soft: '#a3c0cf',
  dim: '#557789',
  cyan: '#5fe6ff',
  amber: '#ffb454',
  pink: '#ff6fa8',
  green: '#79f2b0',
  red: '#ff6464',
  night: '#03101b',
  deep: '#020a12',
  line: 'rgba(95,230,255,.20)',
  wash: 'rgba(95,230,255,.09)',
};

export function text(g, s, x, y, size, color = C.ink, weight = 600, align = 'left', max = 0) {
  g.font = `${weight} ${size}px ${SANS}`;
  if (max) {
    let n = size;
    while (g.measureText(s).width > max && (n -= 1) > 10) g.font = `${weight} ${n}px ${SANS}`;
  }
  g.fillStyle = color;
  g.textAlign = align;
  g.fillText(s, x, y);
}

/** Paragraph; returns the baseline after the last line. */
export function para(g, s, x, y, max, size, lh = size * 1.35, color = C.soft, weight = 500, lines = 9) {
  g.font = `${weight} ${size}px ${SANS}`;
  g.fillStyle = color;
  g.textAlign = 'left';
  let row = '';
  let n = 1;
  for (const word of s.split(' ')) {
    const next = row ? `${row} ${word}` : word;
    if (row && g.measureText(next).width > max) {
      if (n++ >= lines) break;
      g.fillText(row, x, y);
      y += lh;
      row = word;
    } else row = next;
  }
  g.fillText(row, x, y);
  return y + lh;
}

export function box(g, x, y, w, h, fill, stroke, lw = 2) {
  if (fill) {
    g.fillStyle = fill;
    g.fillRect(x, y, w, h);
  }
  if (stroke) {
    g.strokeStyle = stroke;
    g.lineWidth = lw;
    g.strokeRect(x, y, w, h);
  }
}

export function line(g, pts, color, lw = 3) {
  g.strokeStyle = color;
  g.lineWidth = lw;
  g.beginPath();
  pts.forEach(([x, y], i) => (i ? g.lineTo(x, y) : g.moveTo(x, y)));
  g.stroke();
}

export function dot(g, x, y, r, color) {
  g.fillStyle = color;
  g.beginPath();
  g.arc(x, y, r, 0, 7);
  g.fill();
}

/** Background and title. */
export function page(g, H, title, live = false, t = 0) {
  const f = g.createLinearGradient(0, 0, 0, H);
  f.addColorStop(0, C.night);
  f.addColorStop(1, C.deep);
  g.fillStyle = f;
  g.fillRect(0, 0, W, H);
  g.textBaseline = 'alphabetic';
  text(g, title, 48, 74, 48, C.ink, 850, 'left', W - 260);
  if (live) {
    g.globalAlpha = 0.55 + 0.45 * Math.sin(t * 5);
    dot(g, W - 128, 58, 9, C.red);
    g.globalAlpha = 1;
    text(g, 'Live', W - 108, 67, 27, C.soft, 700);
  }
  box(g, 48, 98, W - 96, 2, C.line);
}

export const canvas = (w, h) => {
  const el = document.createElement('canvas');
  el.width = w;
  el.height = h;
  return [el, el.getContext('2d', { willReadFrequently: true })];
};

export const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
export const mix = (a, b, k) => a + (b - a) * k;
/** Repeatable random numbers, 0 to 1. */
export const seeded = (a) => () => {
  a = (a + 0x6d2b79f5) | 0;
  let t = Math.imul(a ^ (a >>> 15), 1 | a);
  t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
};
export const pick = (list) => list[Math.floor(Math.random() * list.length)];
