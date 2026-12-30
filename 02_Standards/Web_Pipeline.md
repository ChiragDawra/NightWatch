# Web Pipeline (runtime stack)

- **Bundler:** Vite.
- **3D runtime:** React Three Fiber + @react-three/drei.
- **Cinematic camera:** hand-coded timeline in `src/game/cinematic.js`
  (ADR-005). One click or key moves it on; `?skip=1` starts on the street.
- **Post-processing:** `postprocessing` directly, in `src/scene/Effects.jsx`
  (ADR-007): ambient occlusion, bloom, tone map, grade, grain, vignette and
  antialiasing. The low tier drops ambient occlusion first.
- **Animation state:** 26 clips on one skeleton, blended by speed in
  `src/scene/Hero.jsx`. Per-frame state lives in `src/game/runtime.js`;
  Zustand holds only what the interface shows.
- **Audio:** synthesised with Web Audio in `src/game/audio.js`; no sound
  files are shipped (ADR-006).
- **Draco / KTX2 decoding:** decoders run in a Web Worker (drei's
  `useGLTF` supports this via `useGLTF.setDecoderPath`) so decode never
  blocks the main thread.
- **Testing:** Playwright, with WebGL canvas screenshot comparison
  (`toHaveScreenshot`, `maxDiffPixelRatio ~0.02`) and
  `renderer.info.render.calls` / FPS assertions. See
  `03_Production/Definition_of_Done.md`.

## Rebuilding the city

Run in this order; each step reads what the one before it wrote. Blender runs
headless: `Blender -b --factory-startup --python-exit-code 1 --python <script> -- <flags>`.

1. `assets/blender/build_surfaces.py`: scanned surfaces to one texture atlas.
2. `assets/blender/build_rooms.py`: furnished rooms and shops to
   `rooms.webp`. `--only r,c` renders single cells.
3. `assets/blender/build_district.py`: geometry, light bake, window atlas,
   `district.json`, and one GLB per block. `--quick` bakes with fewer samples.
4. `node scripts/build-visibility.mjs` from `project/`: which blocks can be
   seen from where. Needed whenever a building moves or changes height.
5. `assets/blender/build_hero.py`: avatar, its textures and clips, and the
   lighter phone model (`-- --lite` rebuilds only that). Independent
   of the city. `--motion` rebuilds clips only, `--paint` textures only.
6. `assets/blender/build_people.py`: bodies, clothes and walking clips of the
   people in the street, written to `people.bin`. Independent of the city.

`build_district.py` reads its parts from `city_core.py` (light, collision),
`city_parts.py` (ordinary buildings, signs, shelters), `city_landmarks.py` (the
eight project buildings and their roofs), `city_interiors.py` (walk-in rooms),
`city_props.py` (loose objects) and `city_vehicles.py` (the seven vehicles).
`--props` rebuilds `props.glb` alone; `--nobake` checks geometry in seconds.
