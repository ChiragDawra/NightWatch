import { useEffect, useMemo } from 'react';
import * as THREE from 'three';
import { useFrame, useThree } from '@react-three/fiber';
import { useGLTF } from '@react-three/drei';
import { G, U, asset, clamp, damp, smooth } from '../game/runtime.js';
import { useGame } from '../store/gameStore.js';
import { FLOATING, floating, surface } from '../exhibits/index.js';
import { cityMaterial, displayMaterial, glowMaterial, hologramMaterial, modelMaterial, propGlowMaterial, propMaterial } from '../shaders/materials.js';
import { loader } from './District.jsx';

// The rooms you can walk into. A room is loaded when the camera comes near its
// building, and only the nearest one runs its displays: walls that are being
// looked at are repainted, the rest hold their last picture.

const m = new THREE.Matrix4();
const v = new THREE.Vector3();
const dir = new THREE.Vector3();
const o = new THREE.Object3D();

// colour of the light people stand in, per building
const LIGHT = { watch: [1, 0.76, 0.5], sentinel: [0.7, 0.88, 1.1], exchange: [0.95, 0.92, 0.88], act: [1, 0.8, 0.56], home: [1, 0.76, 0.5], institute: [0.95, 0.93, 0.9], cloud: [0.72, 0.86, 1.05], station: [0.86, 1, 0.92] };
export const roomLight = (key) => LIGHT[key];

/** One screen on a wall, painted by an exhibit or playing a recording. */
class Display {
  constructor(d, tier, gl) {
    this.d = d;
    this.done = false;
    this.due = 0;
    const id = d.k.startsWith('video:') ? d.k.slice(6) : null;
    const film = id && G.media[id]?.video;
    const board = () => {
      const high = tier.name === 'high';
      this.art = surface(d.k, high ? 1024 : 640, d.h / d.w);
      this.map = new THREE.CanvasTexture(this.art.canvas);
      this.map.anisotropy = Math.min(high ? 8 : 2, gl.capabilities.getMaxAnisotropy());
      this.done = false;
    };
    if (film) {
      const el = document.createElement('video');
      Object.assign(el, { src: asset(film), muted: true, loop: true, playsInline: true, preload: 'metadata' });
      el.addEventListener('error', () => {
        if (this.film !== el) return; // put away, not broken
        this.film = null;
        this.map.dispose();
        board();
        this.map.colorSpace = THREE.SRGBColorSpace;
        this.mat.uniforms.uMap.value = this.map;
      });
      this.film = el;
      this.map = new THREE.VideoTexture(el);
      this.done = true;
    } else board();
    this.map.colorSpace = THREE.SRGBColorSpace;
    this.mat = displayMaterial(this.map, d.w);
    this.mat.uniforms.uSize.value.set(d.w, d.h);
    this.mat.uniforms.uGain.value = 0;
    this.mesh = new THREE.Mesh(new THREE.PlaneGeometry(d.w, d.h), this.mat);
    this.at = new THREE.Vector3(...d.c);
    this.n = new THREE.Vector3(...d.n);
    this.mesh.position.copy(this.at).addScaledVector(this.n, 0.012);
    this.mesh.rotation.y = Math.atan2(d.n[0], d.n[2]);
    this.mesh.updateMatrix();
    this.mesh.matrixAutoUpdate = false;
  }

  paint(t) {
    this.art.paint(t);
    this.map.needsUpdate = true;
    this.done = true;
  }

  /** Metres from the camera, or Infinity when it cannot be seen from there. */
  reach(cam) {
    v.copy(cam.position).sub(this.at);
    if (v.dot(this.n) <= 0) return Infinity;
    const d = v.length();
    return d > 4 && v.dot(dir) > 0.2 * d ? Infinity : d;
  }

  dispose() {
    if (this.film) {
      const el = this.film;
      this.film = null;
      el.pause();
      el.removeAttribute('src');
      el.load();
    }
    this.map.dispose();
    this.mat.dispose();
    this.mesh.geometry.dispose();
  }
}

