# Spec: Swing & Interaction System

**Covers task(s):** TASK-008

## Intent
The scripted first swing, landing, and the visitor's first real
interaction (clicking a building).

## Requirements
- **Swing is scripted, not physics-simulated**, in Phase 1 — character
  and camera follow a Catmull-Rom spline authored to feel like a real
  swing arc (per `01_Knowledge/Principles.md`, reuse/simplicity over
  building rope physics this week). A web-line drawn from hand to an
  off-screen anchor point sells the illusion.
- Swing clip (from Mixamo, adapted) plays on the character rig, blended
  with the spline motion so the character's body pose matches the arc's
  physical logic (leading with the swing direction, etc.).
- **Landing:** character settles into a stand/idle pose at the landing
  point in the main-street scene.
- **Look-and-wait:** after landing, character orients toward the
  designated clickable building; scene idles here waiting for input — no
  auto-advance.
- **Click interaction:** raycast on the building mesh; on click, reveal an
  info panel (reuse the hologram visual language from spec 05 for
  consistency) with "what this is about" content, supplied by the project
  owner.

## Out of scope for this spec
The second swing zone, the wanted board, and anything past the first
click reveal — all Phase 2.
