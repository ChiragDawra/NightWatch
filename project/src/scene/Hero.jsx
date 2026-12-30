import { useMemo } from 'react';
import * as THREE from 'three';
import { useFrame } from '@react-three/fiber';
import { useGLTF, useTexture } from '@react-three/drei';
import { G, TIERS, U, angleTo, asset, clamp, damp } from '../game/runtime.js';
import { heroMaterial, propMaterial, webMaterial } from '../shaders/materials.js';
import { roomLight } from './Interiors.jsx';

const ONCE = new Set(['StandUp', 'Backflip', 'Land', 'LandSoft', 'Stop', 'Leap', 'Interact']);
// Captured gaits: clip, the ground speed it was captured at (hero.json), and
// the player speed at which it is fully blended in. All start on the same foot.
const GAIT = [['Walk', 1.184, 1.8], ['Jog', 3.084, 4.6], ['Run', 4.344, 8.4], ['Sprint', 4.935, 11.5]];
const CYCLED = new Set(['Walk', 'Jog', 'Run', 'Sprint', 'WallRun']);
const UP = new THREE.Vector3(0, 1, 0);
const q = new THREE.Quaternion();
const q2 = new THREE.Quaternion();
const m = new THREE.Matrix4();
const a = new THREE.Vector3();
const b = new THREE.Vector3();
const c = new THREE.Vector3();
const d = new THREE.Vector3();
const X = new THREE.Vector3(1, 0, 0);
const Z = new THREE.Vector3(0, 0, 1);
const tint = new THREE.Color();

/** Clip for the current movement state; 'Move' means the blended gaits. */
function choose(p, rig) {
  const h = Math.hypot(p.vel.x, p.vel.z);
  if (p.state === 'ground') {
    if (p.on?.perch && h < 1) return 'Perch';
    if (G.shot.on && h < 2) return 'Interact';
    if (p.landed < 0.6 && h < 2.5) return rig.drop < -13 ? 'Land' : 'LandSoft';
    if (h > 0.5) return 'Move';
    return rig.brake > 0 ? 'Stop' : 'Idle';
  }
  if (p.state === 'swing') {
    const past = ((p.pos.x - p.pivot.x) * p.swingDir.x + (p.pos.z - p.pivot.z) * p.swingDir.z) / p.rope;
    const s = p.side > 0 ? '' : 'L';
    return (past < -0.3 ? 'SwingBack' : past < 0.22 ? 'SwingMid' : 'SwingFront') + s;
  }
  if (p.state === 'wall') return p.run ? 'Sprint' : 'WallRun';
  if (p.state === 'zip') return 'SwingBack';
  if (p.flip > 0) return 'Tuck';
  if (p.gliding) return 'Fall';
  if (p.dashing > 0) return 'Leap';
  if (p.diving || p.vel.y < -15) return 'Dive';
  if (p.vel.y > 1) return h > 5 && p.vel.y < 11 ? 'Leap' : 'Rise';
  return 'Fall';
}

/** Share of each gait at a speed, and how fast the shared stride advances. */
function gait(h, out) {
  let i = 0;
  while (i < GAIT.length - 2 && h > GAIT[i + 1][2]) i++;
  const [n0, v0, s0] = GAIT[i], [n1, v1, s1] = GAIT[i + 1];
  const u = clamp((h - s0) / (s1 - s0), 0, 1);
  out[n0] = 1 - u;
  out[n1] = u;
  return clamp(h / (v0 + (v1 - v0) * u), 0.55, 2.35);
}

const spin = new THREE.Quaternion();
const own = new THREE.Quaternion();
const over = new THREE.Quaternion();

/**
 * Turn one bone in world space, on top of its clip. The mixer only writes a
 * bone when its clip moves it, so the old value goes back before every update.
 */
function turn(rig, bone, by, w) {
  rig.moved.push([bone, bone.quaternion.clone()]);
  bone.getWorldQuaternion(own);
  bone.parent.getWorldQuaternion(over).invert();
  bone.quaternion.copy(over.multiply(spin.identity().slerp(by, w)).multiply(own));
  bone.updateMatrixWorld(true);
}

