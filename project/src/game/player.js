import * as THREE from 'three';
import { G, angleTo, clamp, damp } from './runtime.js';

// Character controller. Fixed 120 Hz steps, a capsule-like cylinder against
// axis-aligned boxes, and a hand-written pendulum for the tether (ADR-004).

const STEP = 1 / 120;
const R = 0.42; // body radius
const H = 1.75; // body height
const CHEST = 1.35; // tether attaches here
const GRAVITY = 23;
const RUN = 8.4;
const INDOORS = 5.4;
const SPRINT = 12; // about as fast as a full stride can go before the legs blur
const CLIMB = 4.6; // hand over hand
const WALL_SPRINT = 10.8; // straight up with Shift held
const JUMP = 9.6;
const MAX_SPEED = 44;
const LIMIT = 214; // the world ends here; scene/Experience.jsx pulls you back before
const SLAM = 19; // falling speed from which a dive lands as a slam

const v = new THREE.Vector3();
const n = new THREE.Vector3();

export class Player {
  constructor(world) {
    this.world = world;
    this.pos = new THREE.Vector3();
    this.prev = new THREE.Vector3();
    this.vel = new THREE.Vector3();
    this.wish = new THREE.Vector3(); // desired direction on the ground plane
    this.push = 0; // how hard the stick is pressed, 0..1
    this.yaw = Math.PI;
    this.state = 'air'; // ground | air | swing | wall | zip
    this.time = 0; // seconds in this state
    this.wall = new THREE.Vector3();
    this.run = 0; // running along a wall: +1 or -1 along its tangent, 0 climbs
    this.pace = 0; // speed of that run
    this.wallCool = 0;
    this.lean = 0; // seconds spent pushing on a wall from the ground
    this.leaning = false;
    this.sprinting = false;
    this.foot = 0; // height at which the current climb began
    this.anchor = new THREE.Vector3();
    this.pivot = new THREE.Vector3(); // physics pivot, nearer the flight line than the anchor
    this.rope = 0;
    this.side = 1;
    this.swingDir = new THREE.Vector3();
    this.zipTo = new THREE.Vector3();
    this.zipLand = false;
    this.diving = false;
    this.gliding = false;
    this.dashes = 1; // refilled by the ground, a wall, a swing or a zip
    this.dashing = 0;
    this.pulled = false; // one pull on the line per swing
    this.buffer = 0; // seconds a jump press stays remembered
    this.vaulting = 0;
    this.knocked = 0;
    this.room = null; // the interior the player is in, see World.room
    this.on = null; // box under the feet; may be a moving vehicle
    this.flip = 0;
    this.landed = 0; // seconds since a hard landing
    this.coyote = 0;
    this.accum = 0;
    this.floorY = 0;
    this.events = [];
    this.stats = { swings: 0 };
  }

  place(x, y, z, yaw = this.yaw) {
    this.pos.set(x, y, z);
    this.prev.copy(this.pos);
    this.vel.set(0, 0, 0);
    this.yaw = yaw;
    this.on = null;
    this.flip = this.knocked = this.vaulting = this.buffer = 0;
    this.enter('air');
  }

  /** Thrown upward by something: a water jet, a vent, a shockwave. */
  launch(up) {
    if (this.vel.y < up) this.vel.y = up;
    this.dashes = 1;
    this.coyote = 0;
    this.enter('air');
  }

  enter(state) {
    if (state !== this.state) this.time = 0;
    this.state = state;
  }

  emit(name, value) {
    this.events.push([name, value]);
  }

  get speed() {
    return this.vel.length();
  }

  update(dt, input, camYaw, aim) {
    this.accum = Math.min(this.accum + dt, 0.1);
    this.room = this.world.room(this.pos.x, this.pos.y, this.pos.z);
    // camera-relative wish direction
    const { x, y } = input.move;
    const s = Math.sin(camYaw), c = Math.cos(camYaw);
    this.wish.set(x * c - y * s, 0, -x * s - y * c);
    this.push = Math.min(1, this.wish.length());
    if (this.push > 0.001) this.wish.normalize();

    if (input.take('zip')) this.zip(aim);
    if (input.take('sprint')) this.dash();
    let jump = input.take('jump');
    if (jump) this.buffer = 0.34;
    while (this.accum >= STEP) {
      this.accum -= STEP;
      this.prev.copy(this.pos);
      this.step(STEP, input, jump);
      jump = false;
    }
  }

