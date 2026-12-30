# Design Language

- **Palette:** cool night blues/cyans as the base (see reference image:
  blue-toned aerial city skyline), with warm amber/orange window-light
  accents for contrast, and a signature UI color (cyan/teal) reserved
  exclusively for holographic/HUD elements so they always read as
  "interface," never as "world." Exceptions are listed in ADR-009 and
  ADR-010: Sentinel Tower's edge light, street technology, and the light
  strip on electric cars.
- **Mood:** quiet-before-action. The rooftop opening is calm, slightly
  melancholic, cinematic. The city is cyberpunk New York on a wet night:
  pink, amber, violet and mint neon over cool blue shadow, warm rooms behind
  glass, puddles that carry the signs. Filmic, not comic (ADR-007 replaced
  the ADR-001 treatment). Neon may be saturated; walls, sky and street stay
  dark enough that it reads as light.
- **Paper, not frames.** Portfolio projects are wheat-pasted posters on
  hoardings and corner walls, layered over torn older sheets (ADR-008).
- **UI philosophy:** diegetic where possible. The hologram is an object in
  the world (emitting light, responding to the beep/boot sound), not a flat
  HTML overlay. It powers on and off with an in-world visual metaphor (CRT
  collapse), not a fade.
- **Technology, not decoration.** A hologram or street display earns its place
  by telling something true: a project figure, a direction, a bus time. One
  hologram is open at a time, near the building it belongs to (ADR-010).
- **Impact.** Nothing on the street is scenery. Hitting a post, a car or a
  bin always answers with movement, sound and a small camera kick, scaled to
  how hard the hit was.
- **Camera language:** slow, deliberate moves for establishing beats
  (rooftop orbit); fast, motion-blurred moves for action beats (backflip,
  swing). Never the reverse — a fast establishing shot or a slow action
  shot both break the AAA-game feel.
- **Sound is not optional polish.** Wind, distant traffic, and the Jarvis-
  style beep are load-bearing parts of the experience per the original
  brief and must ship in Phase 1, not be deferred.