/** The arm lies along the line it holds; the head follows the camera. */
function pose(rig, p, dt) {
  const line = G.tether.on ? G.tether : G.shot.on ? G.shot : null;
  if (line) Object.assign(rig.arm, { hand: line.hand, to: line.to });
  rig.arm.w = damp(rig.arm.w, line ? 1 : 0, line ? 20 : 9, dt);
  const arm = rig.bone[`UpperArm${rig.arm.hand}`];
  if (arm && rig.arm.to && rig.arm.w > 0.01) {
    arm.getWorldPosition(b);
    rig.bone[`Hand${rig.arm.hand}`].getWorldPosition(c);
    c.sub(b).normalize();
    a.copy(rig.arm.to).sub(b).normalize();
    // a line from behind the back would wring the shoulder
    turn(rig, arm, q2.setFromUnitVectors(c, a), rig.arm.w * clamp(c.dot(a) * 1.6 + 1.1, 0, 1));
  }
  const side = G.follow && !G.hero.clip && p.state === 'ground' ? angleTo(p.yaw, G.follow.yaw) : 0;
  rig.look = damp(rig.look, Math.abs(side) < 2 ? clamp(side, -0.85, 0.85) : 0, 6, dt);
  if (rig.bone.Head && Math.abs(rig.look) > 0.01) turn(rig, rig.bone.Head, q2.setFromAxisAngle(UP, rig.look), 1);
}

/** Put the strongest nearby lamps and signs into the suit's light slots. */
function pickLights(mat, p) {
  const { uL, uC } = mat.uniforms;
  const best = [];
  const add = (x, y, z, r, g, b, k) => {
    const d = (x - p.x) ** 2 + (y - p.y - 1.2) ** 2 + (z - p.z) ** 2;
    if (d > 1600) return;
    const w = (1 - d / 1600) ** 2;
    best.push([k / (d + 2) * w, x, y, z, r * k * w, g * k * w, b * k * w]);
  };
  if (G.player.room) {
    // indoors: a grid of ceiling lights, handed over smoothly from one to the next
    const { key, room } = G.player.room;
    const [r, g, b] = roomLight(key);
    const X = Math.floor(p.x / 4.4), Z = Math.floor(p.z / 4.4);
    for (let i = 0; i < 4; i++) {
      const x = (X + (i & 1)) * 4.4, z = (Z + (i >> 1)) * 4.4;
      const w = 30 * (1 - Math.abs(p.x - x) / 4.4) * (1 - Math.abs(p.z - z) / 4.4);
      best.push([w, x, Math.min(room[4] - 0.3, p.y + 4.2), z, r * w, g * w, b * w]);
    }
  } else for (const [x, y, z] of G.data?.lamps ?? []) add(x, y, z, 1, 0.70, 0.40, 34);
  if (!G.player.room) for (const s of G.data?.signs ?? []) add(s.c[0] + s.n[0] * 0.6, s.c[1], s.c[2] + s.n[2] * 0.6, ...s.col, 5 + Math.min(20, s.w * s.h * 1.5));
  best.sort((i, j) => j[0] - i[0]);
  uL.value.forEach((v, i) => {
    const l = best[i];
    v.set(l ? l[1] : 0, l ? l[2] : -99, l ? l[3] : 0);
    uC.value[i].set(l ? l[4] : 0, l ? l[5] : 0, l ? l[6] : 0);
  });
}

