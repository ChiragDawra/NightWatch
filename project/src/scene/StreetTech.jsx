import { useEffect, useMemo } from 'react';
import * as THREE from 'three';
import { useFrame, useThree } from '@react-three/fiber';
import { G, clamp, damp } from '../game/runtime.js';
import { useGame } from '../store/gameStore.js';
import { EXHIBITS, HOLOS, PLACES, PLACE_KEYS, PROJECTS, STOPS } from '../content.js';
import { displayMaterial, hologramMaterial, holoPointMaterial } from '../shaders/materials.js';
import { SANS } from './canvasArt.js';

// The city's working technology: next-bus displays, way-finding totems,
// entrance terminals and the holograms by the project buildings. Everything
// shown is true in the game: buses, distances and directions are read from the
// running world. Only the hologram nearest to the visitor exists at a time.

const NEAR = 48; // a hologram further away than this is not drawn
const OPEN = 13; // walk this close and it takes shape
const INK = '#dff8ff', CYAN = '#5fe6ff', SOFT = '#8fb6c4', AMBER = '#ffb454', GREEN = '#79f2b0';

// ------------------------------------------------------------------ displays
const SHEET = [1024, 1280];
const AREA = { bus: [0, 0, 1024, 348], way: [0, 354, 430, 924], door: [440, 354, 430, 924] };

function put(g, s, x, y, size, color, weight = 650, align = 'left', max = 0) {
  g.font = `${weight} ${size}px ${SANS}`;
  if (max) for (let n = size; g.measureText(s).width > max && n > 12; n--) g.font = `${weight} ${n}px ${SANS}`;
  g.fillStyle = color;
  g.textAlign = align;
  g.fillText(s, x, y);
}

/** One mesh for every display; each quad shows its kind's part of the sheet. */
function panels(list) {
  const pos = [], uv = [], idx = [];
  list.forEach(({ c, n, w, h, area }, i) => {
    const [x, y, W, H] = AREA[area];
    for (const [a, b] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) {
      pos.push(c[0] + (n[2] * a * w) / 2, c[1] + (b * h) / 2, c[2] - (n[0] * a * w) / 2);
      uv.push((x + ((a + 1) / 2) * W) / SHEET[0], 1 - (y + ((1 - b) / 2) * H) / SHEET[1]);
    }
    idx.push(...[0, 1, 2, 0, 2, 3].map((k) => k + i * 4));
  });
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  g.setIndex(idx);
  return g;
}

function ground(g, [x, y, w, h]) {
  g.fillStyle = '#04090e';
  g.fillRect(x, y, w, h);
}

/** Seconds until a bus passes a stop, from where the buses are right now. */
function nextBus([x, , z]) {
  let best = Infinity;
  for (const o of G.traffic?.cars ?? []) {
    if (o.m !== 'Bus') continue;
    const { pts, at, len } = o.round;
    let s = 0, d = 15;
    for (let i = 0; i + 1 < pts.length; i++) {
      const [ax, az] = pts[i], bx = pts[i + 1][0] - ax, bz = pts[i + 1][1] - az;
      const k = clamp(((x - ax) * bx + (z - az) * bz) / (bx * bx + bz * bz || 1), 0, 1);
      const e = Math.hypot(ax + bx * k - x, az + bz * k - z);
      if (e < d) [d, s] = [e, at[i] + (at[i + 1] - at[i]) * k];
    }
    if (d < 15) best = Math.min(best, ((s - o.s + len) % len) / 5.2); // mean speed, red lights included
  }
  return best;
}

function busBoard(g, stop) {
  const [x, y, w, h] = AREA.bus;
  ground(g, AREA.bus);
  const t = nextBus(stop.c);
  const now = new Date();
  put(g, 'Next bus', x + 44, y + 112, 74, SOFT, 600);
  if (t === Infinity) put(g, 'Not on this street', x + 44, y + 262, 112, AMBER, 750, 'left', w - 88);
  else put(g, t < 12 ? 'Now' : t < 60 ? 'Under a minute' : `${Math.round(t / 60)} min`, x + 44, y + 270, 150, AMBER, 780, 'left', w - 88);
  put(g, now.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }), x + w - 44, y + 112, 74, INK, 650, 'right');
  g.fillStyle = 'rgba(255,180,84,.35)';
  g.fillRect(x + 44, y + h - 34, w - 88, 5);
  if (t < 120) {
    g.fillStyle = AMBER;
    g.fillRect(x + 44, y + h - 34, (w - 88) * (1 - t / 120), 5);
  }
}

