# Spec: Audio

**Covers task(s):** TASK-001 (setup), TASK-007 (content)

## Requirements
- **Ambient bed:** city wind + distant traffic, looping, present from the
  rooftop opening onward. Volume low enough to sit under any future
  narration without needing a remix.
- **Jarvis beep:** short, distinct one-shot SFX marking the hologram
  power-on moment (spec 05).
- **CRT power-off sound:** a short electronic "shutdown" sound
  accompanying the visual collapse effect.
- **Landing thud / swing whoosh:** light SFX on the swing and landing
  beats (spec 06) to sell physicality — subtle, not cartoonish.
- All SFX must be CC0/royalty-free (no budget for licensed audio) —
  source and note the source/license in `04_World/Asset_Registry.md`.
- Implementation: Howler.js per `02_Standards/Web_Pipeline.md`. Respect
  browser autoplay restrictions — audio starts on first user interaction
  (scroll or click) if the browser blocks autoplay on load.
