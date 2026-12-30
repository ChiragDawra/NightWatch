import * as THREE from 'three';
import { G, clamp, damp, smooth } from './runtime.js';
import { useNarrativeStore } from '../store/narrativeStore.js';
import { useGame } from '../store/gameStore.js';

// The authored opening, beats 1-8 of 05_Specifications/00_Overview.md:
// rooftop, orbit, hologram, CRT power-off, backflip, scripted swing, landing,
// building click. Position comes from splines, never from the physics step, so
// it plays the same on every device (ADR-002). Time is explicit, which also
// makes every beat scrubbable from the test harness.

const V = (x, y, z) => new THREE.Vector3(x, y, z);
const ease = (t) => (t < 0.5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2);
const tmp = new THREE.Vector3();
const look = new THREE.Vector3();
const vel = new THREE.Vector3();

const ORBIT = 6.2;
const STAND = 1.15;
const FLIP = 1.25;
const DROP = 1.15;
const SWING = 2.35;
const LAND = 1.0;

export class Cinematic {
  constructor(data) {
    const l = data.pois.roof.ledge;
    this.ledge = V(l[0], l[1], l[2]);
    this.t = 0;
    this.beat = '';
    this.pos = this.ledge.clone();
    this.yaw = Math.PI; // facing north, down the avenue side
    this.eye = V(0, 0, 0);
    this.at = V(0, 0, 0);
    this.fov = 40;
    this.anchor = V(23, 54, -18.5); // corner of the clock tower's second tier

    const L = this.ledge;
    this.flipPath = new THREE.CatmullRomCurve3([L.clone(), L.clone().add(V(0.5, 2.1, -1.5)), L.clone().add(V(1.7, 1.9, -3.9)), L.clone().add(V(3.4, -1.6, -6.4))]);
    const e = this.flipPath.getPoint(1);
    this.dropPath = new THREE.CatmullRomCurve3([e, V(-14.6, 50, 2.6), V(-9.5, 35, 0), V(-5.5, 23, -2.5)]);
    this.swingPath = new THREE.CatmullRomCurve3([V(-5.5, 23, -2.5), V(-1.5, 11.5, -8), V(2.6, 6.6, -14.5), V(6.4, 8.6, -21), V(8.2, 9.4, -24.5), V(8.9, 6, -27.4), V(9, 0, -29)]);
    this.end = V(9, 0, -29);

    // camera: from the character's left, then round the back to the shoulder
    this.eyePath = new THREE.CatmullRomCurve3([
      L.clone().add(V(-3.5, 0.6, 0.8)),
      L.clone().add(V(-3.7, 0.95, 2.0)),
      L.clone().add(V(-2.3, 1.3, 3.4)),
      L.clone().add(V(0.35, 1.38, 3.55)),
    ]);
    // portrait start: hero in front of the tower, moon above
    this.eyeTall = L.clone().add(V(-4.0, 0.55, 3.0));
    this.atTall = L.clone().add(V(-0.17, 0.46, -0.21));
    this.atPath = new THREE.CatmullRomCurve3([
      L.clone().add(V(0.72, 1.32, -1.95)),
      L.clone().add(V(0.75, 0.85, -1.2)),
      L.clone().add(V(0.8, 0.75, -2.2)),
      L.clone().add(V(0.78, 0.72, -3.2)),
    ]);
  }

  setBeat(name) {
    if (this.beat === name) return;
    this.beat = name;
    this.t = 0;
    this.early = false;
    useNarrativeStore.getState().setBeat(name);
    const s = G.audio;
    if (name === 'hologram-appear') {
      s?.play('beep');
      s?.play('holoOn');
      G.hologram.target = 1;
      useGame.setState({ hologram: true });
    }
    if (name === 'hologram-power-off') {
      s?.play('crt');
      G.hologram.target = 0;
      useGame.setState({ hologram: false });
    }
    if (name === 'await-click') {
      G.player.place(this.end.x, 0, this.end.z, Math.PI / 2);
      useGame.setState({ near: 'watch' });
    }
  }

  title() {
    this.pos.copy(this.ledge);
    this.yaw = Math.PI;
    G.hologram.target = 0;
    this.setBeat('rooftop-establishing');
  }

  begin() {
    this.setBeat('orbit-over-shoulder');
  }