  step(dt, input, jump) {
    this.time += dt;
    this.landed += dt;
    this.coyote -= dt;
    this.buffer -= dt;
    this.vaulting -= dt;
    this.knocked -= dt;
    this.dashing -= dt;
    this.wallCool -= dt;
    if (this.flip > 0) this.flip = Math.max(0, this.flip - dt);
    this.diving = this.gliding = false;
    switch (this.state) {
      case 'ground': this.ground(dt, input, jump); break;
      case 'air': this.air(dt, input, jump); break;
      case 'swing': this.swing(dt, input); break;
      case 'wall': this.climb(dt, input, jump); break;
      case 'zip': this.reel(dt); break;
      default: return;
    }
    this.bounds();
    const sp = this.vel.length();
    if (sp > MAX_SPEED) this.vel.multiplyScalar(MAX_SPEED / sp);
  }

  // ---- states
  ground(dt, input, jump) {
    this.dashes = 1;
    this.carry(dt);
    this.lean = this.leaning ? this.lean + dt : 0;
    this.leaning = false;
    this.sprinting = Boolean(input.held.sprint);
    const top = (this.room ? (this.sprinting ? RUN : INDOORS) : this.sprinting ? SPRINT : RUN) * this.push;
    const k = 1 - Math.exp(-(this.push ? 9 : 12) * dt);
    this.vel.x += (this.wish.x * top - this.vel.x) * k;
    this.vel.z += (this.wish.z * top - this.vel.z) * k;
    if (this.push > 0.05) this.face(this.wish, 12, dt);
    if (jump) {
      this.vel.y = JUMP + Math.hypot(this.vel.x, this.vel.z) * 0.14;
      this.leave();
      this.enter('air');
      this.coyote = 0;
      this.emit('jump');
      this.move(dt);
      return;
    }
    this.vel.y = -2;
    if (!this.move(dt) && this.state === 'ground') {
      this.vel.y = 0;
      // stairs and kerbs on the way down: stay on the ground
      const under = this.world.floor(this.pos.x, this.pos.y + 0.02, this.pos.z, 0.3);
      if (this.pos.y - under < 0.42) {
        this.pos.y = under;
        return;
      }
      this.leave();
      this.enter('air');
      this.coyote = 0.12;
    }
  }

  /** Ride whatever is underfoot. */
  carry(dt) {
    if (!this.on?.vx && !this.on?.vz) return;
    this.pos.x += this.on.vx * dt;
    this.pos.z += this.on.vz * dt;
  }

  /** Step off a vehicle with its speed. */
  leave() {
    if (this.on) {
      this.vel.x += this.on.vx || 0;
      this.vel.z += this.on.vz || 0;
    }
    this.on = null;
  }

  /** Shift in the air: a burst along the stick, or a pull on the line. */
  dash() {
    if (this.state === 'swing' && !this.pulled) {
      this.pulled = true;
      this.vel.addScaledVector(this.swingDir, 9);
      this.vel.y += 2.5;
    } else if (this.state === 'air' && this.dashes > 0 && this.time > 0.06) {
      this.dashes--;
      const h = Math.hypot(this.vel.x, this.vel.z);
      if (this.push > 0.1) n.copy(this.wish);
      else n.set(Math.sin(this.yaw), 0, Math.cos(this.yaw));
      const sp = Math.max(25, h + 6);
      this.vel.set(n.x * sp, Math.max(this.vel.y, 0) + 3.2, n.z * sp);
      this.yaw = Math.atan2(n.x, n.z);
    } else return;
    this.dashing = 0.3;
    this.emit('dash');
  }

  air(dt, input, jump) {
    if (jump && this.coyote > 0) {
      this.vel.y = JUMP;
      this.coyote = 0;
      this.emit('jump');
    }
    // hold to swing: catches once the rise is spent, or at once on a fresh press
    if (input.held.jump && this.coyote <= 0 && (jump || (this.vel.y < 3.5 && this.time > 0.14))) {
      if (this.attach(jump)) return;
    }
    this.diving = input.held.dive && this.vel.y < 6;
    this.gliding = input.held.glide && !this.diving && this.vel.y < 3;
    if (this.gliding) return this.glide(dt);
    this.vel.y -= (GRAVITY + (this.diving ? 24 : 0)) * dt;
    if (this.push > 0.05) {
      const along = this.vel.x * this.wish.x + this.vel.z * this.wish.z;
      if (along < 15) {
        this.vel.x += this.wish.x * 17 * dt;
        this.vel.z += this.wish.z * 17 * dt;
      }
      // steer momentum toward the stick without losing it
      const h = Math.hypot(this.vel.x, this.vel.z);
      if (h > 1) {
        const t = 1 - Math.exp(-1.5 * dt);
        this.vel.x += (this.wish.x * h - this.vel.x) * t;
        this.vel.z += (this.wish.z * h - this.vel.z) * t;
      }
      this.face(this.wish, 6, dt);
    }
    this.move(dt);
  }