function arrow(g, x, y, r, turn, color) {
  g.save();
  g.translate(x, y);
  g.rotate(turn);
  g.strokeStyle = color;
  g.lineWidth = r * 0.26;
  g.lineCap = g.lineJoin = 'round';
  g.beginPath();
  g.moveTo(0, r);
  g.lineTo(0, -r);
  g.moveTo(-r * 0.7, -r * 0.25);
  g.lineTo(0, -r);
  g.lineTo(r * 0.7, -r * 0.25);
  g.stroke();
  g.restore();
}

/** Way-finding totem: the nearest places, pointing the way as one faces it. */
function wayBoard(g, o) {
  const [x, y, w] = AREA.way;
  ground(g, AREA.way);
  put(g, STOPS[o.at.slice(3)], x + 34, y + 84, 58, INK, 800, 'left', w - 68);
  put(g, 'Trains to every district', x + 34, y + 128, 28, SOFT, 550, 'left', w - 68);
  g.fillStyle = 'rgba(95,230,255,.4)';
  g.fillRect(x + 34, y + 156, w - 68, 3);
  const places = PLACE_KEYS.map((k) => {
    const p = G.data.pois[k].pos, dx = p[0] - o.c[0], dz = p[2] - o.c[2];
    return { k, d: Math.hypot(dx, dz), turn: Math.atan2(dx * o.n[2] - dz * o.n[0], -(dx * o.n[0] + dz * o.n[2])) };
  }).sort((a, b) => a.d - b.d).slice(0, 6);
  const { visited } = useGame.getState();
  places.forEach(({ k, d, turn }, i) => {
    const Y = y + 226 + i * 116;
    arrow(g, x + 66, Y, 26, turn, CYAN);
    put(g, PLACES[k].label, x + 122, Y, 34, INK, 720, 'left', w - 150);
    put(g, visited.includes(k) ? `${Math.round(d)} m, seen` : `${Math.round(d)} m`, x + 122, Y + 38, 27, visited.includes(k) ? GREEN : SOFT, 550);
  });
}

const inside = (k) => (k.startsWith('video:') ? PROJECTS.find((p) => p.id === k.slice(6)).name : EXHIBITS[k]?.title);

/** Terminal beside a guarded door: wakes up when somebody walks up to it. */
function doorBoard(g, o, close) {
  const [x, y, w, h] = AREA.door;
  ground(g, AREA.door);
  const place = PLACES[o.at], cx = x + w / 2;
  put(g, place.label, x + 34, y + 84, 50, INK, 800, 'left', w - 68);
  put(g, 'Visitor entrance', x + 34, y + 126, 28, SOFT, 550);
  g.strokeStyle = close ? GREEN : CYAN;
  g.lineWidth = 8;
  g.beginPath();
  g.arc(cx, y + 322, 108, 0, 7);
  g.stroke();
  if (close) {
    g.lineWidth = 20;
    g.lineCap = g.lineJoin = 'round';
    g.beginPath();
    g.moveTo(cx - 46, y + 324);
    g.lineTo(cx - 12, y + 358);
    g.lineTo(cx + 50, y + 286);
    g.stroke();
  } else {
    // head and shoulders, waiting for a face
    g.fillStyle = 'rgba(95,230,255,.55)';
    g.beginPath();
    g.arc(cx, y + 292, 34, 0, 7);
    g.fill();
    g.beginPath();
    g.arc(cx, y + 398, 62, Math.PI * 1.08, Math.PI * 1.92);
    g.fill();
  }
  put(g, close ? 'Come in' : 'Step closer', cx, y + 498, 50, close ? GREEN : INK, 780, 'center');
  g.fillStyle = 'rgba(95,230,255,.3)';
  g.fillRect(x + 34, y + 540, w - 68, 3);
  put(g, 'Inside', x + 34, y + 594, 30, SOFT, 600);
  place.shows.map(inside).filter(Boolean).slice(0, 4).forEach((s, i) => put(g, s, x + 34, y + 650 + i * 56, 36, INK, 650, 'left', w - 68));
  put(g, 'Door is open', x + 34, y + h - 34, 26, SOFT, 550);
}

