import { Suspense, useEffect, useMemo, useRef, useState } from 'react';
import * as THREE from 'three';
import { Canvas, useFrame, useThree } from '@react-three/fiber';
import { useProgress } from '@react-three/drei';
import { G, U, asset, clamp, damp, pickTier, smooth } from '../game/runtime.js';
import { World } from '../game/world.js';
import { Player } from '../game/player.js';
import { Input } from '../game/input.js';
import { FollowCam } from '../game/camera.js';
import { Cinematic } from '../game/cinematic.js';
import { Sound } from '../game/audio.js';
import { Weather } from '../game/weather.js';
import { useGame } from '../store/gameStore.js';
import { CERTIFICATES, FINDS, LOOKOUTS, PEOPLE, PLACES, PLACE_KEYS, STOPS } from '../content.js';
import { District } from './District.jsx';
import { Hero } from './Hero.jsx';
import { Interiors } from './Interiors.jsx';
import { Landmarks } from './Landmarks.jsx';
import { People } from './People.jsx';
import { Pickups } from './Pickups.jsx';
import { Street } from './Props.jsx';
import { StreetTech } from './StreetTech.jsx';
import { Effects } from './Effects.jsx';

const v = new THREE.Vector3();
const eye = new THREE.Vector3();
const look = new THREE.Vector3();
const quat = new THREE.Quaternion();
const m = new THREE.Matrix4();
const UP = new THREE.Vector3(0, 1, 0);
const COURIER = [
  'Parcel: a hint. The seven vending machines hold certificates. Hit one.',
  'Parcel: a hint. Glide over a steaming vent and it lifts you.',
  'Parcel: a hint. The train on the elevated line can be ridden. Land on its roof.',
];
const TIME_OUT = 25; // seconds the wall allows outside

/** Start from the title screen: a user gesture, so audio may begin. */
export function startGame(skip = false) {
  const s = useGame.getState();
  if (s.mode !== 'title') return;
  if (!G.audio) {
    try {
      G.audio = new Sound();
      G.audio.start(s.muted);
      G.audio.play('bell');
    } catch {
      G.audio = null; // the game is fully playable silent
    }
  }
  if (skip || G.reduced) {
    G.cinematic.skip();
  } else {
    useGame.setState({ mode: 'cinematic' });
    G.cinematic.begin();
  }
}

export function travel(key) {
  const p = G.data?.pois[key];
  if (!p) return;
  if (useGame.getState().mode !== 'play') G.cinematic.skip();
  G.audio?.play('open');
  const yaw = Math.atan2(p.look[0] - p.pos[0], p.look[2] - p.pos[2]);
  G.player.place(p.pos[0], p.pos[1] + 0.05, p.pos[2], yaw);
  G.follow.snap(G.player);
  G.fx.fade = 0;
  G.talk = null;
  useGame.setState({ menu: false, panel: null, near: key, who: null, talk: null });
}

/** Take the subway: the picture goes dark, and you walk up somewhere else. */
export function ride(id) {
  const to = G.data?.stations.find((q) => q.id === id);
  if (!to || G.ride) return;
  G.audio?.play('subway');
  G.ride = { to, left: 1.5 };
  G.talk = null;
  useGame.setState({ panel: null, index: 0, menu: false, near: null, spot: null, who: null, talk: null });
}

function arrive({ id, pos, look: at }) {
  G.player.place(pos[0], pos[1] + 0.05, pos[2], Math.atan2(at[0] - pos[0], at[2] - pos[2]));
  G.follow.snap(G.player);
  G.audio?.play('doors');
  useGame.getState().say(STOPS[id], 'You came up at street level.', 3600);
}

/** Open a place, at one of its exhibits when it has any. */
export function openPlace(key, show = null) {
  const index = Math.max(0, PLACES[key].shows?.indexOf(show) ?? 0);
  G.input.free();
  G.talk = null;
  G.audio?.play(key === 'phone' ? 'phone' : key === 'watch' ? 'bell' : 'open');
  useGame.getState().openPanel(key, index);
}

/** Count a discovery and say so. Returns true the first time. */
function discover(kind, n, title, text) {
  const count = useGame.getState().find(kind, n);
  if (!count) return false;
  const { total } = FINDS[kind];
  G.audio?.play('shard');
  G.fx.flash = 0.12;
  useGame.getState().say(total > 1 ? `${title} ${count} of ${total}` : title, text, 7500);
  return true;
}

