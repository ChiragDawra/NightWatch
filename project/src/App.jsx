import { Suspense, useRef } from 'react';
import { Canvas, useFrame, useThree } from '@react-three/fiber';
import { useGLTF } from '@react-three/drei';
import { VerifyScene } from './VerifyScene.jsx';

// Draco decoder is self-hosted (project/public/draco/), not the CDN default,
// per 05_Specifications/08_Technical_Implementation.md.
useGLTF.setDecoderPath('/draco/');

// Exposes renderer stats + a rolling FPS counter on window for the
// Playwright verification harness. Placeholder scene only — real scenes
// arrive in TASK-002+.
function StatsBridge() {
  const { gl } = useThree();
  const frames = useRef(0);
  const last = useRef(performance.now());

  useFrame(() => {
    frames.current += 1;
    const now = performance.now();
    const elapsed = now - last.current;
    if (elapsed >= 1000) {
      window.__nightwatch = window.__nightwatch || {};
      window.__nightwatch.fps = (frames.current * 1000) / elapsed;
      window.__nightwatch.drawCalls = gl.info.render.calls;
      window.__nightwatch.triangles = gl.info.render.triangles;
      window.__nightwatch.ready = true;
      frames.current = 0;
      last.current = now;
    }
  });

  return null;
}

function PlaceholderScene() {
  return (
    <>
      <mesh>
        <boxGeometry args={[1, 1, 1]} />
        <meshBasicMaterial color="#3f6fb5" />
      </mesh>
    </>
  );
}

export default function App() {
  // ?verify=rooftop|mainstreet swaps in the TASK-003 GLB verification
  // scene. Absent the param this stays the TASK-001 placeholder — the real
  // scene composition lands in TASK-005.
  const verify =
    typeof window !== 'undefined'
      ? new URLSearchParams(window.location.search).get('verify')
      : null;

  // The city block spans roughly +/-150m with a skyline ring out to ~145m,
  // so the verification camera has to sit outside that ring and look back
  // in — inside it, a background block fills the frame.
  const camera = verify
    ? { position: [250, 175, 285], fov: 40, near: 1, far: 3000 }
    : { position: [2, 2, 3], fov: 50 };

  return (
    // preserveDrawingBuffer: the Playwright harness reads pixels back from
    // the canvas for non-blank + screenshot-diff checks.
    <Canvas camera={camera} gl={{ preserveDrawingBuffer: true }}>
      <color attach="background" args={['#05060a']} />
      {verify ? (
        <Suspense fallback={null}>
          <VerifyScene which={verify} />
        </Suspense>
      ) : (
        <PlaceholderScene />
      )}
      <StatsBridge />
    </Canvas>
  );
}
