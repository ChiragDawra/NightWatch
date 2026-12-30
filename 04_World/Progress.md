# Progress

Checklist mirrors `06_Tasks/00_Task_Index.md`. Status values: TODO,
IN PROGRESS, VERIFYING, DONE, BLOCKED.

- [x] TASK-001 Project Scaffold — DONE (2026-07-20)
- [x] TASK-002 City Blockout (Blender) — DONE (2026-08-17)
- [x] TASK-003 City Bake & Export — DONE (2026-08-17), KTX2 step deferred (ISS-005)
- [ ] TASK-004 Character Model & Rig — VERIFYING: replaced by a new avatar with 26 clips that play in the browser; owner side-by-side check still open (ISS-007)
- [x] TASK-005 Import Pipeline (R3F) — DONE (2026-12-28): the city and avatar load in `project/src/scene/`
- [x] TASK-006 Camera Choreography — DONE (2026-12-28): `project/src/game/cinematic.js` and `camera.js`
- [x] TASK-007 Hologram UI & Audio — DONE (2026-12-28): hologram in `project/src/scene/Landmarks.jsx`, synthesised sound (ADR-006)
- [x] TASK-008 Swing & Interaction — DONE (2026-12-28): `project/src/game/player.js`
- [x] TASK-009 Performance Pass — DONE (2026-12-28): measured by `project/tests/game.spec.js`
- [ ] TASK-010 Deploy — VERIFYING: `main` is live at https://chiragdawra.vercel.app; the check on a real phone is still open

## 2026-12-27 — Phase 3 cinematic upgrade (ADR-007), done 2026-12-28
- Done: new avatar (`assets/blender/build_hero.py`, 45,869 tris, 2K and 1K texture sets), 25 clips (`hero_motion.py`; walk, jog, run, stop, leap, soft landing and backflip from CMU motion capture), GGX avatar shader lit by nearby lamps and signs, speed-blended gaits, twisted web line, ink outlines and halftone removed.
- City geometry, scanned surfaces, light, wet streets, traffic and quality tiers followed under Phase 4.

## 2026-12-30 — Phase 4 continued: Midtown rebuild (ADR-009) and visual fidelity (ADR-010), done
- Done: eight walk-in project buildings, 28 exhibits, subway travel, seven roofs, people and conversations, seven vehicle models, street technology, project video support, final bake, budgets met on both tiers, Playwright 23 of 23. Details and the file list are in `Build_Log.md`.
- Open: no project recordings exist yet (`project/README.md`, "Project videos"); the avatar's side-by-side check (ISS-007); the live site on a real phone (TASK-010).
- Afterwards: cape removed and the avatar's walk, run, sprint, climb and wall sprint rebuilt (ADR-011).