  /** Wings out: height becomes distance, and warm air gives height back. */
  glide(dt) {
    const h = Math.hypot(this.vel.x, this.vel.z);
    if (this.push > 0.05) this.face(this.wish, 2.4, dt);
    const fx = Math.sin(this.yaw), fz = Math.cos(this.yaw);
    // speed from a dive bleeds off slowly; a slow start is pulled up to cruise
    const want = h > 19 ? h - 3 * dt : h + (19 - h) * (1 - Math.exp(-1.6 * dt));
    const k = 1 - Math.exp(-3.4 * dt);
    this.vel.x += (fx * want - this.vel.x) * k;
    this.vel.z += (fz * want - this.vel.z) * k;
    let sink = -3.4 - Math.max(0, 12 - h) * 0.5 + Math.max(0, h - 22) * 0.25;
    let warm = false;
    for (const [x, y, z] of G.data?.steam ?? []) {
      if (Math.hypot(this.pos.x - x, this.pos.z - z) < 4 && this.pos.y < y + 46) {
        sink = 13;
        warm = true;
      }
    }
    if (warm) this.dashes = 1;
    this.vel.y += (sink - this.vel.y) * (1 - Math.exp(-(warm ? 5 : 3.2) * dt));
    this.move(dt);
    return undefined;
  }

  attach(fresh) {
    if (this.room) return false;
    const h = Math.hypot(this.vel.x, this.vel.z);
    if (this.push > 0.1) this.swingDir.copy(this.wish);
    else if (h > 2) this.swingDir.set(this.vel.x / h, 0, this.vel.z / h);
    else this.swingDir.set(Math.sin(this.yaw), 0, Math.cos(this.yaw));
    const a = this.world.anchor(this.pos, this.swingDir, h, this.stats.swings ? this.side : 0);
    if (!a) {
      if (fresh) this.emit('miss');
      return false;
    }
    this.anchor.set(a.x, a.y, a.z);
    this.side = a.side;
    // A true pendulum on a facade point drags the body into that facade. The
    // drawn line goes to the wall; the arc hangs from a point pulled most of
    // the way back over the flight line.
    const rx = -this.swingDir.z, rz = this.swingDir.x;
    const lat = (a.x - this.pos.x) * rx + (a.z - this.pos.z) * rz;
    this.pivot.set(a.x - rx * lat * 0.82, a.y, a.z - rz * lat * 0.82);
    this.rope = Math.hypot(this.pivot.x - this.pos.x, this.pivot.y - this.pos.y - CHEST, this.pivot.z - this.pos.z);
    this.stats.swings++;
    this.dashes = 1;
    this.pulled = false;
    this.enter('swing');
    this.emit('fire', this.anchor);
    return true;
  }

  swing(dt, input) {
    const d = this.swingDir;
    if (this.push > 0.1) {
      d.lerp(this.wish, 1 - Math.exp(-1.6 * dt)).setY(0).normalize();
    }
    this.vel.y -= GRAVITY * dt;
    const fwd = this.vel.x * d.x + this.vel.z * d.z;
    if (fwd < 26) this.vel.addScaledVector(d, (this.time < 0.6 ? 14 : 7) * dt);
    // trim sideways drift so arcs track down the street
    v.copy(d).multiplyScalar(fwd);
    const t = 1 - Math.exp(-1.2 * dt);
    this.vel.x += (v.x - this.vel.x) * t;
    this.vel.z += (v.z - this.vel.z) * t;

    this.move(dt);
    if (this.state !== 'swing') return;

    // keep the bottom of the arc clear of whatever is below
    this.floorY = this.world.floor(this.pos.x, this.pos.y + 0.5, this.pos.z, 1);
    const longest = Math.max(7, this.pivot.y - this.floorY - 4.6);
    if (this.rope > longest) this.rope = Math.max(longest, this.rope - 24 * dt);
    n.set(this.pos.x - this.pivot.x, this.pos.y + CHEST - this.pivot.y, this.pos.z - this.pivot.z);
    const len = n.length();
    if (len > this.rope) {
      n.multiplyScalar(1 / len);
      const out = this.vel.dot(n);
      if (out > 0) this.vel.addScaledVector(n, -out);
      this.pos.addScaledVector(n, -(len - this.rope));
    }
    this.face(d, 8, dt);

    const rising = this.vel.y > 0;
    const past = (this.pos.x - this.pivot.x) * d.x + (this.pos.z - this.pivot.z) * d.z;
    const height = (this.pivot.y - this.pos.y) / this.rope;
    const spent = past > 0 && rising && (height < 0.42 || this.vel.y < 1.5);
    const stalled = this.time > 0.9 && this.speed < 9;
    if (!input.held.jump || spent || stalled || fwd < -2 || this.time > 5) this.release(spent && input.held.jump);
  }

