# Production Pipeline (high level)

```
01_Knowledge (taste/direction, fixed)
      │
02_Standards (rules that keep output consistent)
      │
05_Specifications (what a specific task must build)
      │
06_Tasks (one task = one spec, broken into an executable unit)
      │
   EXECUTE (Blender asset work and/or R3F code)
      │
   VERIFY (Playwright: screenshot + draw calls + FPS, per Definition_of_Done)
      │
04_World (state updated: World_State, Progress, Build_Log, Known_Issues)
```

Every arrow only flows one way per task. A task never modifies
`01_Knowledge` or `02_Standards` — if execution reveals those need to
change, that's an Architecture Decision (`04_World/Architecture_Decisions.md`),
not a silent edit.