// ----------------------------------------------------------------- holograms
const TAU = Math.PI * 2;
/** Points spread evenly over a set of segments, so lines read as lines. */
function along(segs, count) {
  const len = segs.map(([a, b]) => Math.hypot(b[0] - a[0], b[1] - a[1], b[2] - a[2]));
  const total = len.reduce((a, b) => a + b, 0);
  const out = new Float32Array(count * 3);
  let i = 0, before = 0;
  for (let n = 0; n < count; n++) {
    const d = ((n + 0.5) / count) * total;
    while (i < segs.length - 1 && before + len[i] < d) before += len[i++];
    const k = clamp((d - before) / (len[i] || 1), 0, 1), [a, b] = segs[i];
    for (let c = 0; c < 3; c++) out[n * 3 + c] = a[c] + (b[c] - a[c]) * k;
  }
  return out;
}
/** Circle in the plane of two axes, from angle a0 to a1. */
function arc([x, y, z], r, u, v, a0 = 0, a1 = TAU, n = 28) {
  const p = (i) => {
    const a = a0 + ((a1 - a0) * i) / n, c = Math.cos(a) * r, s = Math.sin(a) * r;
    return [x + u[0] * c + v[0] * s, y + u[1] * c + v[1] * s, z + u[2] * c + v[2] * s];
  };
  return Array.from({ length: n }, (_, i) => [p(i), p(i + 1)]);
}
const X = [1, 0, 0], Y = [0, 1, 0], Z = [0, 0, 1];
function crate(x0, y0, z0, x1, y1, z1) {
  const e = [];
  for (const a of [x0, x1]) for (const b of [y0, y1]) e.push([[a, b, z0], [a, b, z1]]);
  for (const a of [x0, x1]) for (const b of [z0, z1]) e.push([[a, y0, b], [a, y1, b]]);
  for (const a of [y0, y1]) for (const b of [z0, z1]) e.push([[x0, a, b], [x1, a, b]]);
  return e;
}

const SHAPES = {
  // a quadcopter inside the corners of a detection box
  drone() {
    const s = crate(-0.13, -0.05, -0.18, 0.13, 0.06, 0.18);
    for (const a of [-1, 1]) for (const b of [-1, 1]) {
      s.push([[a * 0.1, 0.02, b * 0.12], [a * 0.36, 0.05, b * 0.36]]);
      s.push(...arc([a * 0.36, 0.09, b * 0.36], 0.18, X, Z), ...arc([a * 0.36, 0.09, b * 0.36], 0.05, X, Z, 0, TAU, 10));
      s.push([[a * 0.1, -0.05, b * 0.14], [a * 0.15, -0.2, b * 0.14]]);
      for (const c of [-1, 1]) {
        const p = [a * 0.62, c * 0.4, b * 0.62];
        s.push([p, [p[0] - a * 0.18, p[1], p[2]]], [p, [p[0], p[1] - c * 0.18, p[2]]], [p, [p[0], p[1], p[2] - b * 0.18]]);
      }
    }
    return s;
  },
  // two lists of records and the pairs that turn out to be the same business
  match() {
    const s = [];
    const pair = [1, 0, 3, 2, 5, 4];
    for (let i = 0; i < 6; i++) {
      const y = 0.5 - i * 0.2, z = 0.16 * Math.sin(i * 2.1);
      for (const x of [-0.5, 0.5]) s.push(...arc([x, y, z], 0.055, X, Y, 0, TAU, 12), ...arc([x, y, z], 0.055, Z, Y, 0, TAU, 12));
      s.push([[-0.44, y, z], [0.44, 0.5 - pair[i] * 0.2, 0.16 * Math.sin(pair[i] * 2.1)]]);
    }
    return s;
  },
  // four feeds rising into one cloud
  cloud() {
    const s = [];
    for (const z of [-0.12, 0.12]) {
      s.push(...arc([-0.32, 0.18, z], 0.2, X, Y, Math.PI * 0.5, Math.PI * 1.5, 14), ...arc([-0.08, 0.36, z], 0.26, X, Y, Math.PI * 0.12, Math.PI * 0.95, 16));
      s.push(...arc([0.3, 0.22, z], 0.24, X, Y, -Math.PI * 0.5, Math.PI * 0.62, 18), [[-0.32, -0.02, z], [0.3, -0.02, z]]);
    }
    for (let i = 0; i < 4; i++) {
      const x = -0.45 + i * 0.3;
      s.push([[x, -0.55, 0], [x * 0.5, -0.25, 0]], [[x * 0.5, -0.25, 0], [x * 0.5, -0.04, 0]], ...arc([x, -0.6, 0], 0.05, X, Y, 0, TAU, 10));
    }
    return s;
  },
  // skills as steps, and the way up
  steps() {
    const s = [];
    for (let i = 0; i < 5; i++) s.push(...crate(-0.6 + i * 0.25, -0.5, -0.12, -0.42 + i * 0.25, -0.3 + i * 0.19, 0.12));
    s.push([[-0.51, -0.12, 0], [0.49, 0.64, 0]], [[0.49, 0.64, 0], [0.33, 0.62, 0]], [[0.49, 0.64, 0], [0.45, 0.48, 0]]);
    return s;
  },
  // the earth, and what circles it
  globe() {
    const s = [];
    for (const a of [0, 1, 2, 3, 4, 5]) s.push(...arc([0, 0, 0], 0.46, [Math.cos((a * Math.PI) / 6), 0, Math.sin((a * Math.PI) / 6)], Y));
    for (const h of [-0.32, -0.16, 0, 0.16, 0.32]) s.push(...arc([0, h, 0], Math.sqrt(0.46 ** 2 - h * h), X, Z));
    s.push(...arc([0, 0, 0], 0.68, [0.94, 0.34, 0], Z, 0, TAU, 40), ...crate(0.58, 0.18, -0.06, 0.7, 0.28, 0.06));
    s.push([[0.64, 0.23, 0.06], [0.64, 0.23, 0.26]], [[0.64, 0.23, -0.06], [0.64, 0.23, -0.26]]);
    return s;
  },
  medal() {
    const s = [...arc([0, -0.12, 0.03], 0.42, X, Y, 0, TAU, 40), ...arc([0, -0.12, -0.03], 0.42, X, Y, 0, TAU, 40), ...arc([0, -0.12, 0.03], 0.35, X, Y, 0, TAU, 36)];
    const p = (i) => [Math.sin((i * TAU) / 10) * (i % 2 ? 0.11 : 0.27), -0.12 + Math.cos((i * TAU) / 10) * (i % 2 ? 0.11 : 0.27), 0.03];
    for (let i = 0; i < 10; i++) s.push([p(i), p(i + 1)]);
    for (const a of [-1, 1]) s.push([[a * 0.08, 0.3, 0], [a * 0.3, 0.68, 0]], [[a * 0.2, 0.26, 0], [a * 0.44, 0.62, 0]], [[a * 0.3, 0.68, 0], [a * 0.44, 0.62, 0]]);
    return s;
  },
  // over a station: an arrow down the stairs, in a ring
  train() {
    return [...arc([0, 0, 0], 0.4, X, Y, 0, TAU, 40), [[0, 0.22, 0], [0, -0.22, 0]], [[-0.15, -0.06, 0], [0, -0.22, 0]], [[0.15, -0.06, 0], [0, -0.22, 0]]];
  },
};

