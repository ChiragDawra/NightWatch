import { useEffect, useMemo } from 'react';
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/examples/jsm/loaders/DRACOLoader.js';
import { useFrame, useLoader, useThree } from '@react-three/fiber';
import { useGLTF, useTexture } from '@react-three/drei';
import { G, U, asset, clamp } from '../game/runtime.js';
import { useGame } from '../store/gameStore.js';
import { backdropMaterial, cityMaterial, farMaterial, glassMaterial, glowMaterial, groundMaterial, rainMaterial, skyMaterial } from '../shaders/materials.js';

const REFLECT = 1; // render layer seen only by the mirrored camera and the probe
const SPAN = 432; // metres covered by the ground lightmap
const LAYERS = 11; // scanned surfaces, see build_surfaces.py

const draco = new DRACOLoader().setDecoderPath(asset('draco/'));
export const loader = new GLTFLoader().setDRACOLoader(draco);
useGLTF.setDecoderPath(asset('draco/'));

/**
 * Overlap kerb faces with the road and the pavement by a centimetre or two.
 * Draco quantises each mesh on its own grid, which leaves pinhole gaps.
 */
function closeKerbs(geo, world) {
  const p = geo.attributes.position;
  for (let i = 0; i < p.count; i++) {
    const y = p.getY(i);
    if (y > 0.24 || y < -0.03) continue;
    const x = p.getX(i), z = p.getZ(i);
    for (const b of world.near(x, z)) {
      if (b.kind !== 'g') continue;
      const dx = Math.min(Math.abs(x - b.x0), Math.abs(x - b.x1));
      const dz = Math.min(Math.abs(z - b.z0), Math.abs(z - b.z1));
      const inside = x > b.x0 - 0.05 && x < b.x1 + 0.05 && z > b.z0 - 0.05 && z < b.z1 + 0.05;
      if (inside && Math.min(dx, dz) < 0.05) {
        p.setY(i, y < 0.05 ? y - 0.05 : y + 0.014);
        break;
      }
    }
  }
}

/** Which chunks can be seen from a point (scripts/build-visibility.mjs). */
function lookup({ cell, n, heights, masks, digits, top }, p, out) {
  const i = Math.floor(p.x / cell + n / 2);
  const j = Math.floor(p.z / cell + n / 2);
  out.fill(1);
  if (i < 0 || j < 0 || i >= n || j >= n || p.y < 0 || p.y > top) return;
  let l = heights.length - 1;
  while (heights[l] > p.y) l--;
  const at = (l * n * n + j * n + i) * digits;
  for (let d = 0; d < digits; d++) {
    const v = parseInt(masks[at + d], 16);
    for (let b = 0; b < 4; b++) out[d * 4 + b] = (v >> b) & 1;
  }
}

/**
 * The detailed blocks, streamed around the camera. A block dissolves in while
 * its stand-in inside SM_Far dissolves out through the same dither pattern.
 */
class City {
  constructor(data, tier) {
    this.tier = tier;
    this.seen = data.seen;
    this.mask = new Uint8Array(64);
    this.group = new THREE.Group();
    this.mats = { city: cityMaterial(), glow: glowMaterial(tier.name === 'high') };
    this.chunks = data.chunks.map((c, i) => ({ id: c.id, i, box: c.box, state: 0, fade: 0, d: 0, parts: [] }));
    this.busy = 0;
    this.near = tier.near;
    // the clock tower is the backdrop of the title and the opening
    const [x, , z] = data.pois.watch.look;
    this.star = this.chunks.find(({ box: b }) => x > b[0] && x < b[2] && z > b[1] && z < b[3]);
    this.dead = false;
    U.uChunk.value.fill(0);
  }

  fetch(c) {
    c.state = 1;
    this.busy++;
    loader.loadAsync(asset(`models/city/${c.id}.glb`)).then((g) => {
      this.busy--;
      if (this.dead) return;
      g.scene.updateMatrixWorld(true);
      const meshes = [];
      g.scene.traverse((o) => o.isMesh && meshes.push(o));
      for (const o of meshes) {
        const glow = /Glow/.test(o.name) || /Glow/.test(o.material.name);
        if (!glow) closeKerbs(o.geometry, G.world);
        o.material = this.mats[glow ? 'glow' : 'city'];
        o.matrixAutoUpdate = false;
        o.visible = false;
        if (glow) o.layers.enable(REFLECT);
        o.onBeforeRender = () => {
          o.material.uniforms.uFade.value = c.fade;
          o.material.uniformsNeedUpdate = true;
        };
        this.group.add(o);
        c.parts.push(o);
      }
      c.state = 2;
    }).catch(() => {
      // the far mesh keeps standing in; try again later
      this.busy--;
      c.state = 0;
      c.wait = 8;
    });
  }

