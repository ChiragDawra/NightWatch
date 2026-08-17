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
- **Two exceptions** to "no real-time shaders":
  1. **Hologram material** — needs a live Fresnel + scanline shader to read
     as an active interface. Scope this shader tightly to the hologram
     panel only.
  2. **Comic-book post chain** (ADR-001) — a fullscreen halftone +
     chromatic aberration + ink-outline pass applied to the whole frame.
     Costs fill rate rather than draw calls. Must be benchmarked on mobile
     in TASK-009; degrade order if over budget is chromatic aberration
     first, then halftone, keeping outlines.
  Neither exception licenses per-object real-time shading — individual
  meshes stay baked/unlit/matcap as above.
- **Texture format:** author in PNG in Blender; export pipeline converts to
  KTX2/Basis for runtime (see `Export_Pipeline.md`). Never ship raw PNG in
  production build.
