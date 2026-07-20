# Review Process

Since this is solo + one AI agent (no second human reviewer in Phase 1),
review is a self-check step baked into task completion, not a separate
person:

1. Before marking a task DONE, re-read its linked spec in
   `05_Specifications/` and confirm the implementation actually matches it
   — not just that something renders.
2. Check the diff against the spec for scope creep: did the task build
   only what was asked, or did it wander into Phase 2 territory?
3. If something feels wrong but verification technically passes (e.g. the
   camera move is "correct" per keyframes but doesn't feel cinematic),
   log it in `Known_Issues.md` as a "quality" issue, not a "bug," and
   flag it for the project owner rather than endlessly self-iterating.