/** The table in the Sentinel lobby: this city, and every drone over it. */
class Airspace {
  constructor(h, data) {
    this.group = new THREE.Group();
    this.group.position.set(...h.p);
    const s = (this.s = (h.r * 1.02) / data.wall);
    const list = data.colliders.filter((c) => c[6] === 'b' && c[4] - c[1] > 3 && Math.hypot((c[0] + c[3]) / 2, (c[2] + c[5]) / 2) * s < h.r * 0.97);
    this.model = new THREE.InstancedMesh(new THREE.BoxGeometry(1, 1, 1), modelMaterial(), list.length);
    list.forEach((c, i) => {
      o.position.set(((c[0] + c[3]) / 2) * s, ((c[1] + c[4]) / 2) * s * 1.25, ((c[2] + c[5]) / 2) * s);
      o.rotation.set(0, 0, 0);
      o.scale.set((c[3] - c[0]) * s, (c[4] - c[1]) * s * 1.25, (c[5] - c[2]) * s);
      o.updateMatrix();
      this.model.setMatrixAt(i, o.matrix);
    });
    this.model.frustumCulled = false;
    this.model.renderOrder = 7;

    const n = G.traffic.drones.length + 1; // the last one is the player
    const attr = (size) => new THREE.BufferAttribute(new Float32Array(n * size), size).setUsage(THREE.DynamicDrawUsage);
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', attr(3));
    geo.setAttribute('aCol', attr(3));
    this.dots = new THREE.Points(geo, new THREE.ShaderMaterial({
      transparent: true,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
      uniforms: { uH: { value: 800 } },
      vertexShader: 'attribute vec3 aCol; uniform float uH; varying vec3 vC; void main(){ vC = aCol; vec4 p = modelViewMatrix * vec4(position, 1.); gl_Position = projectionMatrix * p; gl_PointSize = clamp(uH * .10 / max(-p.z, .2), 3., 60.); }',
      fragmentShader: 'varying vec3 vC; void main(){ float r = length(gl_PointCoord - .5) * 2.; gl_FragColor = vec4(vC * (smoothstep(.36, .24, r) * 2.2 + smoothstep(1., 0., r) * .35), 1.); }',
    }));
    const stalk = new THREE.BufferGeometry();
    stalk.setAttribute('position', new THREE.BufferAttribute(new Float32Array(n * 6), 3).setUsage(THREE.DynamicDrawUsage));
    this.stalks = new THREE.LineSegments(stalk, new THREE.LineBasicMaterial({ color: new THREE.Color(0.8, 0.45, 0.14), transparent: true, opacity: 0.6, blending: THREE.AdditiveBlending, depthWrite: false }));
    for (const x of [this.dots, this.stalks]) {
      x.frustumCulled = false;
      x.renderOrder = 8;
    }
    this.group.add(this.model, this.dots, this.stalks);
  }

  update(gl) {
    const { s } = this;
    const pos = this.dots.geometry.attributes.position, col = this.dots.geometry.attributes.aCol, line = this.stalks.geometry.attributes.position;
    const put = (i, x, y, z, r, g, b) => {
      const X = x * s, Y = Math.max(0, y) * s * 1.25, Z = z * s;
      pos.setXYZ(i, X, Y, Z);
      col.setXYZ(i, r, g, b);
      line.setXYZ(i * 2, X, 0, Z);
      line.setXYZ(i * 2 + 1, X, Y, Z);
    };
    const { drones } = G.traffic;
    drones.forEach((d, i) => (d.fall > 0 ? put(i, d.x, d.y, d.z, 1.6, 0.2, 0.15) : put(i, d.x, d.y, d.z, 1.5, 0.85, 0.25)));
    const k = 0.7 + 0.5 * Math.sin(G.time * 5);
    put(drones.length, G.player.pos.x, G.player.pos.y + 1, G.player.pos.z, 0.3 * k, 1.3 * k, 1.6 * k);
    pos.needsUpdate = col.needsUpdate = line.needsUpdate = true;
    this.dots.material.uniforms.uH.value = gl.domElement.height;
  }

