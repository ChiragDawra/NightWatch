# Architecture Decisions

Log of any decision that changes something set in `02_Standards/` or
`07_Libraries/Research/` — e.g. switching Theatre.js for a GSAP-only
camera approach, or relaxing a performance budget. Never make this change
silently inside a task; log it here first.

## Format
```
### ADR-00X — <short title>
**Date:** YYYY-MM-DD
**Context:** why the original approach didn't work
**Decision:** what changed
**Consequence:** what this affects downstream
```

---

### ADR-001 — Comic-book render style over painted-moody
**Date:** 2026-08-17
**Context:** `01_Knowledge/Design_Language.md` specified a mood "closer to
the moody blue skyline reference and the rainy-street reference than to a
bright, saturated comic-book look." The project owner reviewed this and
chose the comic-book direction instead. Art direction is owner-set and not
agent-inventable (`CLAUDE.md` §4), so the written docs were wrong, not the
request.
**Decision:** Phase 1 adopts a stylized comic-book render: halftone/ben-day
shading, chromatic aberration, and ink edge outlines, over the existing
cool-blue night palette. Implemented as a runtime post-processing chain in
R3F, not as per-material Blender shaders — this keeps the baked-lighting
and shared-material rules in `02_Standards/Materials_Standards.md` intact.
Palette anchors (cool blues, warm amber windows, cyan reserved for UI) are
unchanged; only the rendering treatment changes.
**Consequence:**
- `01_Knowledge/Design_Language.md` and `01_Knowledge/Art_Direction.md`
  amended to match.
- `02_Standards/Materials_Standards.md` "hologram is the one exception to
  no real-time shaders" is no longer accurate — a second exception now
  exists for the fullscreen post chain. Amended.
- New cost is **fill rate, not draw calls.** `Performance_Budgets.md`
  draw-call and triangle caps are unaffected; the risk moves to fragment
  throughput on the mid-range laptop and phone targets named in
  `01_Knowledge/Technical_Constraints.md`. Mobile is the exposure.
- TASK-009 (Performance Pass) must benchmark the post chain on mobile
  specifically. If it misses the frame-rate budget, drop chromatic
  aberration first, then halftone, keeping ink outlines — outlines carry
  most of the comic read at the lowest cost.
- Ink outlines to be derived from a depth/normal edge pass, not
  inverted-hull geometry, which would duplicate every silhouette mesh and
  put the triangle ceiling at risk.
- Owner separately chose fully smooth 24/60fps animation (not stepped/on
  twos). The comic look is therefore carried entirely by rendering, not by
  motion timing.
- **Amended 2026-08-17 (during TASK-003):** `02_Standards/Web_Pipeline.md`
  also specified "Bloom only in Phase 1 — no other post effects," which
  this ADR contradicts. Missed on the first pass; now amended to name the
  Bloom + comic chain explicitly with the same degrade order.
