# Performance Budgets (hard numbers)

Source: `07_Libraries/Research/NightWatch_Portfolio_Research_Report.md`.
These are enforced automatically by the Playwright verification harness
(see `03_Production/Definition_of_Done.md`) — a task that exceeds these
does not pass verification, no exceptions without an explicit Architecture
Decision logged in `04_World/Architecture_Decisions.md`.

| Metric | Desktop budget | Mobile budget |
|---|---|---|
| Draw calls | < 100 | < 50 |
| Scene triangles (visible) | < 500k | < 250k |
| Texture VRAM footprint | reasonable for 2048px atlas set | 1024px atlas set |
| Target frame rate | 60fps | 30-60fps |
| First meaningful paint (rooftop scene visible) | < 1.5s on broadband | < 3s on 4G |
| Real-time lights, world | 0 | 0 |
| Real-time lights, hero and cars only (ADR-007) | up to 4 | up to 2 |

## Measured 2026-12-30 (M1 MacBook, Brave; highest value seen in any run)
Each spot counts its busiest frame out of 30, because reflections are redrawn
on some frames only. Earlier tables sampled one frame.

| Metric | High tier, 1280 x 720 | Low tier, 740 x 360 |
|---|---|---|
| Draw calls | 81 | 47 |
| Visible triangles | 486k | 232k |
| Frame rate | 60 | 60 |
| Loaded before the title, at 50 Mbit/s | 12.9 MB in 2.9 s | 7.5 MB in 1.9 s |
| Loaded once the whole city is in | 22.2 MB | 10.4 MB (nearest blocks only) |
| Largest single model | 2.6 MB (`people.bin`) | same |

## Enforcement mechanism
- `renderer.info.render.calls` read and asserted in every Playwright scene
  test.
- An in-app dev-only FPS counter, read by Playwright during a scripted
  camera move, asserted against the target.
- Bundle/asset size checked against a budget in the build script (fails CI
  if a single GLB exceeds ~3MB post-Draco/KTX2, flags for review if total
  Phase 1 payload exceeds ~15MB).

## Fallback triggers (see Roadmap.md)
If Day 3's city+character benchmark misses this budget, cut the second
swing zone from Phase 1 scope and simplify the skyline to a flat instanced
backdrop before attempting further polish.
