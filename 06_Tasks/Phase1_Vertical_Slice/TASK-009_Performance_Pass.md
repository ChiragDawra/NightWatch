# TASK-009 — Performance Pass

**Status:** DONE (2026-12-28) — see `04_World/Build_Log.md`.
**Depends on:** TASK-006, TASK-007, TASK-008
**Spec(s):** `02_Standards/Performance_Budgets.md`,
`05_Specifications/08_Technical_Implementation.md`

## Goal
Full-sequence performance validation and mobile fallback tuning across
the assembled Phase 1 experience.

## Steps
1. Run the full sequence end-to-end, measure FPS at every beat (not just
   isolated scenes) — cumulative load (hologram shader + post-processing
   + city + character all active together) can regress numbers that
   passed individually.
2. Tune mobile tier detection: confirm texture/pixel-ratio reduction and
   Bloom-disable actually engage on a simulated low-tier device in
   Playwright.
3. Verify total payload size against the ~15MB Phase 1 budget.
4. Fix any regression found; re-run the full Playwright suite.

## Verification
- Full Playwright suite passes: all budgets in
  `Performance_Budgets.md`, on both a desktop viewport and a simulated
  mobile viewport/device profile.
- First-meaningful-paint measured end-to-end (not just TASK-005's
  isolated measurement) against budget.

## On completion
Update `Progress.md`, `Build_Log.md`. This is the last gate before
TASK-010 Deploy.
