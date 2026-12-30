# TASK-008 — Swing & Interaction

**Status:** DONE (2026-12-28) — see `04_World/Build_Log.md`.
**Depends on:** TASK-005, TASK-006
**Spec(s):** `05_Specifications/06_Interaction_System.md`

## Goal
Implement the scripted swing, landing, and the first clickable
interaction.

## Steps
1. Author the swing spline (Catmull-Rom) from rooftop departure to
   main-street landing point.
2. Blend the swing animation clip with spline motion on the character.
3. Draw the web-line from hand to an off-screen anchor during the swing.
4. Implement landing → idle → look-toward-building state.
5. Implement raycast click detection on the designated building; reveal
   an info panel (reusing hologram visual language) on click.

## Verification
- Playwright: scripted scroll through the full swing, screenshot at
  launch/mid-arc/landing.
- Playwright: simulate a click on the building's screen coordinates,
  assert the info panel becomes visible.
- Manual check: swing arc reads as physically plausible, not floaty
  (per `Design_Language.md`) — log as Known Issue if not, don't silently
  ship it.

## On completion
Update `Progress.md`, `Build_Log.md`.
