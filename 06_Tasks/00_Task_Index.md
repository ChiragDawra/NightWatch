# Task Index — Phase 1 Vertical Slice

Ordered. Dependencies must show DONE in `04_World/Progress.md` before a
task is picked up. Full task files live in `Phase1_Vertical_Slice/`.

| # | Task | Depends on | Spec(s) |
|---|---|---|---|
| 001 | Project Scaffold | — | 08 |
| 002 | City Blockout (Blender) | 001 | 01, 02 |
| 003 | City Bake & Export | 002 | 01, 02 |
| 004 | Character Model & Rig | 001 | 03 |
| 005 | Import Pipeline (R3F) | 003, 004 | 08 |
| 006 | Camera Choreography | 005 | 04 |
| 007 | Hologram UI & Audio | 005 | 05, 07 |
| 008 | Swing & Interaction | 005, 006 | 06 |
| 009 | Performance Pass | 006, 007, 008 | 08, `02_Standards/Performance_Budgets.md` |
| 010 | Deploy | 009 | `03_Production/Release_Process.md` |

Phase 2 tasks are intentionally not listed here — see
`Phase2_Backlog/BACKLOG.md`. Do not add them to this index without an
explicit scope-change decision.
