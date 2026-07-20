# Technical Constraints

- **No budget for paid assets, plugins, or services.** Every tool in the
  stack must be free/open-source (Blender, R3F, GSAP free tier, Theatre.js
  core, Mixamo, gltf-transform). If a task seems to require a paid tool,
  stop and find a free alternative before proceeding.
- **Solo developer + one AI agent.** No parallel human contributors this
  week — tasks are sequential, not parallelized across people.
- **One week, hard deadline.** See `03_Production/Roadmap.md` for the
  day-by-day plan and the fallback triggers if a day's benchmark is missed.
- **Target hardware:** must run acceptably on a mid-range laptop (integrated
  or entry discrete GPU) and a modern phone browser. It does not need to
  target the lowest-end devices in Phase 1, but must not assume a
  high-end discrete GPU.
- **Detailed performance budgets** (draw calls, triangle counts, texture
  sizes) live in `02_Standards/Performance_Budgets.md` — this file states
  the constraint exists; that file states the numbers.
