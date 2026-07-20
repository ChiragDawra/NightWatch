# Boot Sequence (detail)

This expands step-by-step on CLAUDE.md §3.

1. `view 04_World/World_State.md` — current state of the build in one page.
2. `view 04_World/Progress.md` — checklist of tasks, done/not done.
3. `view 06_Tasks/00_Task_Index.md` — ordered task list with dependencies.
4. Identify the first task in the index whose dependencies are all marked
   done in Progress.md and whose own status is not "done."
5. Open that task file in full. Open every spec file it links to.
6. If anything in the task is ambiguous or contradicts a spec, STOP and
   report the contradiction — do not guess.
7. Write a short plan (2-6 lines) of what you'll do and how you'll verify it.
8. Execute.
9. Run the verification steps exactly as written in the task file.
10. If verification fails, fix and re-verify. If it fails twice in a row on
    the same root cause, stop and report a diagnosis instead of trying a
    third fix blind.
11. Update `04_World/Progress.md`, `04_World/Build_Log.md`, the task file's
    status field, and `04_World/Known_Issues.md` if relevant.
12. Stop. Report what was done, what was verified, and what's next.
