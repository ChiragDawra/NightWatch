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
3. **Mark materials unlit:** `node project/scripts/make_unlit.mjs <file.glb>`.
   Blender exports standard PBR materials. With zero real-time lights in
   the scene — which `Performance_Budgets.md` mandates on mobile — a PBR
   material renders black and the baked lighting is invisible. glTF has no
   vertex-colour emission channel (COLOR_0 multiplies baseColor only), so
   `KHR_materials_unlit` is what makes `baseColor * COLOR_0` the final
   shaded result. This step is not optional; skipping it ships a black
   city. Discovered in TASK-003.
4. **Compress textures with `gltf-transform` (free CLI, Node-based).**
   Convert embedded/referenced textures to KTX2/Basis.
   **Do not use the bare `gltf-transform optimize` command** — it runs
   `simplify` as part of its pipeline and silently decimates geometry,
   invalidating the triangle counts the task just verified. Use a targeted
   texture command, or pass `--simplify false`.
   Requires the Khronos `ktx` CLI (KTX-Software) on PATH. There is no
   Homebrew formula for it, so it has to be fetched from the KTX-Software
   releases. Verify the output opens correctly
   (`gltf-transform inspect output.glb`) before treating the task as done.
5. **Place the final .glb** in `project/public/models/` following
   `Naming_Conventions.md`.
6. **Preload critical assets** in the app entry point using
   `<link rel="preload" as="fetch" crossorigin>` for the rooftop scene's
   GLB specifically — it's the first thing the visitor sees and must not
   wait behind other assets.
7. **Log the export** in `04_World/Build_Log.md`: source .blend file,
   output .glb, file size before/after compression, triangle/draw-call
   count as reported by the Playwright harness once imported.
