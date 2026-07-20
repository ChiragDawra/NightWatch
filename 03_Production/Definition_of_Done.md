# Definition of Done

A task is DONE only when:
1. Its own Verification section has been run and passed, with evidence
   saved/referenced (Playwright screenshot diff, `renderer.info.render.calls`
   reading, FPS number, or equivalent).
2. It respects every applicable budget in
   `02_Standards/Performance_Budgets.md`.
3. Naming follows `02_Standards/Naming_Conventions.md`.
4. `04_World/World_State.md`, `Progress.md`, and `Build_Log.md` are
   updated to reflect it.
5. Any new issue discovered (but not fixed) during the task is logged in
   `Known_Issues.md`, not silently dropped.

**No task is done because it "should work."** If the verification harness
can't run for a legitimate technical reason, that itself is a blocker to
log, not a reason to skip verification.