export function Hero() {
  const low = G.tier === TIERS.low;
  const { scene, animations } = useGLTF(asset(`models/hero${low ? '-lite' : ''}.glb`));
  const [color, glow, normal, orm] = useTexture(['color', 'glow', 'normal', 'orm'].map((n) => asset(`textures/hero-${n}${low ? '-1k' : ''}.webp`)));

  const rig = useMemo(() => {
    for (const t of [color, glow, normal, orm]) {
      t.flipY = false;
      t.anisotropy = 4;
      t.colorSpace = t === color ? THREE.SRGBColorSpace : THREE.NoColorSpace;
      t.needsUpdate = true;
    }
    const mat = heroMaterial({ map: color, glow, normal, orm }, low ? 2 : 4);
    const bone = {};
    scene.traverse((o) => {
      if (o.isSkinnedMesh || o.isMesh) {
        o.material = mat;
        o.frustumCulled = false;
      }
      if (o.isBone) bone[o.name.replace(/[^A-Za-z]/g, '')] = o;
    });
    const mixer = new THREE.AnimationMixer(scene);
    const acts = {};
    for (const clip of animations) {
      const act = mixer.clipAction(clip);
      act.play();
      act.setEffectiveWeight(clip.name === 'Sit' ? 1 : 0);
      if (ONCE.has(clip.name)) {
        act.setLoop(THREE.LoopOnce);
        act.clampWhenFinished = true;
      }
      acts[clip.name] = act;
    }
    return { mat, bone, mixer, acts, now: 'Sit', want: {}, phase: 0, moved: [], arm: { w: 0, hand: 'R', to: null }, look: 0, drop: 0, brake: 0, scan: 0, group: new THREE.Group(), first: true, bounce: new THREE.Color(0.2, 0.2, 0.3) };
  }, [scene, animations, color, glow, normal, orm, low]);

  useFrame((_, raw) => {
    const dt = Math.min(raw, 0.05);
    const p = G.player;
    if (!p) return;
    const g = rig.group;
    G.hero.group = g;

    const speed = Math.hypot(p.vel.x, p.vel.z);
    if (p.state === 'air' || p.state === 'swing') rig.drop = p.vel.y;
    if (p.state !== 'ground') rig.brake = 0;
    else rig.brake = speed > 6 ? 0.6 : Math.max(0, rig.brake - dt);

    const clip = G.hero.clip || choose(p, rig);
    if (rig.now !== clip) {
      if (ONCE.has(clip)) rig.acts[clip]?.reset();
      rig.now = clip;
    }
    const want = rig.want;
    for (const n in rig.acts) want[n] = 0;
    let rate = 1.7;
    if (clip === 'Move') rate = gait(speed, want);
    else if (rig.acts[clip]) want[clip] = 1;
    // Backflip into Dive and similar cuts share a pose, so blends stay short
    const k = 1 - Math.exp(-(G.hero.clip ? 16 : 13) * dt);
    let cycle = 0, sum = 0;
    for (const n in rig.acts) {
      const act = rig.acts[n];
      const w = act.getEffectiveWeight();
      const t = want[n];
      act.enabled = true;
      act.paused = false;
      const nw = Math.abs(t - w) < 0.002 ? t : w + (t - w) * k;
      act.setEffectiveWeight(nw);
      if (CYCLED.has(n)) {
        cycle += nw * act.getClip().duration;
        sum += nw;
      }
    }
    // one shared stride phase keeps feet in step while gaits cross-fade
    if (sum > 0.001) rig.phase = (rig.phase + (dt * rate * sum) / cycle) % 1;
    for (const n of CYCLED) {
      const act = rig.acts[n];
      if (!act) continue;
      act.setEffectiveTimeScale(0);
      act.time = rig.phase * act.getClip().duration;
    }
    for (const [bone, was] of rig.moved) bone.quaternion.copy(was);
    rig.moved.length = 0;
    rig.mixer.update(dt);

    // ---- body orientation
    q.setFromAxisAngle(UP, p.yaw);
    a.copy(p.pos);
    if (!G.hero.clip) {
      if (p.state === 'swing') {
        b.set(p.anchor.x - p.pos.x, p.anchor.y - p.pos.y - 1.3, p.anchor.z - p.pos.z).normalize();
        b.lerp(UP, 0.5).normalize();
        q2.setFromUnitVectors(UP, b);
        q.premultiply(q2);
      } else if (p.state === 'wall' && p.run) {
        // feet on the facade, head out over the street
        b.set(-p.wall.z * p.run, 0, p.wall.x * p.run);
        c.copy(p.wall).lerp(UP, 0.4).normalize();
        a.addScaledVector(p.wall, -0.36).y += 0.75;
        m.makeBasis(X.clone().crossVectors(c, b), c, b);
        q.setFromRotationMatrix(m);
      } else if (p.gliding) {
        // chest down, banked into the turn
        const turn = clamp(angleTo(rig.glideYaw ?? p.yaw, p.yaw) / Math.max(dt, 1e-3), -2, 2);
        rig.bank = damp(rig.bank || 0, turn * -0.5, 4, dt);
        rig.glideYaw = p.yaw;
        q.multiply(q2.setFromAxisAngle(Z, rig.bank)).multiply(q2.setFromAxisAngle(X, 1.12));
        a.y += 0.75;
      } else if (p.state === 'wall') {
        c.crossVectors(p.wall, UP).normalize();
        m.makeBasis(c, p.wall, UP);
        q.setFromRotationMatrix(m);
        a.addScaledVector(p.wall, -0.4).y += 0.55;
      } else if (p.state === 'ground') {
        const lean = clamp(Math.hypot(p.vel.x, p.vel.z) * 0.006, 0, 0.09);
        q.multiply(q2.setFromAxisAngle(X, lean));
      }
    }
    if (rig.first) g.quaternion.copy(q);
    else g.quaternion.slerp(q, 1 - Math.exp(-(G.hero.clip ? 22 : 15) * dt));
    rig.first = false;
    g.position.copy(a);
    if (p.flip > 0 && !G.hero.clip) {
      // one tight somersault around the body centre
      const t = 1 - p.flip / 0.62;
      q2.setFromAxisAngle(X, -t * Math.PI * 2);
      b.set(0, 0.95, 0).applyQuaternion(g.quaternion);
      g.position.add(b);
      g.quaternion.multiply(q2);
      b.set(0, 0.95, 0).applyQuaternion(g.quaternion);
      g.position.sub(b);
    }
    g.updateMatrixWorld(true);
    pose(rig, p, dt);

    // ---- light picked up from the baked ground
    const floor = G.world ? G.world.floor(p.pos.x, p.pos.y + 0.4, p.pos.z, 0.4) : 0;
    const high = p.pos.y - floor;
    G.hero.height = high;
    G.hero.floor = floor;
    if (G.light) {
      G.light(p.pos.x, p.pos.z, tint);
      if (p.room) tint.setRGB(...roomLight(p.room.key)).multiplyScalar(0.62);
      const f = Math.exp(-high * 0.13);
      rig.bounce.r = damp(rig.bounce.r, Math.min(0.9, tint.r * 0.42) * f + 0.10 + 0.13 * (1 - f), 6, dt);
      rig.bounce.g = damp(rig.bounce.g, Math.min(0.9, tint.g * 0.42) * f + 0.09 + 0.15 * (1 - f), 6, dt);
      rig.bounce.b = damp(rig.bounce.b, Math.min(0.9, tint.b * 0.42) * f + 0.13 + 0.24 * (1 - f), 6, dt);
      rig.mat.uniforms.uBounce.value.copy(rig.bounce);
    }
    if ((rig.scan -= dt) < 0) {
      rig.scan = 0.08;
      pickLights(rig.mat, p.pos);
    }
    rig.mat.uniforms.uPulse.value = damp(rig.mat.uniforms.uPulse.value, 1 + clamp(p.speed / 40, 0, 0.8), 4, dt);
    const near = G.camera ? G.camera.position.distanceTo(a.set(p.pos.x, p.pos.y + 1.2, p.pos.z)) : 9;
    rig.mat.uniforms.uFade.value = G.hero.clip ? 1 : clamp((near - 0.9) / 0.9, 0.15, 1) * (1 - G.hero.ghost);
    scene.visible = G.hero.clip || G.hero.ghost < 0.97;

    G.hero.handR = rig.bone.HandR;
    G.hero.handL = rig.bone.HandL;
    G.hero.neck = rig.bone.Neck;
    G.hero.bone = rig.bone;
    G.hero.fade = rig.mat.uniforms.uFade.value;
  }, -0.5);

  return (
    <>
      <primitive object={rig.group}>
        <primitive object={scene} />
      </primitive>
      <Tether line={G.tether} />
      <Tether line={G.shot} />
      <Wings />
      <Scarf />
      <Shadow />
    </>
  );
}

