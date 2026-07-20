# Spec: Hologram UI

**Covers task(s):** TASK-007

## Intent
A diegetic, sci-fi "about me" interface that appears after the camera
settles behind the character, in the empty right side of the frame.

## Requirements
- **Power-on:** triggered by the camera settling into the over-the-
  shoulder position (end of the intro orbit), accompanied by a short
  "Jarvis-style" beep SFX. Brief flicker-in, not an instant appear.
- **Visual style:** cyan/teal, semi-transparent, scanline + Fresnel glow
  treatment. A ready-made open pattern (e.g. an MIT-licensed holographic
  material shader) is an acceptable starting point per
  `01_Knowledge/Principles.md` ("reuse over creation") — adapt its colors
  to the NightWatch palette rather than building a shader from scratch.
- **Content:** short about-me text/stats — exact copy to be supplied by
  the project owner; do not invent bio content.
- **Power-off:** triggered by the visitor scrolling. Visual metaphor is an
  old CRT TV switching off — a horizontal-line collapse effect, not a
  fade. This is a specific, non-negotiable detail from the original brief.

## Out of scope for this spec
The hologram's Phase 2 reappearance at the higher vantage point (beat 10
in `00_Overview.md`).
