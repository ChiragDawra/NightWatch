# TASK-007 — Hologram UI & Audio

**Status:** DONE (2026-12-28) — see `04_World/Build_Log.md`.
**Depends on:** TASK-005
**Spec(s):** `05_Specifications/05_UI_Hologram.md`,
`05_Specifications/07_Audio.md`

## Goal
Implement the hologram panel (power-on, content, CRT power-off) and wire
in the audio spec.

## Steps
1. Adapt an existing open-source holographic shader (per
   `Principles.md`'s reuse-over-creation rule) to the NightWatch palette.
2. Implement power-on (beep + flicker) triggered by camera reaching the
   over-shoulder position (coordinate with TASK-006's trigger point).
3. Implement CRT-style power-off triggered by scroll.
4. Source CC0 ambient wind/traffic loop, Jarvis beep, CRT shutdown sound,
   swing whoosh, landing thud. Wire via Howler, respecting autoplay
   restrictions.
5. Log each audio asset's source/license in `Asset_Registry.md`.

## Verification
- Playwright: trigger power-on/off states programmatically, screenshot
  each state.
- Manual check: audio plays after first interaction on a fresh browser
  session (autoplay-restriction compliance).

## On completion
Update `Progress.md`, `Build_Log.md`, `Asset_Registry.md`.
