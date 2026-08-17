# Web Pipeline (runtime stack)

- **Bundler:** Vite.
- **3D runtime:** React Three Fiber + @react-three/drei.
- **Cinematic camera:** Theatre.js (`@theatre/core`, `@theatre/r3f`) bound
  to scroll progress via GSAP ScrollTrigger. If Theatre.js proves too
  fiddly under deadline, the approved fallback is a GSAP timeline driving
  camera position/lookAt directly — see
  `07_Libraries/Research/NightWatch_Portfolio_Research_Report.md` §Caveats.
- **Post-processing:** @react-three/postprocessing. Phase 1 chain is
  Bloom (hologram + window glow) plus the comic-book pass from ADR-001 —
  halftone, chromatic aberration, and depth/normal ink outlines. No other
  post effects unless a spec calls for them. Degrade order if TASK-009
  misses the mobile frame budget: chromatic aberration first, then
  halftone, keeping outlines and Bloom.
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
