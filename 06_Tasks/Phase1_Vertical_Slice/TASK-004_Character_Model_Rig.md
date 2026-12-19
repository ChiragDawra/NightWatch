# TASK-004 — Character Model & Rig

**Status:** VERIFYING (2026-12-19) — see Build_Log. Open: browser clip capture and Spider-Man side-by-side (ISS-007).
**Depends on:** TASK-001
**Spec(s):** `05_Specifications/03_Character_Avatar.md`,
`01_Knowledge/Art_Direction.md`

## Goal
Produce a rigged, animated, original avatar within poly budget, IP-safe
per Art_Direction.md.

## Steps
1. Model or adapt the avatar per `Art_Direction.md`'s IP-safety
   requirements (distinct mask/silhouette, no web pattern, NightWatch
   palette). Apply the Day-3 fallback (CC0 Quaternius base + reskin) if
   time is short — do not let original modeling block the week.
2. Rig via Rigify (Blender) or export to Mixamo for auto-rig.
3. Source/adapt Mixamo clips: idle-sit, stand-up, backflip, fall/dive,
   swing, land. Hand-adjust timing/weight in Blender if a clip reads too
   floaty per `Design_Language.md`.
4. Export per `Export_Pipeline.md`.

## Verification
- Playwright/manual screenshot check: character silhouette compared
  side-by-side against a reference Spider-Man image — must be clearly
  distinguishable (different mask shape, no web pattern, different
  palette). This check is mandatory, not optional.
- Each animation clip plays correctly on the rig in an isolated test
  scene (screenshot or short capture per clip as evidence).
- Poly count within `Geometry_Standards.md` budget.

## On completion
Update `Asset_Registry.md`, `Progress.md`, `Build_Log.md`.