  drop(c) {
    for (const o of c.parts) {
      this.group.remove(o);
      o.geometry.dispose();
    }
    c.parts = [];
    c.state = 0;
    c.fade = 0;
  }

  update(dt, cam) {
    const { near, chunks, tier } = this;
    const up = Math.max(0, cam.y - 45) * 0.55;
    const staged = useGame.getState().mode !== 'play';
    let next = null;
    let loaded = 0;
    if (cam.y < -1.2) {
      // from the station only what stands around the stairs can be seen
      this.mask.fill(0);
      for (const { box: b, i } of chunks) {
        for (const p of G.world.pits) if (b[0] < p[2] + 26 && b[2] > p[2] - 6 && b[1] < p[3] + 16 && b[3] > p[1] - 16) this.mask[i] = 1;
      }
    } else if (this.seen) lookup(this.seen, cam, this.mask);
    else this.mask.fill(1);
    for (const c of chunks) {
      const b = c.box;
      const dx = Math.max(b[0] - cam.x, 0, cam.x - b[2]), dz = Math.max(b[1] - cam.z, 0, cam.z - b[3]);
      c.d = staged && c === this.star ? 0 : Math.hypot(dx, dz) + up;
      if (c.wait > 0) c.wait -= dt;
      const want = c.state === 2 && c.d < near + (c.fade > 0 ? 5 : 0);
      c.fade = clamp(c.fade + (want ? dt : -dt) * (this.instant ? 99 : 2.2), 0, 1);
      U.uChunk.value[c.i] = c.fade;
      const show = c.fade > 0 && this.mask[c.i] === 1;
      for (const o of c.parts) o.visible = show;
      if (c.state) loaded++;
      if (c.state === 0 && !(c.wait > 0) && (tier.keep >= 48 || c.d < near + 60) && (!next || c.d < next.d)) next = c;
    }
    if (next && this.busy < 3) this.fetch(next);
    if (loaded > tier.keep) {
      let far = null;
      for (const c of chunks) if (c.state === 2 && c.fade === 0 && c.d > near + 75 && (!far || c.d > far.d)) far = c;
      if (far) this.drop(far);
    }
    // the title waits for the blocks the opening shot looks at
    this.ready = chunks.every((c) => c.d > near || c.state === 2);
    this.instant = !this.ready;
  }

  dispose() {
    this.dead = true;
    this.chunks.forEach((c) => this.drop(c));
  }
}

/**
 * Upload a tall strip of square tiles as a texture array, one layer at a time.
 * Going through ImageBitmap avoids holding 46 MB of pixels in memory.
 */
