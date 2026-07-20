# Spec: Rooftop Environment

**Covers task(s):** TASK-002, TASK-003

## Intent
The opening establishing environment — where the character sits at the
start, and where the backflip/dive begins.

## Requirements
- Built from the modular building kit (`02_Standards/Geometry_Standards.md`).
- One or two "hero" near-camera buildings/ledges the character sits on,
  with visible detail; the rest of the skyline is instanced/merged
  background per the draw-call budget.
- Baked lighting: cool blue ambient, warm amber window-glow emissive on a
  subset of background windows (not all — visual variety, and cheaper).
- Reference mood: blue-toned aerial night skyline (density, glow) +
  painted rooftop-street view (color grading, atmosphere) — both supplied
  by the project owner as visual reference.
- Must support a camera path that starts to the character's left and ends
  behind/over their shoulder without clipping through geometry.
- Must support the backflip/dive camera transition (character leaves the
  ledge, camera follows down past the building facade).

## Out of scope for this spec
Interior detail, street-level geometry directly below the rooftop (that's
part of the swing/landing scene, spec 06), daytime lighting variant.
