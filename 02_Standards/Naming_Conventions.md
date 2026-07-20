# Naming Conventions

## Blender files & objects
`SM_<AssetName>_<Variant>` for static meshes, e.g. `SM_Building_A01`.
`CH_<CharacterName>` for the character rig, e.g. `CH_NightWatchAvatar`.
`ANIM_<CharacterName>_<Action>`, e.g. `ANIM_NightWatchAvatar_Backflip`.
Collections mirror scene structure: `COL_RoofTop`, `COL_MainStreet`,
`COL_Character`. See `02_Standards/Collections_Standards.md`.

## Export files
`<AssetName>.glb` lowercase-kebab in the exported/web-ready folder:
`rooftop-city-block.glb`, `nightwatch-avatar.glb`. Draco-compressed
versions get no suffix (Draco compression is the default, not a variant).

## Code (React/R3F)
- Components: PascalCase — `RooftopScene.jsx`, `HologramPanel.jsx`.
- Hooks: camelCase with `use` prefix — `useSwingPath.js`.
- Zustand store slices: camelCase nouns — `narrativeStore.js`.
- Scroll/camera keyframe data: `<sceneName>.cinematic.json`.

## Tasks
`TASK-0XX_ShortDescriptiveName.md`, zero-padded, sequential, never reused
even if a task is cancelled (log the cancellation, don't reuse the number).

## One rule above all
If a name doesn't tell you *what layer it belongs to and what it is*
without opening the file, rename it.
