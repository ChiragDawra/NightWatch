# Spec: Camera Choreography

**Covers task(s):** TASK-006

## Intent
The camera is a character in this experience — its movement must read as
directed and intentional, per `01_Knowledge/Design_Language.md`'s camera
language rule (slow for establishing, fast for action).

## Sequence (Phase 1 scope)
1. **Open:** camera positioned to the character's left, wide establishing
   framing of the rooftop + skyline.
2. **Orbit:** slow cinematic move from left side to behind/over the
   character's shoulder. Auto-plays once on load (not scroll-driven) —
   matches "opening animation" framing from the original brief.
3. **Focus rack:** shallow depth-of-field shift as the hologram appears,
   drawing eye from environment to the UI panel.
4. **Scroll-driven:** from here, camera state advances with scroll
   position (`useScroll`/ScrollTrigger progress drives the Theatre.js
   sequence position, or the GSAP-fallback timeline position).
5. **Backflip/dive:** camera follows the character's fall with added
   motion blur and background blur (~45% per original brief), fast pacing.
6. **Swing:** camera trails the character along the swing spline,
   settling into a steadier framing as they land.

## Technical approach
Theatre.js sequence bound to scroll progress via
`sheet.sequence.position = scroll.offset * sequenceLength` inside
`useFrame`, per `02_Standards/Web_Pipeline.md`. If this proves unworkable
under deadline, the approved fallback is a GSAP timeline directly
animating camera position/lookAt — log the switch as an Architecture
Decision if taken.