function label(h) {
  const el = document.createElement('canvas');
  el.width = 1024;
  el.height = 400;
  const g = el.getContext('2d');
  const f = g.createLinearGradient(0, 0, 0, 400);
  f.addColorStop(0, 'rgba(8,46,60,1)');
  f.addColorStop(1, 'rgba(3,16,24,1)');
  g.fillStyle = f;
  g.fillRect(0, 0, 1024, 400);
  g.fillStyle = CYAN;
  g.fillRect(0, 0, 1024, 5);
  put(g, h.name, 48, 92, 56, CYAN, 700, 'left', 930);
  put(g, h.figure, 44, 262, 164, '#f4fdff', 850, 'left', 936);
  put(g, h.note, 48, 344, 50, '#b9dbe6', 560, 'left', 930);
  const t = new THREE.CanvasTexture(el);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 4;
  return t;
}

const FLAT = ['train', 'medal', 'steps', 'cloud', 'match']; // read from the front; the others revolve

export function StreetTech({ data, tier }) {
  const { gl } = useThree();
  const count = tier.name === 'high' ? 1700 : 700;
  const s = useMemo(() => {
    const face = (o, d) => [o.p[0] + Math.sin(o.r) * d, o.p[1] + 1.32, o.p[2] + Math.cos(o.r) * d];
    const boards = [
      ...(data.tech ?? []).map((o) => ({ ...o, area: 'bus' })),
      ...data.props.filter((o) => o.k === 'terminal').map((o) => ({
        c: face(o, 0.1), n: [Math.sin(o.r), 0, Math.cos(o.r)], w: 0.54, h: 1.16, at: o.at, area: o.at.startsWith('st:') ? 'way' : 'door',
      })),
    ];
    const el = document.createElement('canvas');
    [el.width, el.height] = SHEET;
    const map = new THREE.CanvasTexture(el);
    map.colorSpace = THREE.SRGBColorSpace;
    map.anisotropy = 8;
    const mat = displayMaterial(map, 1.27);
    mat.uniforms.uGain.value = 0.95;
    const show = new THREE.Mesh(panels(boards), mat);

    const holos = [
      ...data.props.filter((o) => o.k === 'projector' && HOLOS[o.at]).map((o) => ({ ...HOLOS[o.at], p: o.p, y: 1.32, size: 1, top: 2.5, w: 1.75 })),
      ...data.props.filter((o) => o.k === 'terminal' && o.at.startsWith('st:')).map((o) => ({ name: 'Subway', figure: STOPS[o.at.slice(3)], note: 'Trains to every district', shape: 'train', p: o.p, y: 2.62, size: 0.62, top: 3.18, w: 1.3 })),
    ];
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(count * 3), 3).setUsage(THREE.DynamicDrawUsage));
    geo.setAttribute('aSeed', new THREE.Float32BufferAttribute(Float32Array.from({ length: count * 2 }, () => Math.random()), 2));
    const dots = new THREE.Points(geo, holoPointMaterial());
    const card = new THREE.Mesh(new THREE.PlaneGeometry(1, 0.39), hologramMaterial(null, { gain: 1.05, back: 0.66 }));
    dots.frustumCulled = card.frustumCulled = false;
    dots.renderOrder = 10;
    card.renderOrder = 11;
    dots.visible = card.visible = false;
    return { boards, g: el.getContext('2d'), map, show, holos, dots, card, maps: new Map(), at: null, tick: 0, open: 0, read: 0, turn: 0 };
  }, [data, count]);

  useEffect(() => () => {
    for (const o of [s.show, s.dots, s.card]) {
      o.geometry.dispose();
      o.material.dispose();
    }
    s.map.dispose();
    s.maps.forEach((m) => m.dispose());
  }, [s]);

  useFrame(({ camera }, dt) => {
    const { player } = G;
    if (!player) return;
    const { x, y, z } = player.pos;
    const { mode, panel } = useGame.getState();

    // displays: once a second, and only those somebody could read
    if ((s.tick -= dt) < 0) {
      s.tick = 1;
      let drawn = false;
      for (const area of ['bus', 'way', 'door']) {
        let best = null, d = 34;
        for (const o of s.boards) {
          if (o.area !== area) continue;
          const e = Math.hypot(o.c[0] - x, o.c[2] - z);
          if (e < d) [best, d] = [o, e];
        }
        if (!best && s.done) continue;
        best ||= s.boards.find((o) => o.area === area);
        if (!best) continue;
        if (area === 'bus') busBoard(s.g, best);
        else if (area === 'way') wayBoard(s.g, best);
        else doorBoard(s.g, best, d < 4.5);
        drawn = true;
      }
      s.done = true;
      if (drawn) s.map.needsUpdate = true;
    }

    // the one hologram that is near enough to matter
    let best = null, d = NEAR;
    if (mode === 'play' && !player.room) {
      for (const h of s.holos) {
        const e = Math.hypot(h.p[0] - x, h.p[2] - z);
        if (e < d) [best, d] = [h, e];
      }
    }
    const same = best === s.at;
    const near = same && best && d < OPEN && y < 9 && !panel;
    s.open = damp(s.open, near ? 1 : 0, near ? 2.2 : 3.5, dt);
    s.read = near && s.open > 0.45 ? Math.min(1, s.read + dt * 2.2) : Math.max(0, s.read - dt * 3);
    if (!same && s.open < 0.03 && s.read === 0) {
      s.at = best;
      if (best) {
        s.dots.geometry.attributes.position.array.set(along(SHAPES[best.shape](), count));
        s.dots.geometry.attributes.position.needsUpdate = true;
        if (!s.maps.has(best)) s.maps.set(best, label(best));
        s.card.material.uniforms.uMap.value = s.maps.get(best);
      }
    }
    const h = s.at;
    s.dots.visible = Boolean(h);
    s.card.visible = Boolean(h) && s.read > 0.002;
    if (!h) return;
    const u = s.dots.material.uniforms;
    s.turn += dt * 0.42;
    s.dots.position.set(h.p[0], h.p[1] + h.y, h.p[2]);
    const facing = Math.atan2(camera.position.x - h.p[0], camera.position.z - h.p[2]);
    s.dots.rotation.y = FLAT.includes(h.shape) ? facing + Math.sin(s.turn) * 0.38 : s.turn;
    s.dots.scale.setScalar(h.size);
    u.uOpen.value = s.open;
    u.uDrop.value = (h.shape === 'train' ? 0.5 : h.y - 0.13) / h.size;
    u.uPx.value = (gl.domElement.height * camera.projectionMatrix.elements[5]) / 2;
    s.card.material.uniforms.uOpen.value = s.read;
    s.card.position.set(h.p[0], h.p[1] + h.top + Math.sin(G.time * 1.1) * 0.015, h.p[2]);
    s.card.rotation.y = facing;
    s.card.scale.setScalar(h.w);
  });

  return (
    <>
      <primitive object={s.show} />
      <primitive object={s.dots} />
      <primitive object={s.card} />
    </>
  );
}