const SEG = 18;
const smoothEnd = (u) => Math.max(0, (u - 0.94) / 0.06) ** 2;

/** Camera-facing ribbon from the firing hand to the anchor. */
function Tether({ line: t }) {
  const s = useMemo(() => {
    const geo = new THREE.BufferGeometry();
    const n = (SEG + 1) * 2;
    geo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(n * 3), 3).setUsage(THREE.DynamicDrawUsage));
    const uv = new Float32Array(n * 2);
    const idx = [];
    for (let i = 0; i <= SEG; i++) {
      uv.set([i / SEG, 0, i / SEG, 1], i * 4);
      if (i < SEG) idx.push(i * 2, i * 2 + 1, i * 2 + 2, i * 2 + 1, i * 2 + 3, i * 2 + 2);
    }
    geo.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
    geo.setIndex(idx);
    const mesh = new THREE.Mesh(geo, webMaterial());
    mesh.frustumCulled = false;
    mesh.renderOrder = 9;
    const spark = new THREE.Mesh(new THREE.SphereGeometry(0.11, 8, 6), new THREE.MeshBasicMaterial({ color: new THREE.Color(1.2, 3.4, 4), transparent: true }));
    return { geo, mesh, spark, from: new THREE.Vector3(), alpha: 0 };
  }, []);

  useFrame(({ camera }, dt) => {
    t.fired += dt;
    s.alpha = t.on ? 1 : Math.max(0, s.alpha - dt * 5.5);
    s.mesh.visible = s.spark.visible = s.alpha > 0.01;
    if (!s.mesh.visible) return;
    const hand = t.hand === 'L' ? G.hero.handL : G.hero.handR;
    if (t.on && hand) hand.getWorldPosition(s.from);
    const reach = t.on ? clamp(t.fired / 0.1, 0, 1) : 1;
    a.copy(t.to).sub(s.from).multiplyScalar(reach);
    const len = a.length() || 1;
    b.copy(a).divideScalar(len);
    c.set(-b.z, 0, b.x).normalize();
    const pos = s.geo.attributes.position;
    const wob = Math.exp(-t.fired * 5) * 0.55 + (t.on ? 0 : (1 - s.alpha) * 1.6);
    for (let i = 0; i <= SEG; i++) {
      const u = i / SEG;
      const w = Math.sin(u * Math.PI) * wob * Math.sin(u * 17 - t.fired * 42);
      const x = s.from.x + a.x * u + c.x * w;
      const y = s.from.y + a.y * u - Math.sin(u * Math.PI) * (t.on ? 0 : 1 - s.alpha) * 1.5;
      const z = s.from.z + a.z * u + c.z * w;
      // side vector: perpendicular to both the line and the view
      const vx = camera.position.x - x, vy = camera.position.y - y, vz = camera.position.z - z;
      let sx = b.y * vz - b.z * vy, sy = b.z * vx - b.x * vz, sz = b.x * vy - b.y * vx;
      const sl = Math.hypot(sx, sy, sz) || 1;
      const r = (Math.max(0.045, Math.hypot(vx, vy, vz) * 0.0026) * (1 + 1.6 * smoothEnd(u))) / sl;
      sx *= r;
      sy *= r;
      sz *= r;
      pos.setXYZ(i * 2, x - sx, y - sy, z - sz);
      pos.setXYZ(i * 2 + 1, x + sx, y + sy, z + sz);
    }
    pos.needsUpdate = true;
    s.mesh.material.uniforms.uAlpha.value = s.alpha;
    s.mesh.material.uniforms.uLen.value = len;
    s.spark.position.copy(t.to);
    s.spark.scale.setScalar(reach >= 1 ? 1 + Math.exp(-t.fired * 7) * 4 : 0.001);
    s.spark.material.opacity = s.alpha;
  }, -0.4);

  return (
    <>
      <primitive object={s.mesh} />
      <primitive object={s.spark} />
    </>
  );
}