  /** Scroll, swipe, Space or tap. One that comes too early is kept. */
  advance() {
    if (this.beat === 'hologram-appear') {
      if (this.t > 0.9) this.setBeat('hologram-power-off');
      else this.early = true;
      return true;
    }
    if (this.beat === 'await-click') {
      if (this.t < 0.4) {
        this.early = true;
        return true;
      }
      this.setBeat('info-reveal');
      G.audio?.play('open');
      useGame.getState().openPanel('watch');
      useGame.setState({ mode: 'play' });
      return true;
    }
    return false;
  }

  skip() {
    G.hologram.target = 0;
    G.hologram.open = 0;
    G.tether.on = 0;
    G.fx.blur = 0;
    useNarrativeStore.getState().setBeat('info-reveal');
    this.beat = 'info-reveal';
    G.player.place(this.end.x, 0, this.end.z, Math.PI / 2);
    G.follow.snap(G.player, -Math.PI / 2 - 0.5);
    useGame.setState({ mode: 'play', hologram: false, near: null });
  }

  /** Portrait screens need the subject further away and centred. */
  portrait(camera) {
    return clamp((1.15 - camera.aspect) / 0.6, 0, 1);
  }

  shoulder(camera, sway = 0) {
    const p = this.portrait(camera);
    this.eye.copy(this.eyePath.getPoint(1));
    this.at.copy(this.atPath.getPoint(1));
    this.eye.x += sway - 0.5 * p;
    this.eye.z += 1.6 * p;
    this.eye.y += 0.35 * p;
    this.at.y += 0.55 * p;
    this.at.x -= 0.62 * p;
  }