async function strip(gl, url, anisotropy) {
  const blob = await fetch(url).then((r) => (r.ok ? r.blob() : Promise.reject(new Error(`${url} ${r.status}`))));
  const all = await createImageBitmap(blob, { premultiplyAlpha: 'none', colorSpaceConversion: 'none' });
  const n = all.width;
  const t = new THREE.DataArrayTexture(null, n, n, LAYERS);
  Object.assign(t, { wrapS: THREE.RepeatWrapping, wrapT: THREE.RepeatWrapping, minFilter: THREE.LinearMipmapLinearFilter, magFilter: THREE.LinearFilter, generateMipmaps: true, anisotropy });
  t.source.dataReady = false; // storage only; the layers follow
  t.needsUpdate = true;
  gl.initTexture(t);
  const c = gl.getContext();
  for (let k = 0; k < LAYERS; k++) {
    const tile = await createImageBitmap(all, 0, k * n, n, n);
    gl.state.bindTexture(c.TEXTURE_2D_ARRAY, gl.properties.get(t).__webglTexture);
    c.pixelStorei(c.UNPACK_FLIP_Y_WEBGL, false);
    c.pixelStorei(c.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
    c.pixelStorei(c.UNPACK_ALIGNMENT, 4);
    c.texSubImage3D(c.TEXTURE_2D_ARRAY, 0, 0, 0, k, n, n, 1, c.RGBA, c.UNSIGNED_BYTE, tile);
    if (k === LAYERS - 1) c.generateMipmap(c.TEXTURE_2D_ARRAY);
    tile.close();
  }
  all.close();
  return t;
}

/** The baked world. No lights, no shadows. */
export function District({ data, tier }) {
  const high = tier.name === 'high';
  const { gl } = useThree();
  const { scene } = useGLTF(asset('models/base.glb'));
  const [atlas, light] = useTexture([asset(`textures/windows${high ? '' : '-low'}.webp`), asset('textures/ground-light.webp')]);
  const win = useLoader(THREE.FileLoader, asset('data/windows.bin'), (l) => l.setResponseType('arraybuffer'));

  useMemo(() => {
    atlas.flipY = light.flipY = false;
    atlas.colorSpace = THREE.SRGBColorSpace;
    light.colorSpace = THREE.NoColorSpace;
    atlas.anisotropy = high ? 8 : 2;
    light.anisotropy = 4;
    atlas.needsUpdate = light.needsUpdate = true;
    U.uAtlas.value = atlas;
    U.uLight.value = light;
    const w = new THREE.DataTexture(new Uint8Array(win), 256, win.byteLength / 1024);
    w.needsUpdate = true;
    U.uWin.value = w;

    const mats = { ground: groundMaterial(high), back: backdropMaterial(), far: farMaterial(64), glass: glassMaterial() };
    scene.traverse((o) => {
      if (!o.isMesh) return;
      const kind = o.name.includes('Ground') ? 'ground' : o.name.includes('Far') ? 'far' : o.name.includes('Glass') ? 'glass' : 'back';
      o.material = mats[kind];
      o.matrixAutoUpdate = false;
      o.updateMatrix();
      o.geometry.computeBoundingSphere();
      if (kind !== 'ground' && (high || kind === 'far')) o.layers.enable(REFLECT);
      // opaque front-to-back: buildings first, then the costly ground shader
      o.renderOrder = { far: 1, ground: 2, back: 3, glass: 6 }[kind];
      if (kind === 'glass') {
        // the mirrored street sees no rooms, so there the glass itself is lit
        o.onBeforeRender = (_, __, cam) => {
          o.material.uniforms.uSolid.value = cam === G.camera ? 0 : 1;
          o.material.uniformsNeedUpdate = true;
        };
      }
    });

    // CPU copy of the lightmap, so the hero picks up the colour of the ground
    const c = document.createElement('canvas');
    c.width = c.height = SPAN;
    const g = c.getContext('2d', { willReadFrequently: true });
    g.drawImage(light.image, 0, 0, SPAN, SPAN);
    const px = g.getImageData(0, 0, SPAN, SPAN).data;
    G.light = (x, z, out) => {
      const i = clamp(Math.floor(x + SPAN / 2), 0, SPAN - 1);
      // texture space: v runs from the north edge (-z) downward
      const j = clamp(Math.floor(z + SPAN / 2), 0, SPAN - 1);
      const k = (j * SPAN + i) * 4;
      return out.setRGB((px[k] / 255) ** 2 * data.lmRange, (px[k + 1] / 255) ** 2 * data.lmRange, (px[k + 2] / 255) ** 2 * data.lmRange);
    };
    // the same map, very soft, is the light that hangs in the haze
    const small = document.createElement('canvas');
    small.width = small.height = 48;
    const q = small.getContext('2d');
    q.filter = 'blur(1.2px)';
    q.drawImage(c, 0, 0, 48, 48);
    const haze = new THREE.CanvasTexture(small);
    haze.flipY = false;
    haze.colorSpace = THREE.NoColorSpace;
    haze.generateMipmaps = false;
    haze.minFilter = THREE.LinearFilter;
    U.uHaze.value = haze;
  }, [scene, atlas, light, win, data, high]);

  useEffect(() => {
    let live = true;
    const s = high ? '' : '-low';
    Promise.all([strip(gl, asset(`textures/city-color${s}.webp`), high ? 8 : 2), strip(gl, asset(`textures/city-normal${s}.webp`), high ? 4 : 1)])
      .then(([c, n]) => {
        if (!live) return;
        U.uTexC.value = c;
        U.uTexN.value = n;
        G.surfaces = true;
      })
      .catch((e) => {
        console.warn('Surface scans unavailable, walls stay plain.', e);
        G.surfaces = true;
      });
    return () => {
      live = false;
    };
  }, [gl, high]);

  const city = useMemo(() => (G.city = new City(data, tier)), [data, tier]);
  useEffect(() => () => city.dispose(), [city]);
  useFrame(({ camera }, dt) => city.update(dt, camera.position));

  return (
    <>
      <primitive object={scene} />
      <primitive object={city.group} />
      <Sky clouds={tier.sky} />
      <LampHalos lamps={data.lamps} />
      <Rain count={tier.rain} />
      <Reflection data={data} size={tier.reflect} />
      {tier.env > 0 && <Probe size={tier.env} />}
    </>
  );
}

function Sky({ clouds }) {
  const mat = useMemo(() => skyMaterial(clouds), [clouds]);
  return (
    <mesh material={mat} frustumCulled={false} renderOrder={5}>
      <sphereGeometry args={[1, 48, 24]} />
    </mesh>
  );
}

function LampHalos({ lamps }) {
  const [geo, mat] = useMemo(() => {
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(lamps.flat(), 3));
    // brightness per lamp, written by game/props.js when one is hit
    g.setAttribute('aOn', new THREE.Float32BufferAttribute(new Float32Array(lamps.length).fill(1), 1).setUsage(THREE.DynamicDrawUsage));
    G.halos = g.attributes.aOn;
    const m = new THREE.ShaderMaterial({
      transparent: true,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
      uniforms: { uH: { value: 800 }, uRain: U.uRain },
      vertexShader: `attribute float aOn; uniform float uH, uRain; varying float vA; void main(){ vec4 p = modelViewMatrix * vec4(position, 1.); float d = -p.z; vA = aOn * (1. - smoothstep(120., 260., d)); gl_Position = projectionMatrix * p; gl_PointSize = min(uH * .16, uH * mix(1.2, 1.8, uRain) / max(d, .1)); }`,
      fragmentShader: `uniform float uRain; varying float vA; void main(){ float r = length(gl_PointCoord - .5) * 2.; float a = pow(max(0., 1. - r), mix(2.9, 2.3, uRain)); gl_FragColor = vec4(vec3(1., .60, .27) * a * .5 * vA, 1.);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`,
    });
    return [g, m];
  }, [lamps]);
  // Sized for whatever is being drawn into: screen, mirror or probe. At screen
  // size the halos would swamp a 128 px probe face and every reflection with it.
  const fit = (gl, _, camera) => {
    const rt = gl.getRenderTarget();
    mat.uniforms.uH.value = (rt ? rt.height : gl.domElement.height) * Math.abs(camera.projectionMatrix.elements[5]);
  };
  return <points geometry={geo} material={mat} renderOrder={8} onBeforeRender={fit} onUpdate={(o) => o.layers.enable(REFLECT)} />;
}

