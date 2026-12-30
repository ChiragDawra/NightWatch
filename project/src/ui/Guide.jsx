import { useEffect, useRef, useState } from 'react';
import { G } from '../game/runtime.js';
import { useGame } from '../store/gameStore.js';
import { CERTIFICATES, FINDS, LINKS, PLACES, PLACE_KEYS, SHARDS, TEXT_SITE } from '../content.js';
import { travel } from '../scene/Experience.jsx';
import { trap } from './Panel.jsx';

const CONTROLS = [
  ['Run', 'W A S D', 'Left thumb'],
  ['Look', 'Mouse', 'Drag'],
  ['Jump, then swing', 'Space, hold in the air', 'Swing'],
  ['Sprint, dash in the air', 'Shift', 'Push the stick past its edge'],
  ['Pull harder on the line', 'Shift while swinging', 'Push the stick past its edge'],
  ['Zip to a ledge', 'Q or right click', 'Zip'],
  ['Launch off that ledge', 'Space on arrival', 'Swing on arrival'],
  ['Throw a line at something', 'Click or F', 'Tap it'],
  ['Glide', 'G, hold in the air', 'Glide'],
  ['Dive, slam the ground', 'C', 'Dive'],
  ['Climb', 'Walk straight at a wall', 'Push straight at a wall'],
  ['Run up a wall', 'Shift while climbing', 'Push the stick past its edge'],
  ['Run along a wall', 'Jump at it from the side', 'Jump at it from the side'],
  ['Read, use', 'E', 'Tap the prompt'],
  ['Back to the street', 'R', 'Go there, on the map'],
];

export const SKY = { rain: 'Rain', clear: 'Clear', storm: 'Storm' };

/** Where the visitor should head next: their pin, or the next unseen place. */
export const nextPlace = ({ track, visited }) => track || PLACE_KEYS.find((k) => !visited.includes(k)) || null;

let sheet = null;
const PX = 3; // map pixels per metre

/** The city from above, drawn once from the same boxes the player collides with. */
function plan() {
  if (sheet) return sheet;
  const { half, wall, colliders } = G.data;
  const S = half * 2 * PX;
  sheet = document.createElement('canvas');
  sheet.width = sheet.height = S;
  const g = sheet.getContext('2d');
  const at = (n) => (n + half) * PX;
  g.fillStyle = '#04101a';
  g.fillRect(0, 0, S, S);
  // past the wall
  g.strokeStyle = 'rgba(169,195,212,.13)';
  g.lineWidth = 2;
  for (let i = -S; i < S; i += 16) {
    g.beginPath();
    g.moveTo(i, 0);
    g.lineTo(i + S, S);
    g.stroke();
  }
  g.fillStyle = '#0a1c29';
  g.fillRect(at(-wall), at(-wall), wall * 2 * PX, wall * 2 * PX);
  const blocks = colliders.filter((b) => b[6] === 'b' && b[4] > 3 && Math.abs(b[0]) < wall - 1 && Math.abs(b[2]) < wall - 1).sort((a, b) => a[4] - b[4]);
  for (const [x0, , z0, x1, y1, z1] of blocks) {
    const h = Math.min(1, y1 / 95);
    g.fillStyle = `rgb(${26 + h * 74},${58 + h * 102},${76 + h * 104})`;
    g.fillRect(at(x0), at(z0), (x1 - x0) * PX, (z1 - z0) * PX);
  }
  g.strokeStyle = '#a9c3d4';
  g.lineWidth = 5;
  g.setLineDash([14, 9]);
  g.beginPath();
  g.moveTo(at(-121), 0);
  g.lineTo(at(-121), S);
  g.stroke();
  g.setLineDash([]);
  g.strokeStyle = '#5fe6ff';
  g.lineWidth = 4;
  g.strokeRect(at(-wall), at(-wall), wall * 2 * PX, wall * 2 * PX);
  return sheet;
}

