import { useEffect, useMemo, useRef } from 'react';
import * as THREE from 'three';
import { useFrame } from '@react-three/fiber';
import { useGLTF } from '@react-three/drei';
import { G, U, ahead, asset, damp } from '../game/runtime.js';
import { useGame } from '../store/gameStore.js';
import { FIELD_LOG, PLACES, PLACE_KEYS } from '../content.js';
import { beaconMaterial, hologramMaterial, paperMaterial, propGlowMaterial, propMaterial, screenMaterial } from '../shaders/materials.js';
import { SHEETS, SLIDES, aboutHologram, adverts, cartridgeLabels, frontPages, phoneScreen, posters } from './canvasArt.js';

const o = new THREE.Object3D();

/** Merged quads, each mapped to one cell of a cols x rows atlas. */
function sheet(slots, w, h, cols, rows, tilt = 0) {
  const pos = [], uv = [], idx = [];
  slots.forEach(([x, y, z], i) => {
    const r = tilt * (((i * 37) % 7) / 3 - 1);
    const c = Math.cos(r), s = Math.sin(r);
    for (const [a, b] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) {
      const X = (a * w) / 2, Y = (b * h) / 2;
      pos.push(x + X * c - Y * s, y + X * s + Y * c, z);
      uv.push(((i % cols) + (a + 1) / 2) / cols, 1 - (Math.floor(i / cols) + (1 - b) / 2) / rows);
    }
    idx.push(...[0, 1, 2, 0, 2, 3].map((k) => k + i * 4));
  });
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  g.setIndex(idx);
  return g;
}

/**
 * Every pasted sheet in the city as one mesh. A slot is
 * [x, y, z, nx, nz, width, height, 'P' project | 'F' flyer, index, tilt].
 */
function pasted(slots) {
  const pos = [], uv = [], extra = [], idx = [];
  const [cols, rows] = SHEETS;
  slots.forEach(([x, y, z, nx, nz, w, h, kind, index, tilt], i) => {
    const cell = kind === 'P' ? index : 6 + index;
    const c = Math.cos(tilt), s = Math.sin(tilt);
    const seed = (i * 0.618) % 1;
    for (const [a, b] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) {
      const X = ((a * c - b * s * (h / w)) * w) / 2, Y = ((b * c + a * s * (w / h)) * h) / 2;
      // right-hand side of a sheet facing n
      pos.push(x + nz * X + nx * 0.012, y + Y, z - nx * X + nz * 0.012);
      uv.push(((cell % cols) + (a + 1) / 2) / cols, 1 - (Math.floor(cell / cols) + (1 - b) / 2) / rows);
      extra.push((a + 1) / 2, (b + 1) / 2, seed, kind === 'P' && w > 1.5 ? index : -2);
    }
    idx.push(...[0, 1, 2, 0, 2, 3].map((k) => k + i * 4));
  });
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  g.setAttribute('aSheet', new THREE.Float32BufferAttribute(extra, 4));
  g.setIndex(idx);
  g.computeBoundingSphere();
  return g;
}

/** Advertising screens on the towers, one draw for all of them. */
function screens(list) {
  const pos = [], uv = [], cell = [], idx = [];
  list.forEach(({ c, u, n, w, h, k }, i) => {
    for (const [a, b] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) {
      const X = (a * w) / 2;
      pos.push(c[0] + u[0] * X + n[0] * 0.05, c[1] + (b * h) / 2, c[2] + u[2] * X + n[2] * 0.05);
      uv.push((a + 1) / 2, (b + 1) / 2);
      cell.push(i + 1, k, w * 0.55);
    }
    idx.push(...[0, 1, 2, 0, 2, 3].map((q) => q + i * 4));
  });
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  g.setAttribute('aCell', new THREE.Float32BufferAttribute(cell, 3));
  g.setIndex(idx);
  return g;
}

const SIGHT = 85; // printed detail is unreadable past this, so it is not drawn

