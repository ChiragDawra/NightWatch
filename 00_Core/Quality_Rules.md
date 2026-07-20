# Quality Rules

- **Baked over real-time.** Lighting, shadows, and ambient occlusion are
  baked in Blender unless a spec explicitly calls for real-time (it won't,
  in Phase 1). This is a proven pattern (see research report) and is the
  main reason a solo dev can hit 60fps in a week.
- **Instanced over unique.** Repeated geometry (windows, buildings, props)
  must use instancing or merged geometry. Never let draw calls scale with
  visible object count — see `02_Standards/Performance_Budgets.md`.
- **Original over derivative.** The character must be visually distinct
  from Spider-Man at a glance — different mask, palette, costume pattern.
  This is a hard legal constraint, not a style suggestion.
- **Small tasks over big ones.** If a task file would take more than
  ~half a day of focused work, it's too big — split it before starting.
- **Documentation follows implementation, not the reverse.** Don't write
  specs for systems that aren't being built this week. Update
  `04_World/` docs as you go; don't pre-write specs for Phase 2 content.
- **No silent scope growth.** If you notice a nice-to-have while executing
  a task, log it in `06_Tasks/Phase2_Backlog/BACKLOG.md` and keep going —
  don't build it now.
