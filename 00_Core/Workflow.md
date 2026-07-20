# Workflow

Every work session follows the same loop:

BOOT → READ WORLD STATE → PICK ONE TASK → READ ITS SPEC → EXECUTE → VERIFY
→ UPDATE WORLD STATE → STOP

Detailed mechanics are in `03_Production/Task_Lifecycle.md`. The two rules
that matter most in practice:

1. **Research/plan before implementing.** For any non-trivial task, write a
   short plan (what files change, what the verification will check) before
   editing code. This is cheap and prevents solving the wrong problem.
2. **Evidence over claims.** "It should work" is not a task completion.
   Every task's Verification section defines the exact evidence required —
   produce it and reference it in `04_World/Build_Log.md`.
