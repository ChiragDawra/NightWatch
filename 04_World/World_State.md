# World State

**Last updated:** 2026-07-20
**Current phase:** Phase 1 — Vertical Slice (in progress, TASK-001 done)

## What exists right now
Runtime scaffold is live in `project/`: Vite + React 18 + R3F v8 with all
Phase 1 libraries installed (drei, gsap, Theatre.js core+r3f, zustand,
howler, postprocessing). Draco decoder self-hosted at `public/draco/`.
Zustand narrative store (`src/store/narrativeStore.js`) holds Phase 1
beats 1-8. Playwright verification harness passes: canvas non-blank check,
draw-call/FPS reads via `window.__nightwatch`, zero console errors.
Placeholder scene only (one cube) — no real content yet.

## Scenes
- Rooftop: not built
- Main street / landing zone: not built

## Character
- Model/rig: not built
- Animations: not sourced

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
