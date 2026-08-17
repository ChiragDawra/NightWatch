import { useRef } from 'react';
import { Canvas, useFrame, useThree } from '@react-three/fiber';
import { useGLTF } from '@react-three/drei';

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
  return (
    // preserveDrawingBuffer: the Playwright harness reads pixels back from
    // the canvas for non-blank + screenshot-diff checks.
    <Canvas
      camera={{ position: [2, 2, 3], fov: 50 }}
      gl={{ preserveDrawingBuffer: true }}
    >
      <color attach="background" args={['#05060a']} />
      <PlaceholderScene />
      <StatsBridge />
    </Canvas>
  );
}
