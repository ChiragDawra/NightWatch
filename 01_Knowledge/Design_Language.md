# Design Language

- **Palette:** cool night blues/cyans as the base (see reference image:
  blue-toned aerial city skyline), with warm amber/orange window-light
  accents for contrast, and a signature UI color (cyan/teal) reserved
  exclusively for holographic/HUD elements so they always read as
  "interface," never as "world."
- **Mood:** quiet-before-action. The rooftop opening is calm, slightly
  melancholic, cinematic — drawing on the moody blue skyline reference and
  the rainy-street reference for *palette and atmosphere*, rendered in a
  stylized comic-book treatment (halftone shading, chromatic aberration,
  ink edge outlines). See ADR-001 in `04_World/Architecture_Decisions.md`.
  The comic treatment is a rendering layer over the cool night palette —
  it must not push the scene bright or candy-saturated; the read is
  "moody graphic novel," not "Saturday-morning cartoon."
- **UI philosophy:** diegetic where possible. The hologram is an object in
  the world (emitting light, responding to the beep/boot sound), not a flat
  HTML overlay. It powers on and off with an in-world visual metaphor (CRT
  collapse), not a fade.
- **Camera language:** slow, deliberate moves for establishing beats
  (rooftop orbit); fast, motion-blurred moves for action beats (backflip,
  swing). Never the reverse — a fast establishing shot or a slow action
  shot both break the AAA-game feel.
- **Sound is not optional polish.** Wind, distant traffic, and the Jarvis-
  style beep are load-bearing parts of the experience per the original
  brief and must ship in Phase 1, not be deferred.
