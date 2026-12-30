import { Suspense, useRef } from 'react';
import { Canvas, useFrame, useThree } from '@react-three/fiber';
import { useGLTF } from '@react-three/drei';
import { VerifyScene } from './VerifyScene.jsx';

useGLTF.setDecoderPath(`${import.meta.env.BASE_URL}draco/`);

// Renderer stats and a rolling FPS counter for the Playwright harness.
function StatsBridge() {
  const { gl } = useThree();
  const frames = useRef(0);
  const last = useRef(performance.now());
  useFrame(() => {
    frames.current += 1;
    const now = performance.now();
    const elapsed = now - last.current;
    if (elapsed >= 1000) {
      window.__nightwatch = {
        ...window.__nightwatch,
        fps: (frames.current * 1000) / elapsed,
        drawCalls: gl.info.render.calls,
        triangles: gl.info.render.triangles,
        ready: true,
      };
      frames.current = 0;
      last.current = now;
    }
  });
  return null;
}

export default function VerifyApp({ which }) {
  return (
    // The city block spans roughly +/-150 m with a skyline ring to ~145 m, so
    // this camera sits outside that ring and looks back in.
    // preserveDrawingBuffer: the harness reads pixels back from the canvas.
    <Canvas camera={{ position: [250, 175, 285], fov: 40, near: 1, far: 3000 }} gl={{ preserveDrawingBuffer: true }} style={{ position: 'fixed', inset: 0 }}>
      <color attach="background" args={['#05060a']} />
      <Suspense fallback={null}>
        <VerifyScene which={which} />
      </Suspense>
      <StatsBridge />
    </Canvas>
  );
}