/** Light membranes from wrist to hip, spread only while gliding. */
function Wings() {
  const s = useMemo(() => {
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(10 * 3), 3).setUsage(THREE.DynamicDrawUsage));
    // x: along the arm, y: 0 on the arm side, 1 on the trailing edge
    geo.setAttribute('uv', new THREE.Float32BufferAttribute([1, 0, 0.5, 0, 0, 0, 0, 1, 0.6, 1, 1, 0, 0.5, 0, 0, 0, 0, 1, 0.6, 1], 2));
    geo.setIndex([0, 1, 4, 1, 3, 4, 1, 2, 3, 5, 9, 6, 6, 9, 8, 6, 8, 7]);
    const mat = new THREE.ShaderMaterial({
      transparent: true,
      depthWrite: false,
      side: THREE.DoubleSide,
      blending: THREE.AdditiveBlending,
      uniforms: { uA: { value: 0 }, uTime: U.uTime },
      vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * viewMatrix * vec4(position, 1.); }',
      fragmentShader: `varying vec2 vUv; uniform float uA, uTime;
        void main(){
          float rib = smoothstep(.06, .0, abs(fract(vUv.x * 4.) - .5) - .02);
          float edge = smoothstep(.80, 1., vUv.y) + smoothstep(.12, 0., vUv.y);
          float run = .6 + .4 * sin(vUv.y * 14. - uTime * 11.);
          gl_FragColor = vec4(vec3(.10, .62, .80) * (.22 + .5 * rib * run + 1.1 * edge) * uA, 1.);
          #include <tonemapping_fragment>
          #include <colorspace_fragment>
        }`,
    });
    const mesh = new THREE.Mesh(geo, mat);
    mesh.frustumCulled = false;
    mesh.renderOrder = 9;
    return { geo, mesh, mat, k: 0 };
  }, []);
  useFrame((_, dt) => {
    s.k = damp(s.k, G.player?.gliding ? 1 : 0, 12, dt);
    const bone = G.hero.bone;
    s.mesh.visible = s.k > 0.03 && Boolean(bone);
    if (!s.mesh.visible) return;
    const pos = s.geo.attributes.position;
    ['L', 'R'].forEach((side, i) => {
      const o = i * 5;
      bone[`Hand${side}`].getWorldPosition(a);
      pos.setXYZ(o, a.x, a.y, a.z);
      bone[`UpperArm${side}`].getWorldPosition(b);
      bone[`Shin${side}`].getWorldPosition(c);
      const f = Math.sin(G.time * 23 + i) * 0.015;
      pos.setXYZ(o + 1, (a.x + b.x) / 2, (a.y + b.y) / 2, (a.z + b.z) / 2);
      pos.setXYZ(o + 2, b.x, b.y, b.z);
      pos.setXYZ(o + 3, c.x, c.y, c.z);
      // trailing edge pulled in toward the body by the spread
      pos.setXYZ(o + 4, c.x + (a.x - c.x) * 0.5 * s.k, c.y + (a.y - c.y) * 0.42 * s.k + f, c.z + (a.z - c.z) * 0.5 * s.k);
    });
    pos.needsUpdate = true;
    s.mat.uniforms.uA.value = s.k * (G.hero.fade ?? 1);
  }, -0.3);
  return <primitive object={s.mesh} />;
}