  dispose() {
    for (const x of [this.model, this.dots, this.stalks]) {
      x.geometry.dispose();
      x.material.dispose();
    }
    this.model.dispose();
  }
}

/** A floating card that turns to the visitor and moves on every few seconds. */
class Card {
  constructor(h, seed) {
    this.list = FLOATING[h.k];
    this.canvas = Object.assign(document.createElement('canvas'), { width: 640, height: 480 });
    this.map = new THREE.CanvasTexture(this.canvas);
    this.map.colorSpace = THREE.SRGBColorSpace;
    this.mat = hologramMaterial(this.map, { gain: 1.35, back: 0.55, open: 0 });
    this.group = new THREE.Mesh(new THREE.PlaneGeometry(2 * h.r, 1.5 * h.r), this.mat);
    this.group.renderOrder = 10;
    this.at = new THREE.Vector3(...h.p);
    this.seed = seed;
    this.shown = -1;
  }

  update(_, cam, dt) {
    const t = G.time / 7 + this.seed, n = Math.floor(t), f = t - n;
    if (n !== this.shown) {
      this.shown = n;
      floating(this.canvas.getContext('2d'), this.list[n % this.list.length]);
      this.map.needsUpdate = true;
    }
    // folds up while someone reads the wall behind it
    this.up = damp(this.up ?? 1, useGame.getState().panel ? 0 : 1, 6, dt);
    this.mat.uniforms.uOpen.value = Math.min(smooth(0, 0.1, f), 1 - smooth(0.94, 1, f), this.up);
    this.group.visible = this.up > 0.01;
    this.group.position.copy(this.at).setY(this.at.y + Math.sin(G.time * 1.1 + this.seed * 9) * 0.05);
    const yaw = Math.atan2(cam.position.x - this.at.x, cam.position.z - this.at.z) - this.group.rotation.y;
    this.group.rotation.y += Math.atan2(Math.sin(yaw), Math.cos(yaw)) * (1 - Math.exp(-2.5 * dt));
  }

  dispose() {
    this.map.dispose();
    this.mat.dispose();
    this.group.geometry.dispose();
  }
}

const CARS = 3;
const CYCLE = 36; // seconds from one train to the next
const RUN = 78; // metres of track on either side of the platform
/** The train under the plaza: brakes in, waits, pulls out into the tunnel. */
class Subway {
  constructor(track, nodes) {
    this.track = track;
    this.group = new THREE.Group();
    this.parts = [];
    nodes.SM_Train.traverse((n) => {
      if (!n.isMesh) return;
      const glow = /glow/i.test(n.material.name);
      const mesh = new THREE.InstancedMesh(n.geometry, glow ? propGlowMaterial() : propMaterial({ normals: true, lift: 2.6 }), CARS);
      if (!glow) mesh.material.uniforms.uTint.value.set('#c9ced6');
      mesh.frustumCulled = false;
      this.parts.push(mesh);
      this.group.add(mesh);
    });
    this.boxes = Array.from({ length: CARS }, () => {
      const box = { kind: 'c', prop: { k: 'subway', moving: true }, x0: 0, x1: 0, y0: -99, y1: -99, z0: track.z - 1.45, z1: track.z + 1.45, vx: 0, vz: 0, stamp: 0 };
      G.world.movers.push(box);
      return box;
    });
    this.mid = (track.x0 + track.x1) / 2 + 1;
    this.x = null; // metres from its stop, null while there is no train
    this.group.visible = false;
  }

  clear() {
    this.x = null;
    this.group.visible = false;
    for (const b of this.boxes) b.y0 = b.y1 = -99;
  }