/** The display or table an exhibit is on. */
const shown = (room, k) => room?.screens.find((q) => q.k === k) || room?.holos.find((q) => q.k === k);

/** Scenes, panels and conversations get a lens; play stays sharp everywhere. */
const STILL = ['rooftop-establishing', 'orbit-over-shoulder', 'hologram-appear', 'hologram-power-off'];
function lens(dt, camera, subject, aperture) {
  const { fx } = G;
  if (subject) fx.focus = fx.aperture < 0.03 ? camera.position.distanceTo(subject) : damp(fx.focus, camera.position.distanceTo(subject), 6, dt);
  fx.aperture = damp(fx.aperture, aperture, aperture ? 3 : 7, dt);
}

/** Where to stand to see a whole wall display past the columns: straight on if possible, else from the side. */
const stand = new Map();
const from = new THREE.Vector3(), way = new THREE.Vector3();
function clearView(item, d, [x0, , z0, x1, , z1], aspect) {
  const id = `${item.k}${aspect.toFixed(2)}`;
  if (stand.has(id)) return stand.get(id);
  const [nx, , nz] = item.n;
  let best = null, least = Infinity;
  for (const near of [1, 0.86, 0.72, 0.6]) {
    for (const a of [0, 0.14, -0.14, 0.28, -0.28, 0.42, -0.42, 0.56, -0.56]) {
      const c = Math.cos(a), s = Math.sin(a);
      const x = clamp(item.c[0] + (nx * c - nz * s) * d * near, x0 + 0.6, x1 - 0.6), z = clamp(item.c[2] + (nz * c + nx * s) * d * near, z0 + 0.6, z1 - 0.6);
      let hidden = 0;
      for (const t of [-0.5, -0.25, 0, 0.25, 0.5]) {
        from.set(item.c[0] - nz * item.w * t + nx * 0.25, item.c[1], item.c[2] + nx * item.w * t + nz * 0.25);
        way.set(x, item.c[1] + 0.1, z).sub(from);
        const l = way.length();
        if (G.world.ray(from, way.divideScalar(l), l + 0.3, 'still')) hidden++;
      }
      const cost = hidden * 4 + Math.abs(a) * 1.4 + (1 - near) * 5;
      if (cost < least) [best, least] = [[x, z], cost];
    }
  }
  stand.set(id, best);
  return best;
}

/** Camera pose that frames the current panel's subject. */
function panelPose(key, index, camera) {
  const p = G.data.pois[key];
  const room = G.data.inside[key];
  const item = shown(room, PLACES[key].shows?.[index]);
  if (p.sheet) {
    const [x, y, z] = p.sheet;
    eye.set(x + p.n[0] * 3.9, y + 0.15, z + p.n[2] * 3.9);
    look.set(x, y + 0.1, z);
  } else if (item?.n) {
    // back off until the display fits beside the panel, but stay in the room
    const t = Math.tan((camera.fov * Math.PI) / 360);
    const wide = camera.aspect > 1;
    const d = Math.max(item.h / 2 / t / (wide ? 0.72 : 0.42), item.w / 2 / t / camera.aspect / (wide ? 0.475 : 0.9));
    const [x, z] = clearView(item, d, room.room, camera.aspect);
    eye.set(x, item.c[1] + 0.1, z);
    // seen from the side the near half looks bigger: aim between the edges, not at the middle
    from.set(item.c[0] - item.n[2] * item.w * 0.5, item.c[1], item.c[2] + item.n[0] * item.w * 0.5).sub(eye).normalize();
    way.set(item.c[0] + item.n[2] * item.w * 0.5, item.c[1], item.c[2] - item.n[0] * item.w * 0.5).sub(eye).normalize();
    look.copy(from).add(way).normalize().multiplyScalar(d).add(eye);
  } else if (item) {
    const u = room.uses.find((q) => q.k === item.k).p;
    look.set(item.p[0], item.p[1] + 0.35, item.p[2]);
    eye.set(u[0], u[1] + 2.35, u[2]).sub(look).multiplyScalar(1.35).add(look);
  } else if (key === 'arcade') {
    const [x, y, z] = p.slots[index] || p.slots[0];
    eye.set(x - 5.4, y + 0.35, z + 0.6);
    look.set(x, y + 0.1, z);
  } else if (key === 'log') {
    const a = p.slots[0], b = p.slots[4];
    const x = a[0] + ((b[0] - a[0]) * index) / 5;
    eye.set(x, a[1] + 0.05, a[2] + 2.1);
    look.set(x, a[1], a[2]);
  } else if (key === 'phone') {
    eye.set(p.screen[0] - 1.75, p.screen[1] - 0.05, p.screen[2] + 0.25);
    look.set(p.screen[0], p.screen[1] - 0.18, p.screen[2]);
  } else {
    eye.set(-11, 5.5, -4);
    look.set(29, 52, -29);
  }
  m.lookAt(eye, look, UP);
  quat.setFromRotationMatrix(m);
}

