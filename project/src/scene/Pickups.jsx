import { useMemo } from 'react';
import * as THREE from 'three';
import { useFrame } from '@react-three/fiber';
import { useGLTF } from '@react-three/drei';
import { G, ahead, asset } from '../game/runtime.js';
import { useGame } from '../store/gameStore.js';
import { propGlowMaterial, ribbonMaterial } from '../shaders/materials.js';
import { SHARDS } from '../content.js';

const o = new THREE.Object3D();
const HIDE = new THREE.Matrix4().makeScale(0, 0, 0);
const REACH = 2.6;
const RING = 4.4;

/** Twelve fact shards plus the Night Run ring course. */
export function Pickups({ data }) {
  return (
    <>
      <Shards spots={data.shards} />
      <Rings spots={data.rings} />
    </>
  );
}

function Shards({ spots }) {
  const { nodes } = useGLTF(asset('models/props.glb'));
  const s = useMemo(() => {
    let geo;
    nodes.SM_Shard.traverse((n) => n.isMesh && (geo = n.geometry));
    const mat = propGlowMaterial();
    mat.uniforms.uTint.value.set(1.0, 0.62, 0.2);
    mat.uniforms.uGain.value = 1.5;
    const mesh = new THREE.InstancedMesh(geo, mat, spots.length);
    mesh.frustumCulled = false;
    const halo = new THREE.InstancedMesh(new THREE.TorusGeometry(0.95, 0.025, 4, 32), new THREE.MeshBasicMaterial({ color: new THREE.Color(2.2, 1.3, 0.45), toneMapped: false }), spots.length);
    halo.frustumCulled = false;
    return { mesh, halo };
  }, [nodes, spots]);

  useFrame(({ camera }) => {
    const g = useGame.getState();
    const play = g.mode === 'play';
    s.mesh.visible = s.halo.visible = play && ahead(camera, spots.filter((_, i) => !g.finds.shards.includes(i)), G.tier.name === 'low' ? 75 : 170);
    spots.forEach((p, i) => {
      if (!play || g.finds.shards.includes(i)) {
        s.mesh.setMatrixAt(i, HIDE);
        s.halo.setMatrixAt(i, HIDE);
        return;
      }
      const t = G.time + i;
      o.position.set(p[0], p[1] + Math.sin(t * 1.6) * 0.18, p[2]);
      o.rotation.set(0, t * 1.7, 0);
      o.scale.setScalar(1.15);
      o.updateMatrix();
      s.mesh.setMatrixAt(i, o.matrix);
      o.rotation.set(Math.PI / 2 + Math.sin(t) * 0.5, 0, Math.cos(t * 0.8) * 0.5);
      o.updateMatrix();
      s.halo.setMatrixAt(i, o.matrix);
      const q = G.player.pos;
      if (Math.hypot(q.x - p[0], q.y + 1 - p[1], q.z - p[2]) < REACH) {
        const n = g.find('shards', i);
        G.audio?.play('shard');
        G.fx.flash = 0.12;
        g.say(n === spots.length ? 'All twelve signal shards' : `Signal shard ${n} of ${spots.length}`, SHARDS[i], 8000);
      }
    });
    s.mesh.instanceMatrix.needsUpdate = s.halo.instanceMatrix.needsUpdate = true;
  });
  return (
    <>
      <primitive object={s.mesh} />
      <primitive object={s.halo} />
    </>
  );
}

function Rings({ spots }) {
  const s = useMemo(() => {
    const geo = new THREE.TorusGeometry(RING, 0.09, 8, 56);
    const make = (color) => {
      const m = new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ color, toneMapped: false, transparent: true }));
      m.frustumCulled = false;
      return m;
    };
    // the next gate, and a dimmer one after it to aim the exit
    const next = make(new THREE.Color(2.6, 0.7, 1.5));
    const after = make(new THREE.Color(0.75, 0.25, 0.55));
    const line = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), ribbonMaterial('#ff4d94', 0.7));
    line.visible = false;
    return { next, after, line, v: new THREE.Vector3() };
  }, []);

  const aim = (m, i) => {
    const n = spots.length;
    const p = spots[i], q = spots[(i + 1) % n], r = spots[(i + n - 1) % n];
    m.position.set(...p);
    s.v.set(p[0] + (q[0] - r[0]), p[1], p[2] + (q[2] - r[2]));
    m.lookAt(s.v);
  };

  useFrame(({ camera }) => {
    const g = useGame.getState();
    const on = g.mode === 'play' && !g.panel;
    s.next.visible = on && (Boolean(g.run) || ahead(camera, spots.slice(0, 1), G.tier.name === 'low' ? 160 : 420));
    s.after.visible = on && Boolean(g.run);
    if (!on) return;
    const i = g.run ? g.run.index : 0;
    const last = g.run && i === spots.length;
    const k = last ? 0 : i;
    aim(s.next, k);
    s.next.scale.setScalar(1 + Math.sin(G.time * 4) * 0.025);
    if (g.run && !last) aim(s.after, (k + 1) % spots.length);
    else s.after.visible = false;

    const p = G.player.pos;
    const d = Math.hypot(p.x - spots[k][0], p.y + 1 - spots[k][1], p.z - spots[k][2]);
    if (d < RING) {
      if (!g.run) {
        useGame.setState({ run: { index: 1, total: spots.length, start: performance.now() } });
        g.say('Night Run', `${spots.length} gates, then back to the first. Clock is running.`, 3600);
        G.audio?.play('ring', 0);
      } else if (last) {
        const t = (performance.now() - g.run.start) / 1000;
        const record = g.finishRun(t);
        G.audio?.play('win');
        G.fx.flash = 0.2;
        g.say(record ? 'New best run' : 'Night Run complete', `${t.toFixed(2)} s. Best ${useGame.getState().best.toFixed(2)} s.`, 7000);
        s.cool = performance.now();
      } else {
        useGame.setState({ run: { ...g.run, index: i + 1 } });
        G.audio?.play('ring', i);
        G.fx.flash = 0.06;
      }
    }
    if (g.run && performance.now() - g.run.start > 300000) {
      useGame.setState({ run: null });
      g.say('Night Run abandoned', 'Fly through the first gate to restart.');
    }
  });
  return (
    <>
      <primitive object={s.next} />
      <primitive object={s.after} />
    </>
  );
}
