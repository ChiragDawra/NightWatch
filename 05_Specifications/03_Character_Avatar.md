# Spec: Character / Avatar

**Covers task(s):** TASK-004

## Intent
The original, IP-safe playable-feeling avatar the visitor watches move
through the sequence.

## Requirements
- Design per `01_Knowledge/Art_Direction.md` — original silhouette, mask,
  costume pattern, and NightWatch blue/cyan palette. No Spider-Man name,
  web-pattern texture, or red/blue costume.
- Rig must support: idle-sit, stand-up, backflip, falling/diving pose,
  swing pose(s), landing pose.
- Animation sourcing: Mixamo auto-rig + stock clips as the base (free,
  fast); hand-adjust in Blender only where a clip doesn't match the
  intended weight/timing (see `01_Knowledge/Design_Language.md` — action
  beats should read as fast/weighty, not floaty).
- Poly budget per `02_Standards/Geometry_Standards.md` (10k-20k tris).

## Fallback
If a fully custom model isn't rig-ready in time (see Roadmap.md Day 3
fallback), use a CC0 Quaternius base mesh reskinned with the NightWatch
palette and a simple mask/pattern overlay rather than blocking the week.