function Director({ data }) {
  const { gl, camera, size, setDpr, scene } = useThree();
  const ref = useRef({ frames: 0, last: performance.now(), slow: 0, stepped: 0, view: 0, steps: 0, side: 0, beat: 0, coach: 0, base: new THREE.Vector3(), warm: 0 });

  useMemo(() => {
    G.data = data;
    G.camera = camera;
    G.player = new Player(G.world);
    G.follow = new FollowCam();
    G.weather = new Weather();
    G.cinematic = new Cinematic(data);
    G.cinematic.title();
    gl.info.autoReset = false;
    G.onVend = (i) => discover('certs', i, 'Certificate', CERTIFICATES[i]);
    G.onDrone = (i) => {
      discover('drones', i, 'Courier drone', COURIER[i]);
    };
    G.onHoop = () => {
      G.audio?.play('win');
      if (!discover('hoop', 0, 'Nothing but net', 'You found the court in Old Town.')) useGame.getState().say('Nothing but net');
    };
  }, [data, camera, gl]);

  // ---- input wiring
  useEffect(() => {
    const st = useGame;
    // a click moves the intro on; in play it throws a line (see input.js)
    const click = () => {
      if (st.getState().mode !== 'cinematic') return false;
      G.cinematic.advance();
      return true;
    };
    let touchY = null;
    const input = new Input(gl.domElement, {
      click,
      wheel: (dy) => dy > 4 && st.getState().mode === 'cinematic' && G.cinematic.beat === 'hologram-appear' && G.cinematic.advance(),
      lock: () => {},
      key: (code) => {
        const s = st.getState();
        if (s.mode === 'cinematic') {
          if (code === 'Escape') {
            G.cinematic.skip();
            return true;
          }
          if (['Space', 'Enter', 'ArrowDown', 'KeyE'].includes(code)) return G.cinematic.advance();
          return false;
        }
        if (s.mode !== 'play') return false;
        if (code === 'Tab' || code === 'KeyM') {
          // leave Tab alone while the menu or a panel owns focus
          if (code === 'Tab' && (s.menu || s.panel)) return false;
          if (s.panel) return false;
          input.free();
          G.audio?.play(s.menu ? 'close' : 'open');
          st.setState({ menu: !s.menu });
          return true;
        }
        if (code === 'Escape') {
          if (G.talk) hush();
          else if (s.panel) s.closePanel();
          else if (s.menu) st.setState({ menu: false });
          else {
            input.free();
            st.setState({ menu: true });
          }
          G.audio?.play('close');
          return true;
        }
        if (s.panel && (code === 'ArrowRight' || code === 'ArrowLeft')) {
          st.getState().step?.(code === 'ArrowRight' ? 1 : -1);
          return true;
        }
        return false;
      },
    });
    const ts = (e) => (touchY = e.touches[0]?.clientY ?? null);
    const te = (e) => {
      if (touchY !== null && touchY - (e.changedTouches[0]?.clientY ?? touchY) > 36 && st.getState().mode === 'cinematic') G.cinematic.advance();
    };
    window.addEventListener('touchstart', ts, { passive: true });
    window.addEventListener('touchend', te, { passive: true });
    const hide = () => G.audio?.pause(document.hidden);
    document.addEventListener('visibilitychange', hide);
    G.input = input;
    st.setState({ touch: G.coarse });
    return () => {
      input.dispose();
      window.removeEventListener('touchstart', ts);
      window.removeEventListener('touchend', te);
      document.removeEventListener('visibilitychange', hide);
    };
  }, [gl]);

  // ---- quality
  useEffect(() => {
    const t = G.tier;
    const start = Math.min(window.devicePixelRatio || 1, t.dpr);
    ref.current.dpr = start;
    setDpr(start);
    G.fx.fade = 0;
    gl.compile(scene, camera);
    // the title shows once the blocks around the rooftop have arrived
    const from = performance.now();
    const id = setInterval(() => {
      if (!(G.city?.ready && G.surfaces) && performance.now() - from < 15000) return;
      clearInterval(id);
      if (useGame.getState().mode === 'loading') {
        useGame.setState({ mode: 'title' });
        if (G.params.get('skip') !== null) {
          useGame.setState({ mode: 'title' });
          startGame(true);
        }
      }
    }, 60);
    return () => clearInterval(id);
  }, [gl, scene, camera, setDpr]);

  useFrame((_, raw) => {
    const r = ref.current;
    const dt = Math.min(raw, 0.05);
    const now = performance.now();

    // stats for the last complete frame, across every pass
    r.frames++;
    if (now - r.last >= 1000) {
      const fps = (r.frames * 1000) / (now - r.last);
      Object.assign((window.__nightwatch = window.__nightwatch || {}), { G, U, game: useGame, fps, drawCalls: gl.info.render.calls, triangles: gl.info.render.triangles, ready: true, dpr: r.dpr, tier: G.tier.name });
      if (now - r.last < 3000) adapt(r, fps, setDpr); // longer means the tab was away
      r.frames = 0;
      r.last = now;
    }
    gl.info.reset();

    const s = useGame.getState();
    const { player, input, follow, cinematic, world } = G;
    G.time += dt;
    U.uTime.value = G.time;
    G.fx.fade = damp(G.fx.fade, r.pull || G.ride ? 0 : 1, r.pull ? 9 : G.ride ? 5 : s.mode === 'title' ? 1.1 : 3.5, dt);
    if (G.ride && (G.ride.left -= dt) < 0) {
      arrive(G.ride.to);
      G.ride = null;
    }
    const playing = s.mode === 'play' && !s.panel && !s.menu && !G.ride;
    if (input) {
      input.enabled = playing;
      input.poll(dt);
    }

    // the city moves whether or not anyone is playing; a menu holds it still
    const outside = s.signal !== null;
    G.weather.update(dt, s.mode === 'play' ? 'play' : cinematic.beat === 'rooftop-establishing' ? 'title' : 'dive', outside, s.visited.length === PLACE_KEYS.length);
    if (!s.menu) {
      G.traffic.update(dt, player);
      G.props.update(dt, player, world.movers);
      G.people?.update(dt, player);
    }
    if (r.frames % 6 === 0) {
      G.props.cull(camera.position, G.tier.props);
      G.traffic.cull(camera.position, G.tier.props);
    }

    if (s.mode !== 'play') {
      cinematic.update(dt, camera);
      lens(dt, camera, v.set(player.pos.x, player.pos.y + 1, player.pos.z), STILL.includes(cinematic.beat) ? 0.3 : 0);
      G.audio?.update(dt, G.tether.on ? 24 : G.fx.speed * 24, player.pos.y, G.fx.speed > 0.2);
      r.view = 0;
      return;
    }
    G.hero.clip = null;

    if (playing && input) {
      player.update(dt, input, follow.yaw, follow.aimOk ? follow.aim : null);
      if (input.take('interact')) {
        if (G.talk || s.who !== null) converse(G.talk || G.people.list[s.who]);
        else if (s.spot) openPlace(player.room.key, s.spot);
        else if (s.near) openPlace(s.near);
        else if (r.vend) G.props.hit(r.vend, 5, 0, 1);
      }
      if (input.take('shoot')) shoot(r, player, camera, input);
      if (input.take('reset')) {
        const back = G.data.pois[s.visited.at(-1) || 'watch'].pos;
        player.place(back[0], back[1] + 0.05, back[2]);
        follow.snap(player);
      }
      boundary(dt, r, player, s);
    } else if (s.panel) {
      const room = G.data.inside[s.panel];
      const item = player.room && shown(room, PLACES[s.panel].shows?.[s.index]);
      const at = item?.c || item?.p || G.data.pois[s.panel].look;
      v.set(at[0] - player.pos.x, 0, at[2] - player.pos.z);
      if (player.state === 'ground') {
        player.vel.set(0, 0, 0);
        player.face(v, 6, dt);
      }
    }
    line(player);
    events(player, r, s);

    // a footstep each time the stride plants a foot, a softer one for each hold
    const beat = G.hero.phase < 0.5 ? 0 : 1;
    if (beat !== r.beat) {
      r.beat = beat;
      const wall = player.state === 'wall';
      if (wall || (player.state === 'ground' && player.speed > 0.8)) {
        G.audio?.play('step', wall && !player.run && !player.sprinting ? 0.55 : player.speed > 10 ? 1.3 : player.speed < 3 ? 0.6 : 1);
        if (U.uWet.value > 0.55 && player.state === 'ground' && player.speed > 5) G.burst?.('splash', player.pos.x, player.pos.y + 0.03, player.pos.z, 7);
      }
    }

    if (input) follow.update(playing ? dt : dt, camera, player, input, world);
    G.fx.speed = damp(G.fx.speed, player.state === 'ground' ? 0 : smooth(17, 35, player.speed), 5, dt);
    G.fx.blur = damp(G.fx.blur, s.menu ? 1 : 0, 9, dt);
    G.audio?.update(dt, player.speed, player.pos.y, player.state !== 'ground', player.room);

    const { talk } = G;
    if (talk) lens(dt, camera, v.set(talk.x, player.pos.y + 1.55, talk.z), 0.5);
    else if (!s.panel) lens(dt, camera, null, 0);

    // ---- panel framing: blend from the follow camera, slide subject aside
    r.view = damp(r.view, s.panel ? 1 : 0, s.panel ? 4.2 : 6, dt);
    G.hero.ghost = damp(G.hero.ghost, s.panel && shown(G.data.inside[s.panel], PLACES[s.panel].shows?.[s.index]) ? 1 : 0, 7, dt);
    if (r.view > 0.002) {
      if (s.panel) {
        panelPose(s.panel, s.index, camera);
        const k = r.held === s.panel ? 1 - Math.exp(-5 * dt) : 1;
        r.held = s.panel;
        r.pos = (r.pos || new THREE.Vector3()).lerp(eye, k);
        r.quat = (r.quat || new THREE.Quaternion()).slerp(quat, k);
      }
      const e = smooth(0, 1, r.view);
      camera.position.lerp(r.pos, e);
      camera.quaternion.slerp(r.quat, e);
      if (s.panel) lens(dt, camera, look, 0.5);
      const wide = size.width > 820 && size.width > size.height;
      camera.setViewOffset(size.width, size.height, wide ? size.width * 0.222 * e : 0, wide ? 0 : size.height * 0.24 * e, size.width, size.height);
    } else if (camera.view?.enabled) {
      r.held = null;
      camera.clearViewOffset();
    }

    if (playing) {
      let near = null, spot = null;
      const { room } = player;
      if (player.state === 'ground' && room) {
        let best = 2.5;
        for (const u of room.uses) {
          const d = Math.hypot(player.pos.x - u.p[0], player.pos.z - u.p[2]);
          if (d < best && PLACES[room.key].shows.includes(u.k)) [best, spot] = [d, u.k];
        }
      }
      if (player.state === 'ground' && !spot) {
        for (const k of PLACE_KEYS) {
          const p = G.data.pois[k].pos;
          if (Math.hypot(player.pos.x - p[0], player.pos.z - p[2]) < (k === 'watch' ? 7 : 4.2) && Math.abs(player.pos.y - p[1]) < 1.8) near = k;
        }
      }
      // someone who has something to say, unless the door is closer
      let who = null;
      const heard = player.state === 'ground' && !room && G.people?.listener(player.pos);
      if (heard) {
        const p = near && G.data.pois[near].pos;
        if (!p || heard[1] < Math.hypot(player.pos.x - p[0], player.pos.z - p[2])) {
          who = heard[0].i;
          near = null;
        }
      }
      if (G.talk && Math.hypot(G.talk.x - player.pos.x, G.talk.y - player.pos.y, G.talk.z - player.pos.z) > 4.5) hush();
      if (r.frames % 10 === 0) around(player, r, s);
      if (near !== s.near || spot !== s.spot || who !== s.who) {
        useGame.setState({ near, spot, who });
        if (near || spot || who !== null) G.audio?.play('tick');
      }
      if (follow.aimOk !== s.zip) useGame.setState({ zip: follow.aimOk });
      coach(player, r, s);
    }
  }, -1);

  return null;
}

