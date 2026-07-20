# Task Lifecycle

`TODO → IN PROGRESS → VERIFYING → DONE` (or `BLOCKED`, with a reason
logged in `Known_Issues.md`).

1. **TODO** — task file exists in `06_Tasks/Phase1_Vertical_Slice/`,
   dependencies not yet satisfied or not yet started.
2. **IN PROGRESS** — dependencies satisfied, actively being executed.
   Mark this at the start of work so state is always accurate.
3. **VERIFYING** — implementation complete, running the task's
   Verification section.
4. **DONE** — verification passed with evidence logged in
   `04_World/Build_Log.md`. Update `04_World/Progress.md`.
5. **BLOCKED** — verification failed twice on the same root cause, or a
   dependency/ambiguity was discovered mid-task. Log in
   `Known_Issues.md`, stop, report.

A task file's status field must always match reality — this is the entire
mechanism by which "world state" stays trustworthy across sessions.