export function Landmarks({ data, tier }) {
  const big = tier.name === 'high';
  const { pois } = data;
  const printed = useMemo(() => {
    const mat = (map, k) => new THREE.MeshBasicMaterial({ map, color: new THREE.Color(k, k, k), toneMapped: false });
    const s = pois.log.slots;
    const pages = FIELD_LOG.map((_, i) => [s[0][0] - 0.05 + ((s[4][0] - s[0][0] + 0.1) * i) / 5, s[0][1], s[0][2] + 0.02]);
    const phone = new THREE.PlaneGeometry(0.68, 1.06).rotateY(-Math.PI / 2);
    const [px, py, pz] = pois.phone.screen;
    phone.translate(px - 0.02, py - 0.02, pz);
    return [
      ['log', sheet(pages, 0.92, 1.36, 6, 1), mat(frontPages(big), 0.7)],
      ['phone', phone, mat(phoneScreen(), 1.15)],
    ];
  }, [pois, big]);

  const street = useMemo(() => {
    const slots = [...PLACE_KEYS.flatMap((k) => pois[k].slots?.filter((q) => q.length > 5) ?? []), ...data.flyers];
    const paper = new THREE.Mesh(pasted(slots), paperMaterial(posters(big)));
    const ads = new THREE.Mesh(screens(data.screens), screenMaterial(adverts(big), ...SLIDES));
    ads.frustumCulled = false;
    ads.layers.enable(1);
    ads.renderOrder = 4;
    return { paper, ads, at: slots.map((q) => q.slice(0, 3)) };
  }, [pois, data, big]);

  const sheets = useRef([]);
  useFrame(({ camera }) => {
    street.paper.visible = ahead(camera, street.at, big ? 160 : 60);
    printed.forEach(([k], i) => {
      const [x, , z] = pois[k].pos;
      if (sheets.current[i]) sheets.current[i].visible = Math.hypot(camera.position.x - x, camera.position.z - z) < SIGHT;
    });
    // the big sheet of the place in reach breathes a little
    const { near } = useGame.getState();
    street.paper.material.uniforms.uMark.value = near && PLACES[near].kind === 'project' ? PLACES[near].index : -1;
  });
  useEffect(() => () => {
    for (const [, g, m] of printed) {
      g.dispose();
      m.map.dispose();
      m.dispose();
    }
    for (const o of [street.paper, street.ads]) {
      o.geometry.dispose();
      o.material.uniforms.uMap.value.dispose();
      o.material.dispose();
    }
  }, [printed, street]);

  return (
    <>
      {printed.map(([k, g, m], i) => (
        <mesh key={k} geometry={g} material={m} ref={(o) => (sheets.current[i] = o)} />
      ))}
      <primitive object={street.paper} />
      <primitive object={street.ads} />
      <Cartridges slots={pois.arcade.slots} />
      <ClockHands faces={pois.watch.clock} />
      <Beacons pois={pois} mirror={big} />
      <Hologram ledge={pois.roof.ledge} big={big} />
    </>
  );
}