/** Somebody says the next thing they have to say. */
function converse(o) {
  const { talk } = useGame.getState();
  const line = talk?.who === o.i ? talk.line + 1 : 0;
  if (line >= PEOPLE[o.i].lines.length) return hush();
  G.talk = o;
  G.audio?.play('tick');
  useGame.setState({ talk: { who: o.i, line } });
  if (line === 0) discover('people', o.i, 'Neighbour', '');
}

function hush() {
  G.talk = null;
  useGame.setState({ talk: null });
}

/** Player events to sound, tether, camera and messages. */
function events(player, r, s) {
  for (const [name, value] of player.events) {
    if (name === 'fire') {
      Object.assign(G.tether, { on: 1, fired: 0, hand: player.side > 0 ? 'R' : 'L' });
      G.tether.to.copy(value);
      r.swung = (r.swung || 0) + (player.state === 'swing' ? 1 : 0);
    } else if (name === 'land') {
      if (value > 13) {
        G.follow.shake = clamp(value / 130, 0, 0.28);
        G.people?.fright(player.pos, 5);
      }
      if (value < 3) continue;
    } else if (name === 'slam') {
      const k = clamp((value - 14) / 22, 0.3, 1);
      const { x, y, z } = player.pos;
      G.props.slam(player.pos, 5 + 5 * k, 9 + 13 * k);
      G.people?.fright(player.pos, 7 + 6 * k);
      G.shock?.(x, y, z, 5 + 5 * k);
      G.burst?.('dust', x, y + 0.2, z, 26);
      if (U.uWet.value > 0.5) G.burst?.('splash', x, y + 0.05, z, 40, 2);
      G.follow.shake = 0.3;
    } else if (name === 'knock' || name === 'hit') {
      G.follow.shake = Math.max(G.follow.shake, clamp(value * 0.014, 0.05, 0.3));
    } else if (name === 'dash' || name === 'boost') {
      G.burst?.('line', player.pos.x, player.pos.y + 1, player.pos.z, 14);
    } else if (name === 'zip') r.zipped = true;
    G.audio?.play(name, value?.isVector3 ? 1 : value);
  }
  player.events.length = 0;
  if (player.state !== 'swing' && player.state !== 'zip') G.tether.on = 0;
}

