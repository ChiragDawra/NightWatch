import * as THREE from 'three';
import { G, angleTo, clamp, damp } from './runtime.js';

const dir = new THREE.Vector3();
const want = new THREE.Vector3();
const eye = new THREE.Vector3();
const right = new THREE.Vector3();

/** Third-person spring camera with wall avoidance and speed-driven framing. */
export class FollowCam {
  constructor() {
    this.yaw = 0;
    this.pitch = 0.12;
    this.dist = 5.4;
    this.arm = 5.4; // after collision
    this.focus = new THREE.Vector3();
    this.fov = 62;
    this.roll = 0;
    this.shake = 0;
    this.side = 0.55; // metres past the shoulder
    this.aim = { point: new THREE.Vector3(), normal: new THREE.Vector3(), roof: false };
    this.aimOk = false;
    this.tick = 0;
  }

  snap(player, yaw = player.yaw + Math.PI) {
    this.yaw = yaw;
    this.pitch = 0.12;
    this.focus.copy(player.pos).setY(player.pos.y + 1.5);
    this.arm = this.dist = 5.4;
  }

  update(dt, camera, player, input, world) {
    const now = performance.now();
    const k = G.reduced ? 0.8 : 1;
    this.yaw -= input.look.x * k;
    this.pitch = clamp(this.pitch + input.look.y * k, -1.05, 1.25);
    input.look.x = input.look.y = 0;

    const air = player.state !== 'ground';
    const h = Math.hypot(player.vel.x, player.vel.z);
    const idle = (now - input.lastLook) / 1000;
    // drift behind the direction of travel once the player stops steering
    if (idle > (G.coarse ? 0.5 : 1.1) && h > 4 && player.state !== 'wall') {
      const heading = Math.atan2(player.vel.x, player.vel.z) + Math.PI;
      const d = angleTo(this.yaw, heading);
      const rate = air ? 1.5 : 0.85;
      if (Math.abs(d) < 2.5 && player.knocked < 0) this.yaw += d * (1 - Math.exp(-rate * dt * clamp(idle - 0.4, 0, 1)));
      if (air) this.pitch = damp(this.pitch, clamp(-player.vel.y * 0.016 + 0.1, -0.22, 0.6), 1.1, dt);
    }

    // in a conversation, come round until both faces are in the picture
    const talk = G.talk;
    if (talk && idle > 0.6) {
      const to = Math.atan2(player.pos.x - talk.x, player.pos.z - talk.z) + 0.5;
      this.yaw += angleTo(this.yaw, to) * (1 - Math.exp(-3 * dt));
      this.pitch = damp(this.pitch, 0.04, 3, dt);
    }

    const sp = clamp((player.speed - 9) / 28, 0, 1);
    const portrait = camera.aspect < 0.8;
    const indoors = Boolean(player.room);
    this.dist = damp(this.dist, (talk ? 2.5 : indoors ? 3.7 : air ? 6.6 : 5) + sp * 1.9 + (player.gliding ? 1.4 : 0) + (portrait ? 1.2 : 0), 2.6, dt);

    // follow tightly in the plane, softly in height so kerbs and steps vanish
    const ty = player.pos.y + 1.5;
    this.focus.x = damp(this.focus.x, player.pos.x, 26, dt);
    this.focus.z = damp(this.focus.z, player.pos.z, 26, dt);
    this.focus.y = damp(this.focus.y, ty, air ? 20 : 11, dt);

    const cp = Math.cos(this.pitch);
    dir.set(Math.sin(this.yaw) * cp, Math.sin(this.pitch), Math.cos(this.yaw) * cp);
    right.set(Math.cos(this.yaw), 0, -Math.sin(this.yaw));
    this.side = damp(this.side, portrait ? 0.15 : talk ? 0.8 : 0.55, 4, dt);
    const shoulder = this.side;
    eye.copy(this.focus).addScaledVector(right, shoulder * 0.6);

    const hit = world.ray(eye, dir, this.dist + 0.4, 'still');
    const free = hit ? Math.max(0.9, hit.t - 0.35) : this.dist;
    this.arm = free < this.arm ? damp(this.arm, free, 30, dt) : damp(this.arm, free, 4, dt);
    want.copy(eye).addScaledVector(dir, this.arm).addScaledVector(right, shoulder * 0.4);
    const floor = world.floor(want.x, want.y + 0.6, want.z, 0.3) + 0.3;
    if (want.y < floor) want.y = floor;

    this.shake = damp(this.shake, 0, 7, dt);
    if (this.shake > 0.002 && !G.reduced) {
      want.x += Math.sin(now * 0.07) * this.shake;
      want.y += Math.sin(now * 0.093) * this.shake;
    }
    camera.position.copy(want);
    eye.copy(this.focus).addScaledVector(right, shoulder);
    // look slightly past the shoulder point, never through the ground
    camera.lookAt(eye.x - dir.x * 4, eye.y - dir.y * 4 + 0.15, eye.z - dir.z * 4);

    // lean into turns while hanging from the line, and out from a wall
    let lean = 0;
    if (player.state === 'swing' && !G.reduced) lean = clamp((player.anchor.x - player.pos.x) * right.x + (player.anchor.z - player.pos.z) * right.z, -16, 16) * -0.0055;
    else if (player.state === 'wall' && player.run && !G.reduced) lean = (player.wall.x * right.x + player.wall.z * right.z) * -0.1;
    this.roll = damp(this.roll, lean, 3, dt);
    camera.rotateZ(this.roll);

    const fov = (portrait ? 74 : 60) + (G.reduced ? 0 : sp * 17 + (player.dashing > 0 ? 7 : 0));
    this.fov = damp(this.fov, fov, 3.5, dt);
    if (Math.abs(camera.fov - this.fov) > 0.01) {
      camera.fov = this.fov;
      camera.updateProjectionMatrix();
    }
    if (++this.tick % 3 === 0) this.target(camera, player, world);
  }

  /** What the reticle is on: a ledge the line can pull to, or a wall. */
  target(camera, player, world) {
    camera.getWorldDirection(dir);
    const hit = world.ray(camera.position, dir, 78, 'b');
    this.aimOk = false;
    if (!hit || player.room) return;
    const p = this.aim.point.copy(camera.position).addScaledVector(dir, hit.t);
    if (p.distanceTo(player.pos) < 7) return;
    this.aim.normal.set(hit.nx, 0, hit.nz);
    const top = hit.box.y1;
    if (hit.ny > 0) {
      this.aim.roof = true;
      this.aim.normal.set(player.pos.x - p.x, 0, player.pos.z - p.z).normalize();
    } else {
      this.aim.roof = top - p.y < 6;
      if (this.aim.roof) p.y = top;
      p.addScaledVector(this.aim.normal, 0.5);
    }
    this.aimOk = true;
  }
}