function Cartridges({ slots }) {
  const { nodes } = useGLTF(asset('models/props.glb'));
  const parts = useMemo(() => {
    const geos = [];
    nodes.SM_Cartridge.traverse((n) => n.isMesh && geos.push(n));
    const make = (g, mat) => {
      const m = new THREE.InstancedMesh(g, mat, 6);
      m.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
      m.frustumCulled = false;
      return m;
    };
    const body = geos.find((g) => !/glow/i.test(g.material.name));
    const pins = geos.find((g) => /glow/i.test(g.material.name));
    const label = new THREE.PlaneGeometry(1.9, 1.78).translate(0, -0.06, 0.262);
    label.setAttribute('aCell', new THREE.InstancedBufferAttribute(new Float32Array([0, 1, 1, 1, 2, 1, 0, 0, 1, 0, 2, 0]), 2));
    const mat = new THREE.MeshBasicMaterial({ map: cartridgeLabels(), color: new THREE.Color(1.15, 1.15, 1.15), toneMapped: false });
    mat.onBeforeCompile = (s) => {
      s.vertexShader = s.vertexShader
        .replace('#include <common>', '#include <common>\nattribute vec2 aCell;')
        .replace('#include <uv_vertex>', '#include <uv_vertex>\nvMapUv = (vMapUv + aCell) / vec2(3., 2.);');
    };
    const pm = propMaterial({ lift: 2.1, normals: true });
    const list = [make(body.geometry, pm), make(label, mat)];
    if (pins) list.push(make(pins.geometry, propGlowMaterial()));
    return list;
  }, [nodes]);

  const st = useMemo(() => slots.map(() => ({ k: 0 })), [slots]);
  useFrame(({ camera }, dt) => {
    const { panel, index } = useGame.getState();
    const near = Math.hypot(camera.position.x - slots[2][0], camera.position.z - slots[2][2]) < SIGHT;
    parts.forEach((m) => (m.visible = near));
    if (!near) return;
    slots.forEach(([x, y, z], i) => {
      const s = st[i];
      s.k = damp(s.k, panel === 'arcade' && index === i ? 1 : 0, 6, dt);
      o.position.set(x - s.k * 0.9, y + 0.12 * Math.sin(G.time * 1.1 + i) * (1 - s.k) + s.k * 0.25, z);
      // face west, toward the forecourt; the picked one holds still
      o.rotation.set(0, -Math.PI / 2 + Math.sin(G.time * 0.6 + i * 0.9) * 0.55 * (1 - s.k), 0);
      o.scale.setScalar(1 + s.k * 0.22);
      o.updateMatrix();
      parts.forEach((m) => m.setMatrixAt(i, o.matrix));
    });
    parts.forEach((m) => (m.instanceMatrix.needsUpdate = true));
  });
  return parts.map((m, i) => <primitive key={i} object={m} />);
}

/** The tower keeps the visitor's own time. */
function ClockHands({ faces }) {
  const mesh = useMemo(() => {
    const g = new THREE.BoxGeometry(1, 1, 0.1).translate(0, 0.42, 0);
    const m = new THREE.InstancedMesh(g, new THREE.MeshBasicMaterial({ color: 0x07080c }), 8);
    m.frustumCulled = false;
    return m;
  }, []);
  const at = useMemo(() => faces.map((f) => f.c), [faces]);
  useFrame(({ camera }) => {
    mesh.visible = ahead(camera, at, 420);
    if (!mesh.visible) return;
    const d = new Date();
    const min = d.getMinutes() + d.getSeconds() / 60;
    const hour = (d.getHours() % 12) + min / 60;
    faces.forEach((f, i) => {
      const yaw = Math.atan2(f.n[0], f.n[2]);
      [[hour / 12, 0.42, 2.5], [min / 60, 0.26, 3.8]].forEach(([t, w, h], j) => {
        o.position.set(f.c[0] + f.n[0] * (0.05 + j * 0.12), f.c[1], f.c[2] + f.n[2] * (0.05 + j * 0.12));
        o.rotation.set(0, yaw, -t * Math.PI * 2, 'YXZ');
        o.scale.set(w * (f.r / 4.7), h * (f.r / 4.7), 1);
        o.updateMatrix();
        mesh.setMatrixAt(i * 2 + j, o.matrix);
      });
    });
    mesh.instanceMatrix.needsUpdate = true;
  });
  return <primitive object={mesh} />;
}