/**
 * A short line shot at whatever the reticle (or the tap) is on: light things
 * come flying in, or go flying off when they are close; heavy things feel it.
 */
function shoot(r, player, camera, input) {
  if (r.cool > G.time || player.state === 'swing' || player.state === 'zip') return;
  r.cool = G.time + 0.3;
  const dir = v;
  if (input.point) dir.set(input.point[0], input.point[1], 0.5).unproject(camera).sub(camera.position).normalize();
  else camera.getWorldDirection(dir);
  const cars = G.traffic.cars.filter((o) => o.far < 50);
  const hit = G.props.aim(camera.position, dir, 52, [...cars, ...G.traffic.drones.filter((o) => o.fall <= 0)]);
  const s = G.shot;
  if (hit) s.to.set(hit.x, hit.y, hit.z);
  else {
    const wall = G.world.ray(camera.position, dir, 46);
    s.to.copy(camera.position).addScaledVector(dir, wall ? wall.t : 34);
    if (s.to.y < 0.05) s.to.addScaledVector(dir, (0.05 - s.to.y) / Math.min(-0.01, dir.y));
  }
  Object.assign(s, { on: 1, fired: 0, target: hit?.o ?? null, hand: s.hand === 'R' ? 'L' : 'R' });
  s.dir.copy(dir);
  if (player.state === 'ground') player.yaw = Math.atan2(s.to.x - player.pos.x, s.to.z - player.pos.z);
  G.audio?.play('shoot');
}