  update(dt) {
    const { track, mid } = this;
    const t = (G.time + 26) % CYCLE;
    const x = t < 6 ? -RUN * (1 - t / 6) ** 2 : t < 17 ? 0 : t < 24 ? RUN * ((t - 17) / 7) ** 2 : null;
    if (x === null) {
      if (this.x !== null) this.clear();
      return;
    }
    if (this.x === null) {
      this.group.visible = true;
      G.audio?.play('subway');
    }
    const vx = this.x === null || dt <= 0 ? 0 : (x - this.x) / dt;
    if (this.x < 0 && x === 0) G.audio?.play('doors');
    this.x = x;
    for (let i = 0; i < CARS; i++) {
      const X = mid + x + (i - (CARS - 1) / 2) * 14.1;
      m.makeTranslation(X, track.y + 0.02 + Math.sin(X * 0.9) * 0.008 * Math.min(1, Math.abs(vx)), track.z);
      this.parts.forEach((p) => p.setMatrixAt(i, m));
      Object.assign(this.boxes[i], { x0: X - 7, x1: X + 7, y0: track.y, y1: track.y + 3.7, vx: Math.abs(vx) > 60 ? 0 : vx });
    }
    this.parts.forEach((p) => (p.instanceMatrix.needsUpdate = true));
    // nobody stays on the rails when it comes in
    const p = G.player.pos;
    if (Math.abs(vx) > 1 && p.y < track.y + 1 && Math.abs(p.z - track.z) < 1.9 && Math.abs(p.x - mid - x) < 24) {
      G.player.place(clamp(p.x, track.x0 + 18, track.x1 - 18), track.y + 1, track.z + 4.4);
      G.fx.flash = 0.4;
      useGame.getState().say('Mind the gap', 'NightWatch put you back on the platform.');
    }
  }

  dispose() {
    G.world.movers = G.world.movers.filter((b) => !this.boxes.includes(b));
    this.parts.forEach((p) => {
      p.material.dispose();
      p.dispose();
    });
  }
}

class Inside {
  constructor(data, tier, gl, nodes) {
    Object.assign(this, { data, tier, gl });
    this.group = new THREE.Group();
    this.near = tier.near * 0.7;
    this.busy = false;
    this.dead = false;
    this.current = null;
    this.displays = [];
    this.holos = [];
    this.rooms = G.world.rooms.map((r, i) => {
      const [x0, , z0, x1, y1, z1] = r.room;
      U.uRooms.value[i].set(x0, z0, x1, z1);
      U.uRoomTop.value[i] = y1;
      U.uRoomOn.value[i] = 0;
      return { key: r.key, r, i, state: 0, on: 0, d: 0, meshes: [] };
    });
    this.station = this.rooms.find((q) => q.r.under);
    this.subway = new Subway(this.station.r.track, nodes);
    this.group.add(this.subway.group);
  }

  fetch(q) {
    q.state = 1;
    this.busy = true;
    loader.loadAsync(asset(`models/inside/${q.key}.glb`)).then((g) => {
      this.busy = false;
      if (this.dead) return;
      g.scene.updateMatrixWorld(true);
      const mats = [cityMaterial(q.r.room[4]), glowMaterial(false)];
      g.scene.traverse((n) => n.isMesh && q.meshes.push(n));
      for (const n of q.meshes) {
        n.material = mats[/Glow/.test(n.name) ? 1 : 0];
        n.matrixAutoUpdate = false;
        n.visible = false;
        this.group.add(n);
      }
      q.state = 2;
    }).catch(() => {
      // the lit glass keeps standing in; try again later
      this.busy = false;
      q.state = 0;
      q.wait = 8;
    });
  }

  /** Hang the displays of one room and take the last one's down. */
  enter(q) {
    if (this.current === q) return;
    this.current = q;
    for (const d of this.displays) {
      this.group.remove(d.mesh);
      d.dispose();
    }
    for (const h of this.holos) {
      this.group.remove(h.group);
      h.dispose();
    }
    this.displays = q ? q.r.screens.map((d) => new Display(d, this.tier, this.gl)) : [];
    this.holos = q ? q.r.holos.map((h, i) => (h.k === 'airspace' ? new Airspace(h, this.data) : new Card(h, i * 0.5))) : [];
    for (const d of this.displays) this.group.add(d.mesh);
    for (const h of this.holos) this.group.add(h.group);
  }

