# Principles

1. **Real-time over pre-rendered.** No scroll-scrubbed video. Everything
   the visitor sees is rendered live in WebGL, even where it's built to
   look filmic.
2. **One scripted path in Phase 1, not a sandbox.** The visitor doesn't
   free-roam the city yet — they scroll and click through an authored
   sequence. Free camera control is explicitly Phase 2+.
3. **Performance is a feature, not a constraint to work around at the end.**
   Every asset decision (poly count, texture size, lighting method) is
   made with the budget in mind from the start, not fixed in a "Day 7
   optimization pass" that doesn't exist if earlier days blew the budget.
4. **Reuse over creation.** Prefer a modular building kit over unique
   buildings, a Mixamo-animated rig over hand-keyed animation, an existing
   open-source hologram shader over one built from scratch — time is the
   scarcest resource this week, not originality of technique.
5. **The narrative spine is fixed; the middle is negotiable.** The opening
   (rooftop → hologram → backflip → swing → landing → one clickable point)
   must ship. Everything after that point in the original brief is
   valuable but replaceable/deferrable.
