import { useEffect } from 'react';
import { useThree } from '@react-three/fiber';
import { useGLTF } from '@react-three/drei';

// TASK-003 verification harness only. Loads one exported GLB in isolation
// so the Playwright test can assert draw calls / triangles / load success
// against 02_Standards/Performance_Budgets.md.
//
// This is NOT the runtime import pipeline — that is TASK-005, which owns
// scene composition, instancing strategy and preloading. Keep this minimal
// so it never becomes the de-facto scene loader.

const MODELS = {
  rooftop: '/models/rooftop-city-block.glb',
  mainstreet: '/models/main-street.glb',
};

export function VerifyScene({ which }) {
  const url = MODELS[which] ?? MODELS.rooftop;
  const { scene } = useGLTF(url);
  const { gl } = useThree();

  useEffect(() => {
    let tris = 0;
    let meshes = 0;
    scene.traverse((o) => {
      if (!o.isMesh) return;
      meshes += 1;
      const g = o.geometry;
      if (g?.index) tris += g.index.count / 3;
      else if (g?.attributes?.position) tris += g.attributes.position.count / 3;
    });
    window.__nightwatch = window.__nightwatch || {};
    window.__nightwatch.model = { url, meshes, geometryTriangles: tris };
    // Leave gl.info.autoReset at its default (true). Disabling it makes
    // render.calls accumulate across every frame, so the harness would
    // read a running total instead of the per-frame draw-call count.
  }, [scene, url, gl]);

  return <primitive object={scene} />;
}

export function preloadVerifyModels() {
  Object.values(MODELS).forEach((u) => useGLTF.preload(u));
}
