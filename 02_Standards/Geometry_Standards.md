# Geometry Standards

- **Modular kit, not unique meshes.** The city is built from a small set
  of reusable building-kit pieces (window strip, cornice, rooftop unit,
  base/ground floor) combined via Array/Boolean modifiers in Blender, then
  instanced in the runtime. Target: 4-6 kit pieces covering the whole
  visible block.
- **Poly budgets (triangles, Phase 1 scene):**
  - Hero/near-camera building: 15k-30k tris.
  - Mid-ground building: 3k-8k tris.
  - Background/skyline (instanced or merged): under 1k tris per instance.
  - Character rig: 10k-20k tris (Quaternius-tier base mesh is ~13k — good
    reference point).
  - **Whole visible scene ceiling: ~500k triangles.** If a task's asset
    pushes the running total over this, flag it before proceeding.
- **No modeled interior detail** on buildings the camera won't enter in
  Phase 1 — facade only.
- **Windows are geometry OR texture, not both per building.** Near-camera
  buildings: simple inset geometry + baked emissive texture. Background
  buildings: texture only, flat plane.