/** Round map that turns with the camera. The next place sticks to its rim. */
export function Minimap() {
  const ref = useRef(null);
  const sector = useGame((s) => s.sector);
  const sky = useGame((s) => s.sky);
  useEffect(() => {
    const el = ref.current;
    const g = el.getContext('2d');
    const css = el.clientWidth;
    const k = Math.min(2, window.devicePixelRatio || 1);
    el.width = el.height = css * k;
    const R = css / 2;
    let id, last = 0;
    const tick = (now) => {
      id = requestAnimationFrame(tick);
      if (now - last < 32 || !G.player || !G.data) return;
      last = now;
      const { pos, yaw } = G.player;
      const st = useGame.getState();
      const a = G.follow.yaw + Math.PI;
      const ca = Math.cos(a), sa = Math.sin(a);
      const zoom = (R / 62) * (pos.y > 24 ? 0.72 : 1); // metres to css pixels
      g.setTransform(k, 0, 0, k, 0, 0);
      g.clearRect(0, 0, css, css);
      g.save();
      g.beginPath();
      g.arc(R, R, R - 1, 0, 7);
      g.clip();
      g.fillStyle = '#04101a';
      g.fillRect(0, 0, css, css);
      g.translate(R, R);
      g.rotate(a);
      g.scale(zoom / PX, zoom / PX);
      g.drawImage(plan(), -(pos.x + G.data.half) * PX, -(pos.z + G.data.half) * PX);
      g.restore();

      const dot = (x, z, color, size, stick) => {
        const dx = (x - pos.x) * zoom, dz = (z - pos.z) * zoom;
        let X = dx * ca - dz * sa, Y = dx * sa + dz * ca;
        const l = Math.hypot(X, Y), lim = R - 9;
        if (l > lim) {
          if (!stick) return;
          X *= lim / l;
          Y *= lim / l;
        }
        g.save();
        g.translate(R + X, R + Y);
        g.rotate(Math.PI / 4);
        g.fillStyle = color;
        g.strokeStyle = '#02080e';
        g.lineWidth = 2;
        g.fillRect(-size, -size, size * 2, size * 2);
        g.strokeRect(-size, -size, size * 2, size * 2);
        g.restore();
      };
      G.data.shards.forEach(([x, , z], i) => !st.finds.shards.includes(i) && dot(x, z, '#ffb454', 2.6));
      for (const { box } of G.traffic?.train.cars ?? []) dot((box.x0 + box.x1) / 2, (box.z0 + box.z1) / 2, '#eaf6fb', 3);
      const next = nextPlace(st);
      for (const key of PLACE_KEYS) if (key !== next) dot(G.data.pois[key].pos[0], G.data.pois[key].pos[2], st.visited.includes(key) ? '#54788a' : '#5fe6ff', 3.4);
      if (st.run) dot(G.data.rings[st.run.index % st.run.total][0], G.data.rings[st.run.index % st.run.total][2], '#ff6fa8', 5, true);
      else if (next) dot(G.data.pois[next].pos[0], G.data.pois[next].pos[2], '#5fe6ff', 5.4, true);

      // the player, always in the middle
      g.save();
      g.translate(R, R);
      g.rotate(Math.PI - yaw + a);
      g.fillStyle = '#eaf6fb';
      g.strokeStyle = '#02080e';
      g.lineWidth = 2;
      g.beginPath();
      g.moveTo(0, -8);
      g.lineTo(6, 7);
      g.lineTo(0, 3.6);
      g.lineTo(-6, 7);
      g.closePath();
      g.stroke();
      g.fill();
      g.restore();
      // north
      g.fillStyle = '#eaf6fb';
      g.font = '800 12px Inter, sans-serif';
      g.textAlign = 'center';
      g.textBaseline = 'middle';
      g.fillText('N', R + sa * (R - 10), R - ca * (R - 10));
    };
    id = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(id);
  }, []);
  const name = G.data?.sectors.find((s) => s.id === sector)?.name;
  return (
    <div className="minimap" aria-hidden="true">
      <canvas ref={ref} />
      <p>
        <b>{name}</b> {SKY[sky]}
      </p>
    </div>
  );
}

const pct = (n) => `${((n + G.data.half) / (G.data.half * 2)) * 100}%`;