/** The shot line lands a moment after it leaves the hand. */
function line(player) {
  const s = G.shot;
  if (!s.on) return;
  if (s.target && s.fired > 0.08) {
    const o = s.target;
    s.target = null;
    G.burst?.('line', s.to.x, s.to.y, s.to.z, 10);
    if (o.k === 'drone') G.traffic.catch(o, player.pos);
    else G.props.yank(o, player.pos, s.dir);
  }
  if (s.fired > 0.2) s.on = 0;
}

/** Things worth noticing nearby: part of town, vending machines, the train. */
function around(player, r, s) {
  const { x, z } = player.pos;
  let best = null, d = Infinity;
  for (const k of G.data.sectors) {
    const e = Math.hypot(x - k.at[0], z - k.at[1]) - (k.r || 0);
    if (e < d) {
      d = e;
      best = k.id;
    }
  }
  r.vend = G.props.vends.find((o) => Math.hypot(o.x - x, o.z - z) < 2.4 && Math.abs(o.y - player.pos.y) < 1.5) || null;
  const use = r.vend ? (s.finds.certs.includes(r.vend.d.i) ? null : 'Try the vending machine') : null;
  if (best !== s.sector || use !== s.use) useGame.setState({ sector: best, use });
  if (player.state === 'ground' && player.pos.y > 15) {
    G.data.lookouts.forEach((l, i) => {
      if (Math.abs(player.pos.y - l.p[1]) < 2.5 && Math.hypot(x - l.p[0], z - l.p[2]) < 6) discover('roofs', i, ...LOOKOUTS[l.id]);
    });
  }
  if (player.on?.prop?.train && player.state === 'ground') discover('train', 0, 'Fare dodger', 'The elevated line runs the length of Old Town and back.');
}