  update(dt, camera) {
    this.t += dt;
    if (this.early && this.t > 0.9) this.advance();
    const t = this.t;
    const hero = G.hero;
    const L = this.ledge;
    const time = G.time;
    let clip = 'Sit';
    let cut = false;
    let k = 4;

    switch (this.beat) {
      case 'rooftop-establishing': {
        const p = this.portrait(camera);
        this.eye.copy(this.eyePath.getPoint(0)).lerp(this.eyeTall, p);
        this.at.copy(this.atPath.getPoint(0)).lerp(this.atTall, p);
        this.eye.y += Math.sin(time * 0.35) * 0.05;
        this.eye.z += Math.sin(time * 0.21) * 0.16;
        this.fov = 49 + 8 * p;
        cut = t < 0.1;
        break;
      }
      case 'orbit-over-shoulder': {
        const u = ease(clamp(t / ORBIT, 0, 1));
        const p = this.portrait(camera);
        this.eye.copy(this.eyePath.getPoint(u)).lerp(this.eyeTall, p * (1 - u));
        this.at.copy(this.atPath.getPoint(u)).lerp(this.atTall, p * (1 - u));
        this.eye.x -= 0.5 * p * u;
        this.eye.z += 1.6 * p * u;
        this.eye.y += 0.35 * p * u;
        this.at.y += 0.55 * p * u;
        this.at.x -= 0.62 * p * u;
        this.fov = 49 - 3 * u + 8 * p;
        k = 7;
        // focus rack: soft on arrival, snapping sharp with the beep
        G.fx.blur = smooth(ORBIT - 1.5, ORBIT - 0.4, t);
        if (t > ORBIT) this.setBeat('hologram-appear');
        break;
      }
      case 'hologram-appear':
        G.fx.blur = damp(G.fx.blur, 0, 5, dt);
        this.shoulder(camera, Math.sin(time * 0.4) * 0.05);
        this.fov = 46 + 8 * this.portrait(camera);
        k = 5;
        break;
      case 'hologram-power-off':
        G.fx.blur = damp(G.fx.blur, 0, 6, dt);
        this.shoulder(camera);
        if (t > 0.75) this.setBeat('backflip-dive');
        break;
      case 'backflip-dive': {
        const f = t - STAND, d = f - FLIP;
        if (f < 0) {
          clip = 'StandUp';
          this.pos.copy(L);
          this.eye.set(L.x + 0.9, L.y + 2.0, L.z + 5.2);
          this.at.set(L.x + 0.4, L.y + 1.0, L.z - 1.5);
          this.fov = 52;
          k = 3;
        } else if (d < 0) {
          clip = 'Backflip';
          const u = f / FLIP;
          this.pos.copy(L).lerp(this.flipPath.getPoint(clamp((u - 0.22) / 0.78, 0, 1)), u > 0.22 ? 1 : 0);
          this.eye.set(this.pos.x - 2.0, Math.max(this.pos.y, L.y - 0.4) + 1.9, this.pos.z + 4.7);
          this.at.copy(this.pos).y += 0.9;
          this.fov = 58;
          k = 6;
          if (u > 0.3 && this.flag !== 1) {
            this.flag = 1;
            G.audio?.play('jump');
            G.audio?.play('release');
          }
        } else {
          clip = 'Dive';
          const u = clamp(d / DROP, 0, 1);
          const g = 0.55 * u + 0.45 * u * u;
          this.pos.copy(this.dropPath.getPoint(g));
          this.dropPath.getTangent(Math.min(0.999, g), vel);
          this.yaw = Math.atan2(vel.x, vel.z);
          this.eye.copy(this.pos).addScaledVector(vel, -3.6 - 1.2 * u);
          this.eye.x -= 1.5;
          this.eye.y += 1.0;
          this.at.copy(this.pos).addScaledVector(vel, 5);
          this.fov = 58 + 24 * u;
          G.fx.speed = u;
          k = 7 + 13 * Math.min(1, u * 2.5);
          if (d > DROP) {
            this.flag = 0;
            this.setBeat('first-swing');
          }
        }
        break;
      }
      case 'first-swing': {
        const u = clamp(t / SWING, 0, 1);
        const g = 1 - (1 - u) ** 1.25; // fast at the catch, lighter over the top
        const prev = tmp.copy(this.pos);
        this.pos.copy(this.swingPath.getPoint(g));
        vel.copy(this.pos).sub(prev).divideScalar(Math.max(dt, 1e-3));
        if (vel.lengthSq() > 1) this.yaw = Math.atan2(vel.x, vel.z);
        const roped = g < 0.62;
        if (roped && !G.tether.on) {
          G.tether.on = 1;
          G.tether.fired = 0;
          G.tether.hand = 'R';
          G.tether.to.copy(this.anchor);
          G.audio?.play('fire');
        }
        if (!roped && G.tether.on) {
          G.tether.on = 0;
          G.audio?.play('release');
        }
        clip = g < 0.18 ? 'SwingBack' : g < 0.4 ? 'SwingMid' : roped ? 'SwingFront' : g < 0.86 ? 'Tuck' : 'Fall';
        this.eye.set(this.pos.x - 4.6 - 1.6 * u, Math.max(1.6, this.pos.y + 1.2 - 1.2 * u), this.pos.z + 6.6 - 2 * u);
        this.at.copy(this.pos).y += 1.1;
        this.at.z -= 1.5;
        this.fov = 82 - 18 * u;
        G.fx.speed = 1 - u;
        k = 14 - 6 * u;
        if (t > SWING) {
          this.pos.copy(this.end);
          G.audio?.play('land', 20);
          G.follow.shake = 0.12;
          this.setBeat('await-click');
        }
        break;
      }
      case 'await-click': {
        clip = t < LAND ? 'Land' : 'Idle';
        this.pos.copy(this.end);
        this.yaw += Math.atan2(Math.sin(Math.PI / 2 - this.yaw), Math.cos(Math.PI / 2 - this.yaw)) * (1 - Math.exp(-5 * dt));
        const u = smooth(0.5, 3.2, t);
        this.eye.set(4.3 - 1.8 * u, 1.35 + 0.35 * u, -26.2 + 0.6 * u);
        this.at.set(11 + 9 * u, 1.3 + 9.5 * u, -29.4);
        this.fov = 62 + 8 * u;
        k = 3.2;
        G.fx.speed = 0;
        break;
      }
      default:
    }

    // camera follows its targets through a damper, so beat cuts stay soft
    const f = cut ? 1 : 1 - Math.exp(-k * dt);
    camera.position.lerp(this.eye, f);
    look.lerp(this.at, f);
    if (cut) look.copy(this.at);
    camera.lookAt(look);
    camera.fov = cut ? this.fov : damp(camera.fov, this.fov, k, dt);
    camera.updateProjectionMatrix();

    hero.clip = clip;
    G.player.pos.copy(this.pos);
    G.player.yaw = this.yaw;
    G.player.vel.copy(vel);
  }
}
