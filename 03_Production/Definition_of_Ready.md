# Definition of Ready

A task is ready to start only if:
- It has a status of `TODO` and all its listed dependencies show `DONE`
  in `04_World/Progress.md`.
- It links to at least one file in `05_Specifications/` (or explicitly
  states it needs none, for pure scaffolding tasks).
- Its Verification section names concrete, checkable evidence (a
  screenshot, a number, a passing test) — not a vague "looks good."

If a task is missing any of the above, fix the task file before starting
work on it, or flag it and move to the next ready task.
