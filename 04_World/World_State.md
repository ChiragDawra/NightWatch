# World State

**Last updated:** 2026-12-19
**Current phase:** Phase 1 — Vertical Slice (in progress, TASK-001 → TASK-003 done)

## What exists right now
Runtime scaffold is live in `project/`: Vite + React 18 + R3F v8 with all
Phase 1 libraries installed (drei, gsap, Theatre.js core+r3f, zustand,
howler, postprocessing). Draco decoder self-hosted at `public/draco/`.
Zustand narrative store (`src/store/narrativeStore.js`) holds Phase 1
beats 1-8. Playwright verification harness passes: canvas non-blank check,
draw-call/FPS reads via `window.__nightwatch`, zero console errors.
Placeholder scene only (one cube) — no real content yet.

## Scenes
- Rooftop: blockout complete in `assets/blender/NightWatch.blend`
  (`COL_RoofTop`, 28,872 tris, ~11 draw calls est.). Two hero towers,
  parapet ledge on hero A's -Y edge with a clear dive line down the facade,
  three rooftop mech units, 34-block skyline ring. **Baked and exported:**
  `project/public/models/rooftop-city-block.glb`, 106 KB, 44 draw calls,
  measured in-engine. Loads correctly in R3F via the TASK-003 verification
  harness; full scene composition still belongs to TASK-005.
- Main street / landing zone: blockout complete (`COL_MainStreet`, 45,816
  tris, ~29 draw calls est.). Two flanking rows of eight mid towers forming
  a 34m street canyon, one clickable target tagged `nw_clickable` /
  `nw_poi_id="poi_001"`, `EMPTY_LandingPoint` anchor at (0, 30, 0), eight
  street posts, 30-block skyline ring. **Baked and exported:**
  `project/public/models/main-street.glb`, 207 KB, 65 draw calls measured.
  Passes the desktop draw-call budget, fails the mobile one — see ISS-002.

## Character
- Model/rig: procedural stand-in `CH_NightWatchAvatar` (faceted helmet,
  visor slit, NightWatch palette, no web pattern), 19-bone armature,
  11,296 tris. Exported to `project/public/models/nightwatch-avatar.glb`
  (140 KB, Draco, `KHR_materials_unlit`). Stand-in only — see ISS-006.
- Animations: six hand-keyed clips on NLA tracks — IdleSit, StandUp,
  Backflip, Dive, Swing, Land (`ANIM_NightWatchAvatar_*`). Verified in
  Blender renders; not yet played in the browser (ISS-007).

## Systems
- Camera choreography: not built
- Hologram UI: not built
- Swing/interaction: not built
- Audio: not built

## Once work begins, this section should read like:
```
## Scenes
- Rooftop: geometry complete, baked, exported (rooftop-city-block.glb,
  340k tris, 62 draw calls — within budget). Imported into R3F, renders
  correctly per TASK-002 verification screenshot.
```
