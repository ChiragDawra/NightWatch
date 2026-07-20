# TASK-001 — Project Scaffold

**Status:** DONE (2026-07-20)
**Depends on:** —
**Spec(s):** `05_Specifications/08_Technical_Implementation.md`

## Goal
Stand up the runtime project and the verification harness before any real
scene work begins — the harness is infrastructure every later task relies
on, so it comes first.

## Steps
1. Scaffold Vite + React project in `project/`.
2. Install: `@react-three/fiber`, `@react-three/drei`, `gsap`,
   `@theatre/core`, `@theatre/r3f`, `zustand`, `howler`,
   `@react-three/postprocessing`.
3. Set up Draco decoder self-hosted (copy decoder files into
   `project/public/draco/`), configure `useGLTF.setDecoderPath`.
4. Set up Playwright: install, configure `playwright.config.js`, write a
   baseline test that loads the app, waits for the canvas to be non-blank,
   and reads `renderer.info.render.calls` + an exposed FPS counter (stub
   these with a placeholder scene for now — real scenes come in later
   tasks).
5. Create the Zustand narrative-state store (`project/src/store/
   narrativeStore.js`) with placeholder beat states matching
   `05_Specifications/00_Overview.md`'s beat list (1-8, Phase 1 scope).
6. Confirm `vite build` produces output with no errors.

## Verification
- `npm run dev` renders a blank canvas with no console errors.
- Playwright baseline test passes: canvas non-blank check, draw-call read
  succeeds (even if the number is trivial on a placeholder scene).
- `vite build` succeeds.
- Screenshot of the running dev app saved as evidence.

## On completion
Update `04_World/Progress.md`, log in `Build_Log.md`, set this file's
Status to DONE.
