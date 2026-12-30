import { useEffect, useRef } from 'react';
import * as THREE from 'three';
import { G } from '../game/runtime.js';
import { useGame } from '../store/gameStore.js';
import { EXHIBITS, FINDS, IDENTITY, PEOPLE, PLACES, PLACE_KEYS, project } from '../content.js';
import { openPlace } from '../scene/Experience.jsx';
import { Panel } from './Panel.jsx';
import { Guide, Minimap, nextPlace } from './Guide.jsx';
import { Touch } from './Touch.jsx';

/** Everything drawn over the canvas once the game has loaded. */
export default function GameUi() {
  const mode = useGame((s) => s.mode);
  const panel = useGame((s) => s.panel);
  const menu = useGame((s) => s.menu);
  const touch = useGame((s) => s.touch);
  const busy = Boolean(panel || menu);
  return (
    <>
      {mode === 'cinematic' && <Intro />}
      {mode === 'play' && (
        <div className="hud" inert={busy ? '' : undefined} data-hidden={busy || undefined}>
          <Markers />
          <Status />
          <Minimap />
          <Signal />
          {!touch && <Reticle />}
          <Prompt />
          <Talk />
          <Coach />
          <RunClock />
          {touch && <Touch />}
        </div>
      )}
      <Toast />
      {panel && <Panel />}
      {menu && <Guide />}
    </>
  );
}

const Key = ({ children }) => <kbd>{children}</kbd>;

function Intro() {
  const near = useGame((s) => s.near);
  const hologram = useGame((s) => s.hologram);
  const touch = useGame((s) => s.touch);
  return (
    <div className="intro">
      <p className="sr" aria-live="polite">
        {hologram ? `${IDENTITY.name}. ${IDENTITY.roles.join(', ')}. ${IDENTITY.tagline}` : ''}
      </p>
      {hologram && (
        <button type="button" className="prompt" onClick={() => G.cinematic.advance()}>
          {touch ? 'Tap to jump' : <><Key>Space</Key> or scroll to jump</>}
        </button>
      )}
      {near && (
        <button type="button" className="prompt" onClick={() => G.cinematic.advance()}>
          {touch ? 'Tap to look up at the tower' : <><Key>E</Key> {PLACES.watch.action}</>}
        </button>
      )}
      <button type="button" className="skip" onClick={() => G.cinematic.skip()}>Skip the intro</button>
    </div>
  );
}

const TOTAL = Object.values(FINDS).reduce((n, f) => n + f.total, 0);

function Status() {
  const visited = useGame((s) => s.visited.length);
  const found = useGame((s) => Object.values(s.finds).reduce((n, f) => n + f.length, 0));
  const muted = useGame((s) => s.muted);
  const setMuted = useGame((s) => s.setMuted);
  return (
    <header className="status">
      <p>
        <b>{visited}</b>/{PLACE_KEYS.length} <em>places</em>
        <span>
          <b>{found}</b>/{TOTAL} <em>finds</em>
        </span>
      </p>
      <div>
        <button type="button" onClick={() => { G.input.free(); useGame.setState({ menu: true }); G.audio?.play('open'); }} id="menu">
          Guide <Key>M</Key>
        </button>
        <button type="button" className="wide" aria-pressed={!muted} onClick={() => { setMuted(!muted); G.audio?.mute(!muted); }}>
          {muted ? 'Sound off' : 'Sound on'}
        </button>
      </div>
    </header>
  );
}

/** Countdown while the player is outside the wall. */
function Signal() {
  const left = useGame((s) => s.signal);
  if (left === null) return null;
  return (
    <p className="signal" data-low={left <= 8 || undefined} role="status">
      <b>{left}</b>
      <span>seconds of signal. Get back over the wall.</span>
    </p>
  );
}

function Reticle() {
  const zip = useGame((s) => s.zip);
  return <div className="reticle" data-on={zip || undefined} aria-hidden="true" />;
}