const N = 11;
const LINK = 0.105;

/** One step of a tail pinned at `c`, clear of the body and the floor. */
function swing(t, ti, c, g, dt, time) {
  t.p[0].copy(c);
  for (let i = 1; i < N; i++) {
    const p = t.p[i], o = t.o[i];
    const vx = (p.x - o.x) * 0.93, vy = (p.y - o.y) * 0.93, vz = (p.z - o.z) * 0.93;
    o.copy(p);
    const gust = Math.sin(time * 3.1 + i * 0.7 + ti * 1.9) * 2.2 + Math.sin(time * 5.7 + i * 1.3) * 1.2;
    p.x += vx + (gust * 0.55 + 1.1) * dt * dt;
    p.y += vy - 8.5 * dt * dt;
    p.z += vz + gust * 0.8 * dt * dt;
  }
  for (let it = 0; it < 4; it++) {
    for (let i = 1; i < N; i++) {
      const p = t.p[i], r = t.p[i - 1];
      const dx = p.x - r.x, dy = p.y - r.y, dz = p.z - r.z;
      const d = Math.hypot(dx, dy, dz) || 1e-5;
      const k = (d - LINK) / d;
      const w = i === 1 ? 1 : 0.5;
      p.x -= dx * k * w;
      p.y -= dy * k * w;
      p.z -= dz * k * w;
      if (i > 1) {
        r.x += dx * k * 0.5;
        r.y += dy * k * 0.5;
        r.z += dz * k * 0.5;
      }
    }
    // keep the cloth off the back
    for (let i = 2; i < N; i++) {
      const p = t.p[i];
      const dx = p.x - g.position.x, dz = p.z - g.position.z;
      const d = Math.hypot(dx, dz);
      if (d < 0.2 && p.y > g.position.y && p.y < g.position.y + 1.5) {
        const k = d > 1e-4 ? 0.2 / d : 1;
        p.x = g.position.x + dx * k;
        p.z = g.position.z + dz * k;
      }
      if (p.y < (G.hero.floor ?? -1) + 0.04) p.y = G.hero.floor + 0.04;
    }
  }
}

