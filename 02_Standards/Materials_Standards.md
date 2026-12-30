# Materials Standards

- **Baked, not real-time, by default.** Ambient occlusion, contact shadows,
  and window-glow are baked into vertex colors or a texture atlas in
  Blender and exported as unlit/emissive materials. See
  `01_Knowledge/Art_Direction.md` and the Bruno Simon matcap approach
  documented in `07_Libraries/Research/`.
- **Matcap materials** for the character and hero buildings where a sense
  of form/shading is needed without a real light — cheap and consistent.
- **One shared material per surface type** — one "building facade" material
  reused (with different texture-atlas UVs) across all buildings, not a
  unique material per building. Keeps draw calls and shader compiles low.
- **Surface detail over baked light (ADR-007).** The city shader reads one
  shared texture array of tiling surface sets (colour, normal, roughness,
  occlusion) in world space. The surface is chosen per vertex, so the whole
  city stays one material.
- **What the city shader adds per surface (ADR-009, ADR-010):** panel joints,
  form ties, rain runs and soot on walls; roofing felt above street level;
  leaves on foliage; a weave on debris netting. New surfaces go through the
  same id (`S_*` in `assets/blender/city_core.py`, 16 at most), never through
  a new material.
- **Wetness and gloss follow the surface.** Asphalt mirrors in puddles only,
  lawns and tar do not mirror, and no wall is glossy because it rains.
- **Exceptions** to "no real-time shaders": the hologram panel, the
  fullscreen film pass, and the hero and cars, which are lit live.
- **Texture format:** author in PNG in Blender; export pipeline converts to
  KTX2/Basis for runtime (see `Export_Pipeline.md`). Never ship raw PNG in
  production build.