function Prompt() {
  const near = useGame((s) => s.near);
  const spot = useGame((s) => s.spot);
  const use = useGame((s) => s.use);
  const who = useGame((s) => s.who);
  const talk = useGame((s) => s.talk);
  const touch = useGame((s) => s.touch);
  if (talk || (!near && !use && !spot && who === null)) return null;
  if (who !== null) {
    return (
      <button type="button" className="prompt" onClick={() => G.input.press('interact')} id="use">
        {!touch && <Key>E</Key>} Talk to the {PEOPLE[who].role.toLowerCase()}
      </button>
    );
  }
  if (spot || !near) {
    const what = !spot ? use : spot.startsWith('video:') ? `Watch ${project(spot.slice(6)).name}` : EXHIBITS[spot].use;
    return (
      <button type="button" className="prompt" onClick={() => G.input.press('interact')} id="use">
        {!touch && <Key>E</Key>} {what}
      </button>
    );
  }
  return (
    <button type="button" className="prompt" onClick={() => openPlace(near)} id="interact">
      {!touch && <Key>E</Key>} {PLACES[near].action}
    </button>
  );
}

/** What somebody in the street is saying. The game goes on around it. */
function Talk() {
  const talk = useGame((s) => s.talk);
  const touch = useGame((s) => s.touch);
  if (!talk) return null;
  const { role, lines } = PEOPLE[talk.who];
  const last = talk.line === lines.length - 1;
  return (
    <button type="button" className="talk" data-touch={touch || undefined} onClick={() => G.input.press('interact')} id="talk">
      <b>{role}</b>
      <span aria-live="polite">{lines[talk.line]}</span>
      <small>{touch ? 'Tap' : <Key>E</Key>} {last ? 'Leave it there' : 'Go on'}</small>
    </button>
  );
}

const TIPS = [
  [<><Key>W</Key><Key>A</Key><Key>S</Key><Key>D</Key> to run, mouse to look, <Key>Shift</Key> to sprint</>, 'Left thumb runs. Drag anywhere to look.'],
  [<>Jump, then hold <Key>Space</Key> in the air to swing</>, 'Tap Swing to jump, then hold it in the air.'],
  [<>Let go as you rise. The higher the release, the further you fly</>, 'Let go as you rise to fly further.'],
  [<>Aim at a ledge and press <Key>Q</Key> to pull yourself there. <Key>Space</Key> on arrival launches you</>, 'Aim at a ledge and tap Zip. Swing on arrival launches you.'],
  [<>Click to throw a line at a crate, a car, a lamp. Everything on the street reacts</>, 'Tap a crate, a car, a lamp. Everything on the street reacts.'],
  [<><Key>Shift</Key> in the air dashes. Hold <Key>G</Key> to glide. <Key>C</Key> dives, and hits the ground hard</>, 'Hold Glide to fly further. Dive hits the ground hard.'],
];

function Coach() {
  const coach = useGame((s) => s.coach);
  const touch = useGame((s) => s.touch);
  if (coach === null) return null;
  return <p className="coach" key={coach} aria-live="polite">{TIPS[coach][touch ? 1 : 0]}</p>;
}

function Toast() {
  const toast = useGame((s) => s.toast);
  return (
    <div className="toasts" aria-live="polite">
      {toast && (
        <p key={toast.id}>
          <b>{toast.title}</b>
          {toast.text}
        </p>
      )}
    </div>
  );
}

function RunClock() {
  const run = useGame((s) => s.run);
  const best = useGame((s) => s.best);
  const ref = useRef(null);
  useEffect(() => {
    if (!run) return undefined;
    let id;
    const tick = () => {
      if (ref.current) ref.current.textContent = ((performance.now() - run.start) / 1000).toFixed(1);
      id = requestAnimationFrame(tick);
    };
    tick();
    return () => cancelAnimationFrame(id);
  }, [run]);
  if (!run) return null;
  return (
    <p className="run">
      <b ref={ref}>0.0</b> s
      <span>gate {Math.min(run.index + 1, run.total)} of {run.total}{best ? `, best ${best.toFixed(1)} s` : ''}</span>
    </p>
  );
}