  release(auto) {
    const lift = clamp(this.speed * 0.2, 2.5, 7);
    this.vel.y += this.vel.y > -4 ? lift : lift * 0.4;
    this.vel.addScaledVector(this.swingDir, 2);
    this.enter('air');
    this.coyote = -1;
    if (!auto && this.vel.y > 8 && this.speed > 17) this.flip = 0.62;
    this.emit('release');
  }

  /** Sprinting along a facade: a shallow arc that ends in a jump off it. */
  along(dt, input, jump) {
    const w = this.wall;
    const tx = -w.z * this.run, tz = w.x * this.run;
    const away = this.wish.x * w.x + this.wish.z * w.z;
    this.dashes = 1;
    if (jump || this.time > 1.5 || away * this.push > 0.5 || (input.held.jump && this.time > 0.45)) {
      const off = jump ? 8.5 : 3.5;
      this.vel.set(tx * this.pace + w.x * off, jump ? 10.5 : 3, tz * this.pace + w.z * off);
      this.yaw = Math.atan2(this.vel.x, this.vel.z);
      this.wallCool = 0.3;
      if (jump) this.flip = 0.62;
      this.enter('air');
      this.emit('jump');
      this.move(dt);
      return;
    }
    this.pace = Math.max(12, this.pace - 2 * dt);
    this.vel.set(tx * this.pace - w.x * 3, 5.5 - 8.5 * this.time, tz * this.pace - w.z * 3);
    this.yaw = Math.atan2(tx, tz);
    this.touching = false;
    this.move(dt);
    if (!this.touching && this.state === 'wall') {
      // past the corner: keep the speed
      this.vel.set(tx * this.pace, Math.max(4, this.vel.y), tz * this.pace);
      this.wallCool = 0.2;
      this.enter('air');
      this.emit('vault');
    }
  }

  climb(dt, input, jump) {
    if (this.run) return this.along(dt, input, jump);
    if (jump) {
      this.vel.set(this.wall.x * 9.5, 10.5, this.wall.z * 9.5);
      this.yaw = Math.atan2(this.wall.x, this.wall.z);
      this.wallCool = 0.15;
      this.enter('air');
      this.emit('jump');
      this.move(dt);
      return undefined;
    }
    const into = -(this.wish.x * this.wall.x + this.wish.z * this.wall.z) * this.push;
    if (into < 0.25 || this.pos.y - this.foot > 104 || this.time > 26) {
      this.vel.set(this.wall.x * 2.5, 0, this.wall.z * 2.5);
      this.enter('air');
      return undefined;
    }
    // along-wall steering plus the climb itself, pressed lightly into the wall
    const tx = -this.wall.z, tz = this.wall.x;
    // hand over hand, or sprinting straight up with Shift held
    this.sprinting = Boolean(input.held.sprint);
    const slide = (this.wish.x * tx + this.wish.z * tz) * (this.sprinting ? 6 : 2.2);
    const up = damp(Math.max(this.vel.y, -4), this.sprinting ? WALL_SPRINT : CLIMB, 9, dt);
    this.vel.set(tx * slide - this.wall.x * 3, up, tz * slide - this.wall.z * 3);
    this.yaw = Math.atan2(-this.wall.x, -this.wall.z);
    this.touching = false;
    this.move(dt);
    if (!this.touching) {
      // over the top: carry the player onto the roof
      this.vel.set(-this.wall.x * 6, 5.5, -this.wall.z * 6);
      this.enter('air');
      this.emit('vault');
    }
    return undefined;
  }