/** Where pins sit on the map: at their place, or just beside it so that each can be tapped. */
let spots;
const pins = () => {
  if (spots) return spots;
  const at = PLACE_KEYS.map((k) => [G.data.pois[k].pos[0], G.data.pois[k].pos[2]]);
  const apart = 35;
  for (let n = 0; n < 12; n++) {
    at.forEach((a, i) => at.slice(i + 1).forEach((b) => {
      const dx = b[0] - a[0], dz = b[1] - a[1], d = Math.hypot(dx, dz) || 1;
      if (d >= apart) return;
      const push = (apart - d) / 2 / d;
      a[0] -= dx * push; a[1] -= dz * push;
      b[0] += dx * push; b[1] += dz * push;
    }));
  }
  return (spots = Object.fromEntries(PLACE_KEYS.map((k, i) => [k, at[i]])));
};

/** Height on the map nearest to a part of town's middle where no pin covers its name. */
const clear = ([x, z]) => {
  const taken = Object.values(pins());
  return [0, 18, -18, 32, -32, 46].map((d) => z + d).find((y) => !taken.some((p) => Math.abs(p[0] - x) < 52 && Math.abs(p[1] - y) < 15)) ?? z;
};

/** The whole city. Pins are real buttons, so it works from the keyboard. */
function CityMap({ picked, pick }) {
  const s = useGame();
  const ref = useRef(null);
  useEffect(() => {
    const el = ref.current;
    const src = plan();
    el.width = el.height = src.width;
    el.getContext('2d').drawImage(src, 0, 0);
  }, []);
  const next = nextPlace(s);
  const { pos, yaw } = G.player;
  return (
    <div className="map">
      <canvas ref={ref} aria-hidden="true" />
      {G.data.sectors.map((q) => (
        <span key={q.id} className="sector" style={{ left: pct(q.at[0]), top: pct(clear(q.at)) }} aria-hidden="true">{q.name}</span>
      ))}
      {s.finds.shards.map((i) => (
        <i key={i} className="shard" style={{ left: pct(G.data.shards[i][0]), top: pct(G.data.shards[i][2]) }} aria-hidden="true" />
      ))}
      {PLACE_KEYS.map((k) => (
        <button
          key={k}
          type="button"
          className="pin"
          style={{ left: pct(pins()[k][0]), top: pct(pins()[k][1]) }}
          data-done={s.visited.includes(k) || undefined}
          data-next={k === next || undefined}
          aria-pressed={picked === k}
          aria-label={PLACES[k].label}
          onClick={() => { G.audio?.play('tick'); pick(k); }}
        />
      ))}
      <svg className="me" viewBox="-10 -10 20 20" style={{ left: pct(pos.x), top: pct(pos.z), transform: `translate(-50%, -50%) rotate(${180 - (yaw * 180) / Math.PI}deg)` }} aria-hidden="true">
        <path d="M0-9 7 8 0 4-7 8Z" />
      </svg>
    </div>
  );
}

function Places({ picked, pick }) {
  const s = useGame();
  const next = nextPlace(s);
  const { pos } = G.player;
  const pin = (k) => {
    G.audio?.play('tick');
    useGame.setState({ track: s.track === k ? null : k });
  };
  return (
    <ul className="go-list">
      {PLACE_KEYS.map((k) => {
        const p = G.data.pois[k].pos;
        const open = picked === k;
        return (
          <li key={k} data-open={open || undefined} data-done={s.visited.includes(k) || undefined} data-next={k === next || undefined}>
            <button type="button" aria-expanded={open} onClick={() => { G.audio?.play('tick'); pick(open ? null : k); }}>
              <b>{PLACES[k].label}</b>
              <span>{Math.round(Math.hypot(p[0] - pos.x, p[2] - pos.z))} m</span>
            </button>
            {open && (
              <div>
                <p>{PLACES[k].hint}{s.visited.includes(k) ? '. Visited.' : '.'}</p>
                <button type="button" aria-pressed={s.track === k} onClick={() => pin(k)}>{s.track === k ? 'Unpin' : 'Pin it'}</button>
                <button type="button" onClick={() => travel(k)}>Go there</button>
              </div>
            )}
          </li>
        );
      })}
    </ul>
  );
}

