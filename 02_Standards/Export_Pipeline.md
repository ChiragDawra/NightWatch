# Export Pipeline — Blender to Runtime

1. **Model & bake in Blender.** Build/assemble via the modular kit
   (`Geometry_Standards.md`), bake AO + emissive window-glow to texture
   atlases, apply matcap/baked materials (`Materials_Standards.md`).
2. **Export glTF (.glb) via Blender's built-in exporter.**
   - Format: glTF Binary (.glb).
   - Enable **Draco mesh compression** in the export panel.
   - Include only the relevant `COL_` collection (see
     `Collections_Standards.md`) — never export `COL_Reference` or raw
     `COL_Kit` source pieces.
   - Apply modifiers on export (Array/Boolean must be baked to real
     geometry — Draco can't compress unapplied modifiers).
3. **Compress textures with `gltf-transform` (free CLI, Node-based).**
   Convert embedded/referenced textures to KTX2/Basis. Command pattern:
   `gltf-transform optimize input.glb output.glb --texture-compress ktx2`.
   Verify the output opens correctly (`gltf-transform inspect output.glb`)
   before treating the task as done.
4. **Place the final .glb** in `project/public/models/` following
   `Naming_Conventions.md`.
5. **Preload critical assets** in the app entry point using
   `<link rel="preload" as="fetch" crossorigin>` for the rooftop scene's
   GLB specifically — it's the first thing the visitor sees and must not
   wait behind other assets.
6. **Log the export** in `04_World/Build_Log.md`: source .blend file,
   output .glb, file size before/after compression, triangle/draw-call
   count as reported by the Playwright harness once imported.