function Beacons({ pois, mirror }) {
  const s = useMemo(() => {
    const geo = new THREE.PlaneGeometry(1.5, 24).translate(0, 12, 0);
    const alpha = new THREE.InstancedBufferAttribute(new Float32Array(PLACE_KEYS.length), 1).setUsage(THREE.DynamicDrawUsage);
    geo.setAttribute('aAlpha', alpha);
    const mesh = new THREE.InstancedMesh(geo, beaconMaterial('#2fd6ff'), PLACE_KEYS.length);
    mesh.frustumCulled = false;
    mesh.renderOrder = 9;
    if (mirror) mesh.layers.enable(1);
    return { mesh, alpha, lit: new Float32Array(PLACE_KEYS.length), o: new THREE.Object3D(), at: PLACE_KEYS.map((k) => pois[k].beacon) };
  }, [pois, mirror]);
  useEffect(() => () => {
    s.mesh.geometry.dispose();
    s.mesh.material.dispose();
    s.mesh.dispose();
  }, [s]);
  useFrame(({ camera }, dt) => {
    const { visited, mode, panel, near, track } = useGame.getState();
    const next = track || PLACE_KEYS.find((k) => !visited.includes(k));
    let n = 0;
    PLACE_KEYS.forEach((k, i) => {
      const [x, y, z] = s.at[i], dx = camera.position.x - x, dz = camera.position.z - z, d = Math.hypot(dx, dz);
      const show = mode === 'play' && !panel ? (visited.includes(k) ? 0.35 : 1) * THREE.MathUtils.smoothstep(d, 9, 34) * (near === k ? 0.2 : 1) * (k === next ? 1 : 1 - THREE.MathUtils.smoothstep(d, 90, 150)) : 0;
      s.lit[i] = damp(s.lit[i], show, 5, dt);
      if (s.lit[i] < 0.01) return;
      s.o.position.set(x, y, z);
      s.o.rotation.y = Math.atan2(dx, dz);
      s.o.updateMatrix();
      s.mesh.setMatrixAt(n, s.o.matrix);
      s.alpha.setX(n++, s.lit[i]);
    });
    s.mesh.count = n;
    s.mesh.visible = n > 0;
    s.mesh.instanceMatrix.needsUpdate = s.alpha.needsUpdate = true;
  });
  return <primitive object={s.mesh} />;
}

/** About-me projection beside the character in the opening. */
function Hologram({ ledge, big }) {
  const s = useMemo(() => {
    const mat = hologramMaterial(aboutHologram(big), { gain: 1.2, back: 0.84 });
    const panel = new THREE.Mesh(new THREE.PlaneGeometry(2.24, 1.68), mat);
    panel.renderOrder = 11;
    // projector cone rising from the ledge
    const cone = new THREE.Mesh(
      new THREE.CylinderGeometry(1.0, 0.03, 0.75, 4, 1, true).rotateY(Math.PI / 4),
      new THREE.ShaderMaterial({
        transparent: true,
        depthWrite: false,
        side: THREE.DoubleSide,
        blending: THREE.AdditiveBlending,
        uniforms: { uOpen: { value: 0 }, uTime: U.uTime },
        vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }',
        fragmentShader: 'varying vec2 vUv; uniform float uOpen, uTime; void main(){ gl_FragColor = vec4(vec3(.08, .55, .7) * (1. - vUv.y) * uOpen * (.32 + .05 * sin(uTime * 31.)), 1.); }',
      }),
    );
    cone.scale.z = 0.1;
    cone.renderOrder = 10;
    return { panel, cone, mat };
  }, [big]);

  useFrame(({ camera }, dt) => {
    const h = G.hologram;
    // on: quick strike with a stutter; off: the slower tube collapse
    h.open = h.target ? Math.min(1, h.open + dt * 2.4) : Math.max(0, h.open - dt * 2.3);
    let v = h.open;
    if (h.target && v < 1) v *= Math.sin(G.time * 70) > -0.2 ? 1 : 0.4;
    s.mat.uniforms.uOpen.value = v;
    s.cone.material.uniforms.uOpen.value = v;
    s.panel.visible = s.cone.visible = h.open > 0.002;
    if (!s.panel.visible) return;
    const p = THREE.MathUtils.clamp((1.15 - camera.aspect) / 0.6, 0, 1);
    const k = 1 - 0.18 * p;
    s.panel.position.set(ledge[0] + 1.72 - 1.55 * p, ledge[1] + 0.98 + 1.05 * p + Math.sin(G.time * 1.3) * 0.012, ledge[2] - 0.95);
    s.panel.scale.setScalar(k);
    s.panel.rotation.set(0, -0.16 * (1 - p), 0);
    s.cone.position.set(s.panel.position.x, s.panel.position.y - 0.84 * k - 0.37, s.panel.position.z);
  });
  return (
    <>
      <primitive object={s.cone} />
      <primitive object={s.panel} />
    </>
  );
}