function Finds() {
  const s = useGame();
  const facts = { shards: SHARDS, certs: CERTIFICATES };
  return (
    <div className="finds">
      {Object.entries(FINDS).map(([k, f]) => (
        <section key={k}>
          <h3>{f.label} <span>{s.finds[k].length} of {f.total}</span></h3>
          {s.finds[k].length < f.total && <p>{f.hint}</p>}
          {facts[k] && s.finds[k].length > 0 && (
            <ul className="points">{[...s.finds[k]].sort((a, b) => a - b).map((i) => <li key={i}>{facts[k][i]}</li>)}</ul>
          )}
        </section>
      ))}
      <section>
        <h3>Night Run <span>{s.best ? `${s.best.toFixed(2)} s` : 'no time yet'}</span></h3>
        <p>Fly through the pink gate over the avenue to start the clock. {G.data.rings.length} gates, then back to the first.</p>
      </section>
    </div>
  );
}

function Controls() {
  const s = useGame();
  return (
    <div className="controls">
      <dl>
        {CONTROLS.map(([what, keys, touch]) => (
          <div key={what}>
            <dt>{what}</dt>
            <dd>{s.touch ? touch : keys}</dd>
          </div>
        ))}
      </dl>
      <div>
        <h3>Settings</h3>
        <p className="opts">
          <button type="button" aria-pressed={!s.muted} onClick={() => { G.audio?.mute(!s.muted); s.setMuted(!s.muted); }}>{s.muted ? 'Sound off' : 'Sound on'}</button>
          <label>
            Graphics
            <select value={s.quality} onChange={(e) => s.setQuality(e.target.value)} id="quality">
              <option value="auto">Auto</option>
              <option value="high">High</option>
              <option value="low">Low</option>
            </select>
          </label>
          <button type="button" onClick={s.resetProgress}>Reset progress</button>
        </p>
        <p className="links">
          <a href={TEXT_SITE}>Read as text</a>
          {LINKS.map((l) => <a key={l.id} href={l.href} target="_blank" rel="noreferrer">{l.label}</a>)}
        </p>
      </div>
    </div>
  );
}

const TABS = [['map', 'Map'], ['finds', 'Finds'], ['controls', 'Controls']];

/** The visitor's phone: map, progress, controls and settings. */
export function Guide() {
  const s = useGame();
  const ref = useRef(null);
  const [tab, setTab] = useState('map');
  const [picked, pick] = useState(() => nextPlace(useGame.getState()));
  useEffect(() => {
    ref.current?.querySelector('#resume')?.focus({ preventScroll: true });
  }, []);
  const close = () => {
    G.audio?.play('close');
    useGame.setState({ menu: false });
  };
  const sector = G.data.sectors.find((q) => q.id === s.sector)?.name;
  return (
    <section className="guide" ref={ref} role="dialog" aria-modal="true" aria-label="City guide" onKeyDown={(e) => trap(e, ref.current)}>
      <header>
        <div role="tablist" aria-label="City guide">
          {TABS.map(([id, label]) => (
            <button key={id} type="button" role="tab" id={`tab-${id}`} aria-selected={tab === id} aria-controls="guide-body" onClick={() => { G.audio?.play('tick'); setTab(id); }}>{label}</button>
          ))}
        </div>
        <p>{[sector, SKY[s.sky]].filter(Boolean).join(', ')}</p>
        <button type="button" onClick={close} id="resume">Resume <kbd>Esc</kbd></button>
      </header>
      <div id="guide-body" role="tabpanel" aria-labelledby={`tab-${tab}`} className={`body ${tab}`}>
        {tab === 'map' && (
          <>
            <CityMap picked={picked} pick={pick} />
            <Places picked={picked} pick={pick} />
          </>
        )}
        {tab === 'finds' && <Finds />}
        {tab === 'controls' && <Controls />}
      </div>
    </section>
  );
}