/**
 * The wall. It can be crossed, and there is something to see on the far side,
 * but the signal only lasts so long out there. The last few metres of the
 * world send you straight back.
 */
function boundary(dt, r, player, s) {
  const { wall, edge } = G.data;
  const far = Math.max(Math.abs(player.pos.x), Math.abs(player.pos.z));
  if (r.pull) {
    // faded out: put the player down on the nearest inside pavement
    if ((r.pull -= dt) > 0) return;
    r.pull = 0;
    const side = Math.abs(player.pos.x) > Math.abs(player.pos.z);
    const at = clamp(side ? player.pos.z : player.pos.x, -160, 160);
    if (side) player.place(Math.sign(player.pos.x) * 168.6, 0.25, at, Math.atan2(-player.pos.x, 0));
    else player.place(at, 0.25, Math.sign(player.pos.z) * 165, Math.atan2(0, -player.pos.z));
    G.follow.snap(player);
    r.left = TIME_OUT;
    useGame.setState({ signal: null });
    s.say('Signal lost', 'NightWatch pulled you back to the street. The wall is there for a reason.', 5200);
    return;
  }
  if (far < wall + 2.6) {
    if (s.signal !== null) useGame.setState({ signal: null });
    r.left = Math.min(TIME_OUT, (r.left ?? TIME_OUT) + dt * 3);
    return;
  }
  if (s.signal === null && !discover('outside', 0, 'Past the wall', `The signal holds for ${TIME_OUT} seconds out here. Look around, then get back.`)) s.say('Outside the wall', 'The signal is fading. Get back over before it drops.', 3600);
  r.left = (r.left ?? TIME_OUT) - dt;
  const left = Math.max(0, Math.ceil(r.left));
  if (left !== s.signal) {
    useGame.setState({ signal: left });
    if (left <= 5) G.audio?.play('tick');
  }
  if (far > edge || r.left <= 0) {
    r.pull = 0.55;
    G.fx.flash = 0.35;
    G.audio?.play('crt');
  }
}

/** Teach each control once, when it first matters. */
function coach(player, r, s) {
  if (r.coach > 5) return;
  const done = [
    () => (r.moved = (r.moved || 0) + (player.state === 'ground' ? player.speed * 0.016 : 0)) > 7 || r.swung > 0,
    () => (r.swung || 0) >= 1,
    () => (r.swung || 0) >= 3 && player.state !== 'swing',
    () => r.zipped || (r.wait = (r.wait || 0) + 1) > 1500,
    () => r.cool > 0 || (r.wait2 = (r.wait2 || 0) + 1) > 900,
    () => player.gliding || player.dashing > 0 || (r.wait3 = (r.wait3 || 0) + 1) > 700,
  ];
  if (done[r.coach]()) r.coach++;
  const next = r.coach > 5 ? null : r.coach;
  if (s.coach !== next) useGame.setState({ coach: next });
}

