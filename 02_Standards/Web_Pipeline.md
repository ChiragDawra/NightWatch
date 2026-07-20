# Web Pipeline (runtime stack)

- **Bundler:** Vite.
- **3D runtime:** React Three Fiber + @react-three/drei.
- **Cinematic camera:** Theatre.js (`@theatre/core`, `@theatre/r3f`) bound
  to scroll progress via GSAP ScrollTrigger. If Theatre.js proves too
  fiddly under deadline, the approved fallback is a GSAP timeline driving
  camera position/lookAt directly — see
  `07_Libraries/Research/NightWatch_Portfolio_Research_Report.md` §Caveats.
- **Post-processing:** @react-three/postprocessing — Bloom only in Phase 1
  (needed for hologram + window glow). No other post effects unless a
  spec calls for them.
- **Animation state:** `useAnimations` from drei, actions cross-faded via
  `.crossFadeTo()`, driven by a Zustand narrative-state store (which beat
  of the sequence is currently active).
- **Audio:** Howler.js for wind/traffic ambience and the Jarvis beep
  one-shot.
- **Draco / KTX2 decoding:** decoders run in a Web Worker (drei's
  `useGLTF` supports this via `useGLTF.setDecoderPath`) so decode never
  blocks the main thread.
- **Testing:** Playwright, with WebGL canvas screenshot comparison
  (`toHaveScreenshot`, `maxDiffPixelRatio ~0.02`) and
  `renderer.info.render.calls` / FPS assertions. See
  `03_Production/Definition_of_Done.md`.