/** Two verlet cloth tails from the back of the hood; they read speed at a glance. */
function Scarf() {
  const s = useMemo(() => {
    const tails = [0, 1].map(() => ({
      p: Array.from({ length: N }, () => new THREE.Vector3()),
      o: Array.from({ length: N }, () => new THREE.Vector3()),
    }));
    const geo = new THREE.BufferGeometry();
    const n = 2 * N * 4;
    geo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(n * 3), 3).setUsage(THREE.DynamicDrawUsage));
    const col = new Float32Array(n * 3);
    const idx = [];
    for (let t = 0; t < 2; t++) {
      for (let i = 0; i < N; i++) {
        for (let k = 0; k < 4; k++) {
          const v = (t * N + i) * 4 + k;
          col.set(k === 0 || k === 3 || i === N - 1 ? [0.05, 0.30, 0.38] : [0.018, 0.038, 0.085], v * 3);
          if (i < N - 1 && k < 3) idx.push(v, v + 1, v + 4, v + 1, v + 5, v + 4);
        }
      }
    }
    geo.setAttribute('color', new THREE.BufferAttribute(col, 3));
    geo.setIndex(idx);
    const mat = propMaterial({ lift: 1.5, cloth: true, normals: true });
    mat.side = THREE.DoubleSide;
    const mesh = new THREE.Mesh(geo, mat);
    mesh.frustumCulled = false;
    return { tails, geo, mesh, ready: false, side: new THREE.Vector3(), last: new THREE.Vector3() };
  }, []);

  useFrame((_, raw) => {
    const neck = G.hero.neck;
    const g = G.hero.group;
    if (!neck || !g) return;
    s.mesh.visible = (G.hero.fade ?? 1) > 0.5;
    neck.getWorldPosition(a);
    const jump = a.distanceTo(s.last) > 6;
    s.last.copy(a);
    s.side.set(1, 0, 0).applyQuaternion(g.quaternion);
    b.set(0, -0.045, -0.135).applyQuaternion(g.quaternion);
    const pos = s.geo.attributes.position;
    // a fresh pair starts laid out behind the back and settles before it is seen
    const fresh = !s.ready || jump;
    const dt = fresh ? 1 / 60 : Math.min(raw, 0.033);
    if (fresh) d.set(0, -0.5, -0.85).applyQuaternion(g.quaternion);
    s.tails.forEach((t, ti) => {
      const sg = ti ? 1 : -1;
      c.copy(a).add(b).addScaledVector(s.side, sg * 0.055);
      if (fresh) t.p.forEach((p, i) => t.o[i].copy(p.copy(c).addScaledVector(d, i * LINK)));
      for (let n = fresh ? 90 : 1; n > 0; n--) swing(t, ti, c, g, dt, G.time - n / 60);
      for (let i = 0; i < N; i++) {
        const w = 0.052 + 0.035 * (i / N);
        for (let k = 0; k < 4; k++) {
          const u = [-1, -0.8, 0.8, 1][k] * w;
          pos.setXYZ((ti * N + i) * 4 + k, t.p[i].x + s.side.x * u, t.p[i].y + s.side.y * u, t.p[i].z + s.side.z * u);
        }
      }
    });
    s.ready = true;
    pos.needsUpdate = true;
    s.geo.computeVertexNormals();
  }, -0.4);

  return <primitive object={s.mesh} />;
}