const v = new THREE.Vector3();

/** Landmark labels pinned to the world; the next objective sticks to the edge. */
function Markers() {
  const refs = useRef({});
  const visited = useGame((s) => s.visited);
  const track = useGame((s) => s.track);
  const next = nextPlace({ track, visited });
  // the objective is placed first, so it is never the one that gives way
  const all = ['gate', next, ...PLACE_KEYS.filter((k) => k !== next)].filter(Boolean);

  useEffect(() => {
    let id, map = null, frame = 0;
    const tick = () => {
      id = requestAnimationFrame(tick);
      const cam = G.camera;
      if (!cam || !G.data) return;
      const w = window.innerWidth, h = window.innerHeight;
      const { run, near } = useGame.getState();
      const taken = [];
      if (!(frame++ % 40)) map = document.querySelector('.minimap')?.getBoundingClientRect() ?? null;
      for (const k of all) {
        const el = refs.current[k];
        if (!el) continue;
        let p;
        let y = 5;
        if (k === 'gate') {
          if (!run) {
            el.style.visibility = 'hidden';
            continue;
          }
          p = G.data.rings[run.index % run.total];
          y = 0;
        } else p = G.data.pois[k].beacon;
        const d = Math.hypot(G.player.pos.x - p[0], G.player.pos.y - p[1], G.player.pos.z - p[2]);
        v.set(p[0], p[1] + y, p[2]).project(cam);
        const behind = v.z > 1;
        let x = (v.x * 0.5 + 0.5) * w;
        let yy = (0.5 - v.y * 0.5) * h;
        const sticky = k === 'gate' ? true : k === next && !run;
        if (!sticky && (d > 140 || G.player.room || (PLACES[k].kind === 'building' && d < 16))) {
          el.style.visibility = 'hidden';
          continue;
        }
        const out = behind || x < 60 || x > w - 60 || yy < 128 || yy > h - 120;
        if ((out && !sticky) || near === k || (k !== 'gate' && d < 5)) {
          el.style.visibility = 'hidden';
          continue;
        }
        if (behind) {
          x = w - x;
          yy = h - 120;
          x = x > w / 2 ? w - 60 : 60;
        }
        x = Math.min(w - 60, Math.max(60, x));
        yy = Math.min(h - 120, Math.max(128, yy));
        // keep labels off the map
        if (map && x < map.right + 60 && x > map.left - 60 && yy > map.top && yy < map.bottom + 50) {
          if (!sticky) {
            el.style.visibility = 'hidden';
            continue;
          }
          if (map.left < w / 2) x = map.right + 64;
          else x = map.left - 64;
        }
        // two labels never share a spot
        if (!sticky && taken.some(([tx, ty]) => Math.abs(tx - x) < 104 && Math.abs(ty - yy) < 50)) {
          el.style.visibility = 'hidden';
          continue;
        }
        taken.push([x, yy]);
        el.style.visibility = 'visible';
        el.style.transform = `translate3d(${x.toFixed(1)}px, ${yy.toFixed(1)}px, 0) translate(-50%, -100%)`;
        el.lastChild.textContent = `${Math.round(d)} m`;
      }
    };
    tick();
    return () => cancelAnimationFrame(id);
  }, [next]); // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <div className="markers" aria-hidden="true">
      {all.map((k) => (
        <div key={k} ref={(el) => (refs.current[k] = el)} data-next={k === next || undefined} data-gate={k === 'gate' || undefined} data-done={visited.includes(k) || undefined}>
          <b>{k === 'gate' ? 'Gate' : PLACES[k].label}</b>
          <span />
        </div>
      ))}
    </div>
  );
}