  zip(aim) {
    if (!aim || this.room) return;
    this.dashes = 1;
    this.zipTo.copy(aim.point);
    this.zipLand = aim.roof;
    this.wall.copy(aim.normal);
    this.enter('zip');
    this.side = 1;
    this.anchor.copy(aim.point);
    this.emit('fire', this.anchor);
    this.emit('zip');
  }

  reel(dt) {
    n.copy(this.zipTo).sub(this.pos);
    if (this.zipLand) n.y += 0.9;
    const d = n.length();
    const arrive = this.zipLand ? 1.5 : 1.0;
    if (d < arrive + 1 && this.zipLand && this.buffer > 0) {
      // jump on arrival: the pull turns into a launch over the ledge
      n.setY(0).normalize();
      this.vel.set(n.x * 24, 14.5, n.z * 24);
      this.buffer = 0;
      this.flip = 0.62;
      this.enter('air');
      this.emit('boost');
      return;
    }
    if (d < arrive || this.time > 2.4) {
      if (this.zipLand) this.vel.set(-this.wall.x * 5, 5.5, -this.wall.z * 5);
      else this.vel.multiplyScalar(0.2);
      this.enter('air');
      this.emit('release');
      return;
    }
    n.multiplyScalar(1 / d);
    const sp = Math.min(40, 14 + this.time * 90);
    this.vel.copy(n).multiplyScalar(sp);
    this.face(n, 10, dt);
    this.move(dt);
  }

  // ---- movement and collision
  face(d, k, dt) {
    if (d.x * d.x + d.z * d.z < 1e-4) return;
    this.yaw += angleTo(this.yaw, Math.atan2(d.x, d.z)) * (1 - Math.exp(-k * dt));
  }

  /** Integrates one step and resolves overlaps. Returns true when standing. */
  move(dt) {
    const p = this.pos, vel = this.vel;
    const wasGround = this.state === 'ground';
    const fall = -vel.y;
    p.addScaledVector(vel, dt);
    let stand = false;

    let on = null;
    this.world.hold(p, R);
    const base = this.world.ground(p.x, p.z);
    if (p.y <= base) {
      p.y = base;
      stand = vel.y <= 0;
    }
    const step = this.room ? 0.42 : 1.12; // furniture is walked round, not over
    const reach = 0.45 + Math.max(0, fall) * dt;
    for (const b of this.world.around(p.x, p.z)) {
      if (p.y >= b.y1 || p.y + H <= b.y0) continue;
      const cx = clamp(p.x, b.x0, b.x1);
      const cz = clamp(p.z, b.z0, b.z1);
      let dx = p.x - cx, dz = p.z - cz;
      const d2 = dx * dx + dz * dz;
      if (d2 >= R * R) continue;

      const under = b.y1 - p.y;
      if (under <= (wasGround && !b.prop ? step : reach) && vel.y <= 0.5) {
        p.y = b.y1;
        stand = true;
        on = b;
        continue;
      }
      if (p.y + H - b.y0 < 0.45 && vel.y > 0 && d2 < 0.03) {
        p.y = b.y0 - H;
        vel.y = 0;
        continue;
      }
      let push;
      if (d2 > 1e-8) {
        const d = Math.sqrt(d2);
        dx /= d;
        dz /= d;
        push = R - d;
      } else {
        const e = [p.x - b.x0, b.x1 - p.x, p.z - b.z0, b.z1 - p.z];
        const m = Math.min(...e);
        dx = m === e[0] ? -1 : m === e[1] ? 1 : 0;
        dz = dx ? 0 : m === e[2] ? -1 : 1;
        push = m + R;
      }
      p.x += dx * push;
      p.z += dz * push;
      if (b.prop && this.bump(b, dx, dz)) continue;
      const into = vel.x * dx + vel.z * dz;
      if (into < 0) {
        vel.x -= dx * into;
        vel.z -= dz * into;
      }
      this.hitWall(b, dx, dz, -into);
    }

    // a vault or a knock during this step wins over the ground
    if (stand && this.state === 'air' && vel.y > 0.5) stand = false;
    if (stand && this.state === 'swing') {
      vel.y = Math.max(vel.y, 5); // skim: kick off the ground and keep the arc
      stand = false;
    }
    if (stand) {
      if (!wasGround && this.state !== 'wall') {
        const hard = fall > 13;
        const slam = this.diving && fall > SLAM;
        if (on?.prop && !on.prop.train && fall > 3) G.props?.hit(on.prop, fall * 0.75, Math.sin(this.yaw), Math.cos(this.yaw), 'land');
        this.enter('ground');
        if (hard) this.landed = 0;
        if (on?.vx || on?.vz) {
          vel.x -= on.vx;
          vel.z -= on.vz;
        }
        this.emit(slam ? 'slam' : 'land', fall);
      }
      vel.y = 0;
      this.on = on;
    }
    return stand;
  }

