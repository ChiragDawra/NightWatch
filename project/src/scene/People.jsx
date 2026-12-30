import { useEffect, useMemo, useState } from 'react';
import * as THREE from 'three';
import { G, asset } from '../game/runtime.js';
import { People as Crowd, TEXELS, unpack } from '../game/people.js';
import { PEOPLE } from '../content.js';
import { peopleMaterial } from '../shaders/materials.js';

const m = new THREE.Matrix4();

/** One level of detail of one look, as BatchedMesh wants it. */
function geometry(l) {
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(l.pos, 4, true));
  g.setAttribute('normal', new THREE.BufferAttribute(l.nor, 4, true));
  g.setAttribute('aTone', new THREE.BufferAttribute(l.tone, 2));
  g.setAttribute('aJoint', new THREE.BufferAttribute(l.joint, 4));
  g.setAttribute('aWeight', new THREE.BufferAttribute(l.weight, 4, true));
  g.setIndex(new THREE.BufferAttribute(l.index, 1));
  // the vertices are packed and still in the rest pose: say how far they reach
  g.boundingSphere = new THREE.Sphere(new THREE.Vector3(0, 1.1, 0), 1.35);
  g.boundingBox = new THREE.Box3(new THREE.Vector3(-0.9, 0, -0.9), new THREE.Vector3(0.9, 2.4, 0.9));
  return g;
}

/** Draws every person in one call: a mesh each, and a row of bones each. */
class Stage {
  constructor(pack, count, high) {
    const sum = (k) => pack.looks.reduce((n, l) => n + l.lods.reduce((a, q) => a + q[k], 0), 0);
    this.row = TEXELS * 4;
    this.data = new Float32Array(this.row * count);
    this.tex = new THREE.DataTexture(this.data, TEXELS, count, THREE.RGBAFormat, THREE.FloatType);
    this.mesh = new THREE.BatchedMesh(count, sum('v'), sum('i'), peopleMaterial(this.tex, high));
    this.ids = pack.looks.map((l) => l.lods.map((q) => this.mesh.addGeometry(geometry(q))));
    for (let i = 0; i < count; i++) this.mesh.addInstance(this.ids[0][2]);
    this.mesh.name = 'People';
    this.mesh.frustumCulled = false; // each person is culled alone
  }

  move(i, x, y, z) {
    this.mesh.setMatrixAt(i, m.makeTranslation(x, y, z));
  }

  show(i, on) {
    this.mesh.setVisibleAt(i, on);
  }

  level(i, look, lod) {
    this.mesh.setGeometryIdAt(i, this.ids[look][lod]);
  }

  dispose() {
    this.mesh.material.dispose();
    this.mesh.dispose();
    this.tex.dispose();
  }
}

/** The people of the city arrive after the title shows; nothing waits for them. */
export function People({ tier }) {
  const [pack, setPack] = useState(null);
  useEffect(() => {
    let live = true;
    fetch(asset('models/people.bin'))
      .then((r) => (r.ok ? r.arrayBuffer() : Promise.reject(new Error(`people.bin ${r.status}`))))
      .then((b) => live && setPack(unpack(b)))
      .catch((e) => console.warn('The streets stay empty:', e.message));
    return () => {
      live = false;
    };
  }, []);

  const stage = useMemo(() => pack && new Stage(pack, PEOPLE.length + tier.people, tier.name === 'high'), [pack, tier]);
  useEffect(() => {
    if (!stage) return undefined;
    // Street has built its part by now: effects run after the whole commit
    G.people = new Crowd(pack, G.world, G.props, G.batch, stage, tier);
    return () => {
      G.people = G.talk = null;
      stage.dispose();
    };
  }, [stage, pack, tier]);

  return stage && <primitive object={stage.mesh} />;
}
