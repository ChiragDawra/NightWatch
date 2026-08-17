# TASK-002 — City Blockout (Blender)

**Status:** DONE (2026-08-17) — see `04_World/Build_Log.md`.
Built via `assets/blender/build_city_blockout.py` → `assets/blender/NightWatch.blend`.
Evidence: `assets/blender/previews/TASK-002_*.png`.
**Depends on:** TASK-001
**Spec(s):** `05_Specifications/01_Environment_Rooftop.md`,
`05_Specifications/02_Environment_MainStreet.md`,
`02_Standards/Geometry_Standards.md`,
`02_Standards/Collections_Standards.md`

## Goal
Build the modular building kit and assemble both Phase 1 scenes
(rooftop, main street) in Blender, matching the naming/collection
standards, within the poly budget.

## Steps
1. Model 4-6 kit pieces (`SM_Kit_*`) per `Geometry_Standards.md`.
2. Assemble rooftop scene in `COL_RoofTop`: hero building(s) + ledge the
   character sits on, background skyline via instancing.
3. Assemble main-street scene in `COL_MainStreet`: wider street, one
   building flagged as the future clickable target, instanced skyline.
4. Organize collections exactly per `Collections_Standards.md`.
5. Check triangle counts per building tier against
   `Geometry_Standards.md` budgets before moving to baking.

## Verification
- Blend file's outliner matches the `Collections_Standards.md` structure.
- Triangle count per object logged and within budget (screenshot of
  Blender stats overlay as evidence).
- Both scenes visually match the reference mood images (rooftop: blue
  aerial density + painted rooftop-street atmosphere; main street: wide
  skyscraper sightlines) — side-by-side comparison screenshot as evidence.

## On completion
Update `04_World/Progress.md`, `Asset_Registry.md` (draft entries, stats
finalized after export in TASK-003), log in `Build_Log.md`.