function Rain({ count }) {
  const mesh = useMemo(() => {
    const g = new THREE.InstancedBufferGeometry();
    const q = new THREE.PlaneGeometry(1, 1);
    g.setAttribute('position', q.attributes.position);
    g.setAttribute('uv', q.attributes.uv);
    g.setIndex(q.index);
    const seed = new Float32Array(count * 4);
    for (let i = 0; i < seed.length; i++) seed[i] = Math.random();
    g.setAttribute('aSeed', new THREE.InstancedBufferAttribute(seed, 4));
    g.instanceCount = count;
    const m = new THREE.Mesh(g, rainMaterial());
    m.frustumCulled = false;
    m.renderOrder = 12;
    return m;
  }, [count]);
  useFrame(() => {
    mesh.visible = U.uRain.value > 0.02;
    if (G.player) mesh.material.uniforms.uVel.value.copy(G.player.vel);
  });
  return <primitive object={mesh} />;
}

/** The guide covers a still, blurred street: its reflections can wait. */
const paused = () => useGame.getState().menu;

/** Neon around the player as a small cube map, one face every other frame. */
function Probe({ size }) {
  const { gl, scene } = useThree();
  const s = useMemo(() => {
    const make = () => new THREE.WebGLCubeRenderTarget(size, { type: THREE.HalfFloatType, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter });
    const cam = new THREE.CubeCamera(0.3, 120, make());
    cam.coordinateSystem = gl.coordinateSystem;
    cam.updateCoordinateSystem();
    cam.children.forEach((c) => c.layers.set(REFLECT));
    return { cam, none: U.uEnv.value, tick: 0, black: new THREE.Color(0), old: new THREE.Color(), filled: 0 };
  }, [gl, size]);
  useEffect(() => () => {
    U.uEnv.value = s.none;
    U.uEnvOn.value = 0;
    s.cam.renderTarget.dispose();
  }, [s]);
  useFrame(({ camera }) => {
    if (s.filled > 5 && (s.tick++ % 2 || paused())) return;
    if (s.filled <= 5) s.tick++;
    const face = [0, 4, 1, 5, 2, 3][(s.tick >> (s.filled > 5 ? 1 : 0)) % 6];
    const { cam } = s;
    if (face === 0) cam.position.set(camera.position.x, Math.max(1.6, camera.position.y), camera.position.z);
    cam.updateMatrixWorld();
    const prev = gl.getRenderTarget();
    const auto = gl.autoClear;
    gl.getClearColor(s.old);
    const alpha = gl.getClearAlpha();
    U.uEnv.value = s.none; // never sample the map while drawing into it
    const on = U.uEnvOn.value;
    U.uEnvOn.value = 0;
    gl.autoClear = true;
    gl.setClearColor(s.black, 1);
    gl.setRenderTarget(cam.renderTarget, face);
    // in 96 pixels only the signs close by can be told apart
    const off = [];
    for (const c of G.city?.chunks || []) if (c.d > 45) for (const o of c.parts) if (o.visible) off.push(o);
    for (const o of off) o.visible = false;
    gl.render(scene, cam.children[face]);
    for (const o of off) o.visible = true;
    gl.setRenderTarget(prev);
    gl.setClearColor(s.old, alpha);
    gl.autoClear = auto;
    s.filled++;
    U.uEnv.value = cam.renderTarget.texture;
    U.uEnvOn.value = s.filled > 5 ? 1 : on;
  }, 0);
  return null;
}

