# TASK-006 — Camera Choreography

**Status:** DONE (2026-12-28) — see `04_World/Build_Log.md`.
**Depends on:** TASK-005
**Spec(s):** `05_Specifications/04_Camera_Cinematics.md`

## Goal
Implement the intro orbit and scroll-driven camera sequence per spec 04.

## Steps
1. Build the Theatre.js sequence for the intro orbit (left-of-character
   → over-the-shoulder), auto-playing on load.
2. Bind subsequent camera states to scroll progress
   (`useScroll`/ScrollTrigger → sequence position).
3. Implement the focus-rack depth-of-field shift timed to the hologram
   appearing (coordinate with TASK-007 once that exists — stub the
   trigger point for now if built first).
4. If Theatre.js proves unworkable within a reasonable time-box, switch
   to the GSAP-timeline fallback per `Web_Pipeline.md` and log an
   Architecture Decision.

## Verification
- Playwright: scripted scroll through the sequence, screenshot at 3-4
  key points (start, mid-orbit, over-shoulder settled) compared against
  expected framing.
- Manual/subjective check against `Design_Language.md`'s camera language
  rule (slow for establishing) — log as a Known Issue if it doesn't feel
  right even though it's technically passing.

## On completion
Update `Progress.md`, `Build_Log.md`.
