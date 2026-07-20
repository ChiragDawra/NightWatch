# NightWatch — Production Operating System

This repository is a Production OS for building NightWatch's portfolio
vertical slice, structured in layers so a coding agent (Claude Code) can
execute the build without losing context across sessions.

**Start here if you're Claude Code:** read `CLAUDE.md` in this root
directory. It is the boot sequence and points to everything else.

**Start here if you're a human:** `00_Core/Mission.md` for the one-page
version of what's being built and why, then `03_Production/Roadmap.md`
for the 7-day plan.

## Layer map
```
00_Core/            Identity, mission, authority, workflow rules
01_Knowledge/        Vision, art direction, taste, technical constraints
02_Standards/        Naming, geometry, materials, performance, export rules
03_Production/       Pipeline, task lifecycle, roadmap, release process
04_World/            Living state: what exists, what's done, what's broken
05_Specifications/   WHAT each system must do (not HOW)
06_Tasks/            The actual work queue, one task = one outcome
07_Libraries/        Research, references, technical background
99_Templates/        Reusable templates for new tasks/specs/decisions
project/             The actual runtime code (Vite + R3F)
```

## The one rule that matters most
Every session: read `04_World/World_State.md` and
`06_Tasks/00_Task_Index.md`, execute exactly one task, verify it with
real evidence, update world state, stop. Details in `CLAUDE.md`.