/**
 * Wet-street mirror. Only emissive geometry is redrawn, against black boxes
 * that stand in for the buildings, so the pass costs a fraction of the scene.
 */
function Reflection({ data, size }) {
  const { gl, scene, camera, size: view } = useThree();

  const proxy = useMemo(() => {
    const list = data.colliders.filter((c) => c[6] === 'b' && c[4] - c[1] > 3);
    const m = new THREE.InstancedMesh(new THREE.BoxGeometry(1, 1, 1), new THREE.MeshBasicMaterial({ color: 0x000000 }), list.length);
    const o = new THREE.Object3D();
    list.forEach((c, i) => {
      o.position.set((c[0] + c[3]) / 2, (c[1] + c[4]) / 2, (c[2] + c[5]) / 2);
      o.scale.set(c[3] - c[0] - 0.9, c[4] - c[1], c[5] - c[2] - 0.9);
      o.updateMatrix();
      m.setMatrixAt(i, o.matrix);
    });
    m.layers.set(REFLECT);
    m.frustumCulled = false;
    return m;
  }, [data]);

  const rig = useMemo(() => {
    const rt = new THREE.WebGLRenderTarget(4, 4, { type: THREE.HalfFloatType, generateMipmaps: false });
    const cam = new THREE.PerspectiveCamera();
    cam.layers.set(REFLECT);
    U.uReflect.value = rt.texture;
    return { rt, cam, rot: new THREE.Matrix4(), look: new THREE.Vector3(), black: new THREE.Color(0), old: new THREE.Color(), n: 0 };
  }, []);

  useEffect(() => {
    const a = view.width / Math.max(1, view.height);
    rig.rt.setSize(Math.round(a > 1 ? size : size * a), Math.round(a > 1 ? size / a : size));
  }, [rig, size, view.width, view.height]);
  useEffect(() => () => rig.rt.dispose(), [rig]);

  useFrame(() => {
    const y = camera.position.y;
    const on = THREE.MathUtils.clamp((52 - y) / 14, 0, 1);
    U.uReflectOn.value = on;
    if (on <= 0 || paused()) return;
    if (size < 400 && rig.n++ % 2) return; // half rate on weak devices
    const { cam, rot, look, rt } = rig;
    camera.updateMatrixWorld();
    rot.extractRotation(camera.matrixWorld);
    cam.position.set(camera.position.x, -y, camera.position.z);
    look.set(0, 0, -1).applyMatrix4(rot).add(camera.position);
    look.y *= -1;
    cam.up.set(0, 1, 0).applyMatrix4(rot);
    cam.up.y *= -1;
    cam.up.negate();
    cam.lookAt(look);
    cam.updateMatrixWorld();
    cam.fov = camera.fov;
    cam.aspect = camera.aspect;
    cam.near = camera.near;
    cam.far = size < 400 ? 90 : 260; // weak devices mirror the near street only
    cam.updateProjectionMatrix();
    U.uReflectMatrix.value.set(0.5, 0, 0, 0.5, 0, 0.5, 0, 0.5, 0, 0, 0.5, 0.5, 0, 0, 0, 1).multiply(cam.projectionMatrix).multiply(cam.matrixWorldInverse);

    const prev = gl.getRenderTarget();
    const tone = gl.toneMapping;
    const auto = gl.autoClear;
    gl.getClearColor(rig.old);
    const alpha = gl.getClearAlpha();
    gl.toneMapping = THREE.NoToneMapping;
    gl.autoClear = true;
    gl.setClearColor(rig.black, 1);
    gl.setRenderTarget(rt);
    gl.render(scene, cam);
    gl.setRenderTarget(prev);
    gl.setClearColor(rig.old, alpha);
    gl.toneMapping = tone;
    gl.autoClear = auto;
  }, 0);

  return <primitive object={proxy} />;
}