  /** How far the camera is from being able to see into a room. */
  away(q, p) {
    const [x0, y0, z0, x1, y1, z1] = q.r.room;
    if (q.r.under) {
      // only the stairs lead down there
      const [x, , z] = q.r.doors[0].p;
      return p.y < 0 ? 0 : Math.hypot(p.x - x, p.z - z) + Math.max(0, p.y - 6);
    }
    return Math.hypot(Math.max(x0 - p.x, 0, p.x - x1), Math.max(z0 - p.z, 0, p.z - z1), Math.max(0, p.y - y1) * 0.8, Math.max(0, y0 - p.y) * 9);
  }

  update(dt, cam) {
    const p = cam.position;
    const { panel } = useGame.getState();
    let next = null, best = null;
    for (const q of this.rooms) {
      q.d = panel === q.key ? 0 : this.away(q, p);
      if (q.wait > 0) q.wait -= dt;
      if (q.state === 0 && !(q.wait > 0) && q.d < this.near + 22 && (!next || q.d < next.d)) next = q;
      const want = q.state === 2 && q.d < (q.r.under ? 26 : this.near);
      q.on = clamp(q.on + (want ? dt : -dt) * (G.city?.ready ? 1.8 : 99), 0, 1);
      U.uRoomOn.value[q.i] = smooth(0, 1, q.on);
      for (const n of q.meshes) n.visible = q.on > 0;
      if (q.on > 0 && q.d < 24 && (!best || q.d < best.d)) best = q;
    }
    if (next && !this.busy) this.fetch(next);
    // the last room keeps its displays until another one is clearly nearer
    const cur = this.current;
    if (best !== cur && (!best || !cur || best.d < cur.d - 1 || cur.on === 0)) this.enter(best);
    this.play(dt, cam, panel);

    if (this.station.on > 0 && (p.y < 1 || this.station.d < 14)) this.subway.update(dt);
    else if (this.subway.x !== null) this.subway.clear();
  }

  play(dt, cam, panel) {
    cam.getWorldDirection(dir);
    const now = performance.now() / 1000;
    let spent = false; // one canvas a frame, whatever is on the walls
    let live = [];
    for (const d of this.displays) {
      const e = d.reach(cam);
      d.mesh.visible = e < 60;
      const g = d.mat.uniforms.uGain;
      g.value = damp(g.value, d.done ? 1.12 : 0, 5, dt);
      if (d.film) {
        const roll = e < 24 && !panel && !document.hidden;
        if (roll && d.film.paused) d.film.play().catch(() => {});
        else if (!roll && !d.film.paused) d.film.pause();
      } else if (!d.done) {
        if (!spent) d.paint(now);
        spent = true;
      } else if (d.art.fps && e < 26) live.push([e, d]);
    }
    if (!spent && live.length) {
      live = live.sort((a, b) => a[0] - b[0]).slice(0, this.tier.name === 'high' ? 3 : 1);
      const d = live.map((l) => l[1]).filter((q) => now >= q.due).sort((a, b) => a.due - b.due)[0];
      if (d) {
        d.paint(now);
        d.due = now + 1 / d.art.fps;
      }
    }
    for (const h of this.holos) h.update(this.gl, cam, dt);
  }

  dispose() {
    this.dead = true;
    this.enter(null);
    this.subway.dispose();
    for (const q of this.rooms) {
      for (const n of q.meshes) {
        n.geometry.dispose();
        n.material.dispose();
      }
      U.uRoomOn.value[q.i] = 0;
    }
  }
}

export function Interiors({ data, tier }) {
  const { gl } = useThree();
  const { nodes } = useGLTF(asset('models/props.glb'));
  const inside = useMemo(() => (G.inside = new Inside(data, tier, gl, nodes)), [data, tier, gl, nodes]);
  useEffect(() => () => inside.dispose(), [inside]);
  useFrame(({ camera }, dt) => inside.update(Math.min(dt, 0.05), camera));
  return <primitive object={inside.group} />;
}