  /**
   * Contact with a solid street object. It is told how hard it was hit; what
   * it does about that is up to game/props.js. Returns true when the usual
   * wall response should not run.
   */
  bump(b, dx, dz) {
    const { vel } = this;
    const bx = b.vx || 0, bz = b.vz || 0;
    const coming = bx * dx + bz * dz;
    if (coming > 3 && !b.prop.train) {
      // run over: thrown the way the car was going
      if (this.knocked > 0) return true;
      vel.set(bx * 1.2 + dx * 3, 6.5 + coming * 0.12, bz * 1.2 + dz * 3);
      this.knocked = 0.7;
      this.flip = 0.62;
      this.on = null;
      if (this.state === 'swing' || this.state === 'zip') this.emit('release');
      this.enter('air');
      this.emit('knock', coming);
      G.props?.hit(b.prop, coming, -dx, -dz);
      return true;
    }
    const into = -((vel.x - bx) * dx + (vel.z - bz) * dz);
    if (this.state === 'ground' && this.sprinting && b.kind === 'c' && !b.prop.train && b.y1 - this.pos.y < 2.2 && into > 5) {
      // sprinting at a car goes over it
      vel.y = Math.sqrt(2 * GRAVITY * (b.y1 - this.pos.y + 0.5));
      this.vaulting = 0.4;
      this.enter('air');
      this.coyote = 0;
      this.emit('vault');
      G.props?.hit(b.prop, 5, -dx, -dz); // a hand on the roof still rocks it
      return true;
    }
    if (this.vaulting > 0 && b.kind === 'c') return true;
    if (into > 1.5 && !(b.prop.touched > G.time)) {
      b.prop.touched = G.time + 0.3;
      if (!b.prop.train) G.props?.hit(b.prop, into, -dx, -dz);
      if (into > 8) {
        // a real knock: some of the speed comes back
        vel.x += dx * into * 1.35;
        vel.z += dz * into * 1.35;
        if (this.state === 'air') vel.y = Math.max(vel.y, 2);
        this.emit('hit', into);
      }
    }
    return false;
  }

  hitWall(b, nx, nz, into) {
    if (b.kind !== 'b') return;
    this.touching = true;
    if (this.state === 'wall' || this.room) return;
    // snap to the face normal so corners do not tilt the climb
    const sx = Math.abs(nx) >= Math.abs(nz) ? Math.sign(nx) : 0;
    const sz = sx ? 0 : Math.sign(nz);
    const want = -(this.wish.x * sx + this.wish.z * sz) * this.push;
    if (this.state === 'ground') {
      // sprint into it, or keep leaning on it: brushing past never climbs
      if (want < 0.8 || b.y1 - this.pos.y < 3) return;
      this.leaning = true;
      if (this.lean < 0.3 && !(this.sprinting && into > 4)) return;
    }
    // fast along the facade, and not steering straight at it: run on it
    const slide = this.vel.x * -sz + this.vel.z * sx;
    if (this.state === 'air' && this.wallCool <= 0 && Math.abs(slide) > 8 && want > -0.2 && want < 0.82 && into > 0.3 && this.vel.y > -20 && b.y1 - this.pos.y > 2.5) {
      this.wall.set(sx, 0, sz);
      this.run = Math.sign(slide);
      this.pace = Math.max(13, Math.abs(slide));
      this.enter('wall');
      this.emit('wall');
      return;
    }
    if (this.state === 'zip' || this.state === 'ground' || (want > 0.45 && into > 0.6)) {
      this.wall.set(sx, 0, sz);
      this.foot = this.pos.y;
      this.run = 0;
      if (this.state === 'swing') this.emit('release');
      this.enter('wall');
      this.emit('wall');
    }
  }

  bounds() {
    for (const a of ['x', 'z']) {
      if (Math.abs(this.pos[a]) < LIMIT) continue;
      this.pos[a] = Math.sign(this.pos[a]) * LIMIT;
      this.vel[a] = 0;
    }
  }
}
