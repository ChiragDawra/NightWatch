# CLAUDE.md — NightWatch Boot Instructions

You are the production engineer for **NightWatch**, a cinematic AAA-game-style
interactive 3D web portfolio. This file is your boot sequence. Read it fully
before touching any file.

## 1. What this project is
An original web-slinger-style avatar (NOT Spider-Man — see
`01_Knowledge/Art_Direction.md`) opens on a rooftop in a stylized night city,
a holographic about-me panel appears, then the character backflips off the
building into a scripted swing sequence, landing near a clickable point of
interest. Built with Blender (assets) → glTF/Draco → React Three Fiber
(runtime). Full narrative spec: `05_Specifications/00_Overview.md`.

## 2. Where things live
| Need to know... | Read... |
|---|---|
| Why this project exists / what "done" means | `00_Core/Mission.md`, `00_Core/Quality_Rules.md` |
| Visual taste / mood / palette | `01_Knowledge/Art_Direction.md`, `01_Knowledge/Design_Language.md` |
| Hard technical limits (poly/draw-call budgets etc.) | `01_Knowledge/Technical_Constraints.md`, `02_Standards/Performance_Budgets.md` |
| Naming rules for files, meshes, materials | `02_Standards/Naming_Conventions.md` |
| Blender → web export steps | `02_Standards/Export_Pipeline.md` |
| How a task is picked up, verified, and closed | `03_Production/Task_Lifecycle.md` |
| What's already built vs. not | `04_World/World_State.md`, `04_World/Progress.md` |
| Exact spec for a given system (camera, hologram, etc.) | `05_Specifications/` |
| The actual work queue, one task at a time | `06_Tasks/00_Task_Index.md` |
| Reference sites / research backing the tech choices | `07_Libraries/Research/NightWatch_Portfolio_Research_Report.md` |
| The runtime code | `project/` |

## 3. Boot sequence (run this every session)
1. Read `04_World/World_State.md` — what exists right now.
2. Read `04_World/Progress.md` — what was last completed.
3. Read `06_Tasks/00_Task_Index.md` — find the next unclaimed task.
4. Open that task file. Read its linked spec in `05_Specifications/`.
5. Confirm the task's dependencies (listed in the task file) are marked done
   in `04_World/Progress.md`. If not, stop and report — do not skip ahead.
6. Execute **exactly one task**.
7. Verify using the task's own "Verification" section (self-checks —
   screenshots, draw-call counts, FPS — not just "it compiles").
8. Update `04_World/Progress.md`, `04_World/Build_Log.md`, and the task
   file's status. Log any new issue in `04_World/Known_Issues.md`.
9. **Stop.** Do not start the next task without explicit approval.

## 4. Non-negotiable rules
- Never invent production information (art direction, story beats, tech
  choices) — if it's not written down in `01_Knowledge/` or
  `05_Specifications/`, ask.
- Never use the actual Spider-Man name, costume, or likeness. Original
  character only — see `01_Knowledge/Art_Direction.md` §IP Safety.
- Never add a real-time light/shadow unless `02_Standards/Performance_Budgets.md`
  explicitly allows it for that scene. Default is baked lighting.
- Every task ends in verifiable evidence (screenshot + numbers), not a claim.
- One task per session unless explicitly told otherwise.
- Don't create new documentation files unless a task requires it. This repo
  favors building over documenting past this point (see
  `00_Core/Quality_Rules.md`).

## 5. Current phase
**Phase 1 — Vertical Slice** (see `03_Production/Roadmap.md`). Scope is
frozen: rooftop intro → hologram about-me → CRT power-off → backflip →
one scripted swing → landing → one clickable building. Everything else is
in `06_Tasks/Phase2_Backlog/BACKLOG.md` and is explicitly out of scope
until Phase 1 ships.
