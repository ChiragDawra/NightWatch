# TASK-005 — Import Pipeline (R3F)

**Status:** DONE (2026-12-28) — see `04_World/Build_Log.md`.
**Depends on:** TASK-003, TASK-004
**Spec(s):** `05_Specifications/08_Technical_Implementation.md`

## Goal
Get both scenes and the character rendering together correctly in the
R3F runtime, with animations playable and the narrative-state store
wired to actual scene objects.

## Steps
1. Import rooftop + main-street GLBs via `useGLTF`, confirm draw calls/
   triangle counts match TASK-003's logged numbers (no regression from
   import settings).
2. Import character GLB, wire `useAnimations` to the Zustand narrative
   store so beat changes can trigger animation cross-fades.
3. Implement progressive loading: rooftop scene + character preloaded
   and prioritized; main-street scene lazy-loads during intro orbit.
4. Implement mobile tier detection stub (texture/pixel-ratio reduction
   logic — full tuning happens in TASK-009).

## Verification
- Playwright: full scene (rooftop + character) loads, canvas non-blank,
  draw calls and FPS within `Performance_Budgets.md` desktop targets.
- Manual check: switching narrative-store beat states in dev tools
  correctly cross-fades character animations.
- First-meaningful-paint timing measured and logged against the < 1.5s
  desktop budget.

## On completion
Update `World_State.md` (scenes now exist and render), `Progress.md`,
`Build_Log.md`.
