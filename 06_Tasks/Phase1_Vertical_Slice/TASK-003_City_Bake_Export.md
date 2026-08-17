# TASK-003 — City Bake & Export

**Status:** DONE (2026-08-17) — see `04_World/Build_Log.md`.
Baked via `assets/blender/bake_and_export.py`; unlit pass via
`project/scripts/make_unlit.mjs`. Verified by
`project/tests/task-003-city.spec.js` (2/2). KTX2 step deferred — ISS-005.
**Depends on:** TASK-002
**Spec(s):** `02_Standards/Export_Pipeline.md`,
`02_Standards/Materials_Standards.md`,
`02_Standards/Performance_Budgets.md`

## Goal
Bake lighting into both scenes and export web-ready, compressed GLBs
within the performance budget.

## Steps
1. Bake AO + window-glow emissive to texture atlases per
   `Materials_Standards.md`.
2. Apply baked/matcap materials, remove any real-time lights from the
   export scope.
3. Export both scenes as .glb with Draco compression per
   `Export_Pipeline.md` steps 1-2.
4. Run `gltf-transform` to convert textures to KTX2 per step 3.
5. Place outputs in `project/public/models/` per `Naming_Conventions.md`.

## Verification
- Playwright test imports both GLBs in a minimal scene and asserts:
  draw calls < budget (desktop figures from `Performance_Budgets.md`),
  triangle count < budget, file size post-compression logged.
- Visual screenshot of each imported scene compared against the Blender
  viewport screenshot from TASK-002 — should match closely (baked
  lighting should look the same in-engine as in Blender).

## Fallback trigger
If either budget is missed here, apply the Day-2 fallback from
`03_Production/Roadmap.md` (flatten skyline further, cut second swing
zone from scope) before proceeding to TASK-004.

## On completion
Update `Asset_Registry.md` with final stats, `Progress.md`, `Build_Log.md`.