/** Trade resolution for frame rate; drop a tier only as a last resort. */
function adapt(r, fps, setDpr) {
  if (document.hidden || useGame.getState().mode === 'loading' || G.params.get('quality')) return;
  if (++r.warm < 4) return;
  const t = G.tier;
  const bad = fps < 26; // far off the mark: no small steps
  r.slow = fps < 45 ? r.slow + (bad ? 2.5 : 1) : Math.max(0, r.slow - 0.5);
  r.fast = fps > 57 ? (r.fast || 0) + 1 : 0;
  if (r.slow >= 3 && r.dpr > t.minDpr) {
    r.dpr = bad ? t.minDpr : Math.max(t.minDpr, r.dpr - 0.2);
    r.slow = 0;
    r.cap = r.dpr + 0.01;
    setDpr(r.dpr);
  } else if (r.slow >= 5 && t.name === 'high' && useGame.getState().quality === 'auto') {
    r.slow = 0;
    useGame.setState({ autoLow: true });
  } else if (r.fast > 20 && r.dpr < Math.min(window.devicePixelRatio || 1, t.dpr, r.cap || 9)) {
    r.dpr += 0.1;
    r.fast = 0;
    setDpr(r.dpr);
  }
}

function Progress() {
  const { progress } = useProgress();
  useEffect(() => {
    useGame.setState((s) => ({ progress: Math.max(s.progress, progress) }));
  }, [progress]);
  return null;
}

export default function Experience() {
  const [data, setData] = useState(null);
  const quality = useGame((s) => s.quality);
  const autoLow = useGame((s) => s.autoLow);
  const tier = useMemo(() => (G.tier = pickTier(quality === 'auto' && autoLow ? 'low' : quality)), [quality, autoLow]);

  useEffect(() => {
    let live = true;
    Promise.all([
      fetch(asset('data/district.json')).then((r) => (r.ok ? r.json() : Promise.reject(new Error(`district.json ${r.status}`)))),
      // optional: without it every block is drawn
      fetch(asset('data/visibility.json')).then((r) => (r.ok ? r.json() : null)).catch(() => null),
      // optional: recordings of the projects, see README
      fetch(asset('data/media.json')).then((r) => (r.ok ? r.json() : {})).catch(() => ({})),
      // canvas art needs the real fonts, but never blocks on them for long
      Promise.race([Promise.all(['900 40px Inter', '500 20px Inter'].map((f) => document.fonts?.load(f))), new Promise((r) => setTimeout(r, 2500))]).catch(() => {}),
    ])
      .then(([d, seen, media]) => {
        if (!live) return;
        G.media = media;
        G.world = new World(d);
        setData({ ...d, seen });
      })
      .catch((e) => live && useGame.setState({ error: e.message }));
    return () => {
      live = false;
    };
  }, []);

  return (
    <>
      <Progress />
      <Canvas
        className="stage"
        camera={{ fov: 40, near: 0.15, far: 1300, position: [-27, 65, 11] }}
        gl={{ antialias: false, powerPreference: 'high-performance', stencil: false, preserveDrawingBuffer: G.params.get('capture') !== null }}
        dpr={1}
        flat
        onCreated={({ gl }) => {
          gl.toneMapping = THREE.NoToneMapping;
          gl.domElement.setAttribute('aria-label', 'NightWatch game view');
          gl.domElement.addEventListener('webglcontextlost', (e) => {
            e.preventDefault();
            useGame.setState({ error: 'The graphics context was lost.' });
          });
        }}
      >
        {data && (
          <Suspense fallback={null}>
            <District data={data} tier={tier} />
            <Hero />
            <Landmarks data={data} tier={tier} />
            <Pickups data={data} />
            <Street data={data} tier={tier} />
            <People tier={tier} />
            <StreetTech data={data} tier={tier} />
            <Interiors data={data} tier={tier} />
            <Effects tier={tier} />
            <Director data={data} />
          </Suspense>
        )}
      </Canvas>
    </>
  );
}