const sole = new THREE.Vector3();

/** Soft contact shadow: the one shadow that moves, drawn as a decal. */
function Shadow() {
  const mesh = useMemo(() => {
    const mat = new THREE.ShaderMaterial({
      transparent: true,
      depthWrite: false,
      polygonOffset: true,
      polygonOffsetFactor: -4,
      polygonOffsetUnits: -4,
      uniforms: { uA: { value: 1 }, uFeet: { value: [new THREE.Vector4(), new THREE.Vector4()] } },
      vertexShader: 'varying vec2 vUv; varying vec2 vP; void main(){ vUv = uv; vec4 w = modelMatrix * vec4(position, 1.); vP = w.xz; gl_Position = projectionMatrix * viewMatrix * w; }',
      // a wide soft shade under the body, and a tight dark one under each sole
      fragmentShader: `varying vec2 vUv; varying vec2 vP; uniform float uA; uniform vec4 uFeet[2];
        void main(){
          float r = length(vUv - .5) * 2.;
          float a = smoothstep(1., .1, r) * uA * .8;
          for (int i = 0; i < 2; i++) {
            float d = length(vP - uFeet[i].xy) / uFeet[i].z;
            a = 1. - (1. - a) * (1. - .75 * uFeet[i].w * smoothstep(1., .25, d) * smoothstep(1., .8, r));
          }
          gl_FragColor = vec4(0., 0., .01, a);
        }`,
    });
    const o = new THREE.Mesh(new THREE.PlaneGeometry(1, 1).rotateX(-Math.PI / 2), mat);
    o.renderOrder = 6;
    return o;
  }, []);
  useFrame(() => {
    const p = G.player;
    if (!p) return;
    const h = G.hero.height ?? 0;
    mesh.position.set(p.pos.x, (G.hero.floor ?? 0) + 0.035, p.pos.z);
    mesh.scale.setScalar(1.15 + h * 0.10);
    mesh.material.uniforms.uA.value = 0.66 * Math.exp(-h * 0.10) * (G.hero.fade ?? 1);
    mesh.visible = h < 40;
    const { bone } = G.hero;
    if (bone?.FootL && bone.FootR) {
      [bone.FootL, bone.FootR].forEach((o, i) => {
        o.getWorldPosition(sole);
        const up = Math.max(0, sole.y - (G.hero.floor ?? 0) - 0.12);
        // the ankle sits behind the middle of the sole
        mesh.material.uniforms.uFeet.value[i].set(sole.x + Math.sin(p.yaw) * 0.06, sole.z + Math.cos(p.yaw) * 0.06, 0.20 + up * 0.5, Math.exp(-up * 7) * (G.hero.fade ?? 1));
      });
    }
  }, -0.3);
  return <primitive object={mesh} />;
}
