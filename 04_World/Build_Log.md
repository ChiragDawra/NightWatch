# Build Log

Append-only chronological log. One entry per completed (or blocked) task.
Never delete entries — this is the project's memory across sessions.

## Format
```
### YYYY-MM-DD — TASK-0XX — <status>
What was done. What was verified (numbers/screenshots referenced).
What's next.
```

---

### 2026-07-20 — TASK-001 — DONE
Scaffolded Vite + React app in `project/` (React 18 / R3F v8 line, pinned for
`@theatre/r3f@0.7` peer compatibility). Installed fiber, drei, gsap,
@theatre/core + r3f, zustand, howler, postprocessing. Draco decoder
self-hosted at `project/public/draco/` (copied from three.js, wired via
`useGLTF.setDecoderPath('/draco/')`). Created `src/store/narrativeStore.js`
with Phase 1 beats 1-8 from `05_Specifications/00_Overview.md`. Playwright
harness: `playwright.config.js` (webServer auto-starts dev, screenshot diff
maxDiffPixelRatio 0.02) + `tests/baseline.spec.js` (canvas non-blank pixel
check, draw-call + FPS read via `window.__nightwatch` stats bridge, zero
console errors).
Verified: Playwright 1/1 passed (draw calls > 0, FPS > 0, no console
errors); `vite build` succeeded (1,032 kB bundle pre-code-split — expected,
revisit at TASK-009); evidence screenshot at
`project/evidence/TASK-001-baseline.png` (placeholder cube renders).
Note: `preserveDrawingBuffer: true` set on Canvas — required for pixel
readback in the test harness.
Next: TASK-002 City Blockout (Blender), pending approval.

### 2026-08-17 — ADR-001 — art direction change
Owner chose the comic-book render direction over the painted-moody look
that `Design_Language.md` specified, chose baked wet-look over a rain
system, and chose smooth 24/60fps animation over stepped. Logged as ADR-001
in `Architecture_Decisions.md`; `Design_Language.md`, `Art_Direction.md`,
and `Materials_Standards.md` amended to match. Comic look is a runtime post
chain (halftone + chromatic aberration + ink edge outlines), so Blender
authoring and the baked-lighting rules are unchanged.

### 2026-08-17 — TASK-002 — DONE
Built the modular kit and assembled both Phase 1 scenes as a reproducible
script: `assets/blender/build_city_blockout.py` (deterministic, seed
20260817), output `assets/blender/NightWatch.blend`. Scripted rather than
hand-modelled because the Blender MCP server is still not registered for
this repo — the script runs headless (`blender --background --python ...`)
and is re-runnable, so the blockout is not trapped in an unsaved GUI
session.
Kit (5 pieces, within the 4-6 target): `SM_Kit_WindowStrip`,
`SM_Kit_Cornice`, `SM_Kit_RooftopUnit`, `SM_Kit_BaseFloor`,
`SM_Kit_SkylineBlock`. Collections match `Collections_Standards.md`:
`COL_Kit` / `COL_RoofTop` / `COL_MainStreet` / `COL_Character` (empty,
TASK-004) / `COL_Reference` (empty). Towers use an Array modifier for floor
stacking per `Geometry_Standards.md`; skyline and street props are linked
duplicates sharing one mesh datablock so the runtime can instance them.
Clickable target carries `nw_clickable` / `nw_poi_id="poi_001"` custom
props, plus an authored `EMPTY_LandingPoint` anchor for TASK-008.
Verified (evidence: `assets/blender/previews/TASK-002_*.png`, 4 renders):
- Rooftop scene 28,872 tris; main street 45,816 tris — both far under the
  500k ceiling.
- Hero A shaft 16,128 tris (budget 15k-30k, in range). Mid shafts 4,032
  tris (budget 3k-8k, in range). Skyline blocks 12 tris each (budget <1k).
- Object counts 44 rooftop / 65 street; after shared-mesh instancing these
  resolve to ~11 and ~29 draw calls.
Two defects found and fixed during verification, not after: preview
cameras rendered blank (Blender's default 100m clip_end cut a scene that
extends to ~145m), and the first facade pass grid-subdivided every edge,
putting six squat slits inside each 3.5m floor so the buildings read as
venetian blinds — replaced with horizontal-edge-only subdivision giving
one-storey vertical window bays.
Next: TASK-003 City Bake & Export, pending approval.

### 2026-08-17 — TASK-003 — DONE (one step deferred)
Baked and exported both scenes via `assets/blender/bake_and_export.py`
(reads `NightWatch.blend`, writes `NightWatch_Baked.blend` + both GLBs).
Cycles AO baked to vertex colours on all 10 unique mesh datablocks, then
tinted with a vertical cool-blue ramp (`GROUND_SHADOW` → `COOL_AMBIENT`)
and amber on window panes, per the `Design_Language.md` palette. AO went to
vertex colours rather than a texture atlas — `Materials_Standards.md`
permits either, and it needs no UV unwrap, adds no texture payload, and
keeps instanced meshes sharing one datablock. Background skyline blocks
carry no window geometry, so they got a procedural 512px emissive window
map (deterministic hash, 18% lit) — `Geometry_Standards.md` specifies
"texture only, flat plane" for that tier.
Verified by `project/tests/task-003-city.spec.js` — 2/2 passing:
- rooftop-city-block.glb — 106 KB, 44 meshes, 28,872 tris, 44 draw calls
- main-street.glb — 207 KB, 45,816 tris, 65 draw calls
- Triangle counts match Blender exactly → Draco round-tripped losslessly.
- Zero console errors. Evidence at `project/evidence/TASK-003-*-ingame.png`
  (the Playwright copies under `test-results/` are gitignored and wiped on
  each run, so they are not durable evidence).
Three problems found and fixed during verification:
1. First export rendered as amber windows floating on black. Cause is
   structural, not a tint value: Blender exports PBR materials, the scene
   has zero lights (mobile budget mandates 0), so only emissive surfaces
   drew. glTF has no vertex-colour emission channel, so the fix was
   `KHR_materials_unlit` via a new pipeline step,
   `project/scripts/make_unlit.mjs`. `Export_Pipeline.md` amended — without
   this step the pipeline ships a black city.
2. Harness reported 520 draw calls. Self-inflicted: `gl.info.autoReset`
   had been set false, so `render.calls` accumulated across frames instead
   of reporting per-frame.
3. `gltf-transform optimize` silently runs `simplify` and decimates
   geometry. Caught before it reached the committed assets; documented as
   a warning in `Export_Pipeline.md` step 4.
**ISS-002 now confirmed and worse than estimated.** Shared mesh datablocks
do NOT auto-instance — GLTFLoader emits one `Mesh` per node, so draw calls
equal mesh count. Desktop passes; main street's 65 fails the mobile <50
budget. TASK-005 must build `InstancedMesh` explicitly.
**Deferred:** KTX2 compression (step 4) — needs the Khronos `ktx` CLI,
which has no Homebrew formula and requires downloading a release binary.
Low impact today (one 512px texture, 6.2 KB, ~1.4 MB VRAM). Logged ISS-005.
Next: TASK-004 Character Model & Rig, pending approval.

### 2026-12-19 — TASK-004 — VERIFYING
Built the avatar as a reproducible script, `assets/blender/build_avatar.py`
(run with Blender or the `bpy` pip module; `--render <dir>` also renders
every clip). It writes `assets/blender/NightWatch_Avatar.blend` with
`CH_NightWatchAvatar`: one skinned mesh, faceted helmet with a visor slit,
NightWatch palette, no web pattern, and a 19-bone armature. Six clips are
hand-keyed and pushed to NLA tracks so each exports as its own glTF
animation: IdleSit, StandUp, Backflip, Dive, Swing, Land. Mixamo and the
Quaternius CC0 base could not be downloaded here, so this is a stand-in
(ISS-006).
Exported to `project/public/models/nightwatch-avatar.glb`, then Draco
compressed with `gltf-transform draco` (the pip `bpy` build has no Draco)
and set unlit to match the baked city. Final file: 140 KB, 11,296 tris,
1 mesh, 6 animations, checked by reading the glTF back. Within the
10k-20k character budget in `Geometry_Standards.md`.
Verified: Blender renders of every clip, front and side, in
`project/evidence/TASK-004-avatar-clips.png`.
**Not verified (ISS-007):** clips playing in an isolated browser scene, and
the mandatory Spider-Man side-by-side. Playwright browsers could not be
downloaded and no reference image is in the repo. TASK-004 stays VERIFYING
until the owner runs both.
Next: owner runs the two checks and marks TASK-004 DONE; then TASK-005.

### 2026-12-28 — TASK-005 to TASK-009, ADR-007, ADR-008 — DONE
Phase 1 beats and the open city that replaced the original district.
**World** (`build_district.py`, `city_parts.py`, `city_props.py`): 36 blocks
in a 388 m square plus outskirts, 110 buildings, 878,889 tris in 48 streamed
blocks, 1,464 loose or solid street objects, 201 signs, 16 screens, 1,348
colliders. Light baked in Cycles, 112 samples on buildings and 128 on the
ground (10 min 44 s for the whole build).
**Game** (`project/src/game`): swing, zip, dash, glide, climb, wall run,
dive and slam, throwable line; solid lamps, signals, hydrants, bins, cars
and traffic; weather; crossable wall with a 25 s signal; ten places, 25
finds, Night Run, elevated train; guide app with map, travel and pins.
**Found and fixed in the last pass:** hard knocks lost their bounce; metro
railings could be stepped onto; scarf tails sprang upward on first load; the
phone title showed the stand-in clock tower; list panels did not say what
they held; quality was guessed from the processor count, which Brave
randomises, so some desktops got the phone version. Quality now follows the
measured frame rate and ignores single stalls.
Verified in Brave: Playwright 17/17. Production build: 13.3 MB before play
on desktop and 7.8 MB on a phone-sized screen, no outside requests, no
console errors. Night Run completed through all 17 gates. A simulated slow
machine (60 ms of extra work per frame) dropped to the low tier in about
3 s without a reload. System WebKit (Safari's engine) at 1280 x 720: title,
swing and panel work, 60 fps, no errors. Budget numbers are in
`02_Standards/Performance_Budgets.md`.
Evidence: `project/evidence/CITY-*.jpg`.
**Not verified:** real phones, Firefox, and sound by ear.
Next: owner's silhouette check (TASK-004), then hosting (TASK-010).

### 2026-12-30 — ADR-009 and ADR-010, Midtown rebuild and visual fidelity — DONE
**World.** Eight project buildings with their own architecture and a room to
walk into, seven roofs worth climbing, a plaza with a subway station below
street level, 28 exhibits. 101 buildings, 1,020,517 tris in the source scene,
1,749 street objects, 192 signs, 1,985 colliders, 1,372 baked lights. Final
bake 11 min 24 s, no errors.
**Street.** Seven vehicle models with three levels of detail, braking for people.
Walkers who wait at the kerb, cross and talk, and nine who hold a conversation.
Holograms, way-finding totems, entry terminals and next-bus displays that show
true values from the running game.
**Look.** Wall colours calmer, neon held back, lower bloom, wetness by surface,
roofing felt, leaves on foliage, smooth light on curved things, a lens in
scenes, panels and conversations only.
**Project videos.** `project/public/data/media.json` names a file per project;
the panel and the wall display play it, and a missing or broken file falls back
to the project board. No recording exists yet, so none is listed.
**Found and fixed in the last pass:** baked light blotches on room walls;
walkers entering parked cars; exhibits hidden by columns; map pins on top of
each other; dishes floating off their posts; ceiling lights shimmering on steel
columns; strong colour fringes at swing speed; background of the title scene
blurred too much; reflections still being drawn behind the open guide. The
budget test sampled a single frame and missed the frames that redraw the
reflections. It now takes the busiest of 30, which showed the phone tier at 54
draw calls and 267k triangles; after a lighter avatar, shorter distances and
fewer hidden draws it is at 47 and 232k.
**Verified** in Brave: Playwright 23 of 23. The lens of the opening and of
conversations was softened after that run, and the three tests it touches were
run again and pass. Production build: no console errors, no outside requests,
title at 50 Mbit/s after 2.9 s on desktop and 1.9 s on a phone-sized screen.
Dropping to the low tier during play keeps the player where they are. Budget
numbers are in `02_Standards/Performance_Budgets.md`.
Evidence: `project/evidence/CITY-*.jpg` (15 photos of this version).
**Not verified:** real phones, Firefox, Safari's engine with this version, and
sound by ear.

Files changed or added for ADR-009 and ADR-010:
- Blender: `build_district.py`, `build_rooms.py`, `build_hero.py`,
  `build_people.py` (new), `city_core.py`, `city_parts.py`, `city_props.py`,
  `city_landmarks.py` (new), `city_interiors.py` (new), `city_vehicles.py`
  (new), `geo.py`, `preview_district.py`, and the generated
  `NightWatch_District.blend`.
- Runtime, `project/src/`: `content.js`, `exhibits/` (new),
  `game/` (`audio`, `camera`, `people` (new), `player`, `props`, `runtime`,
  `traffic`, `weather`, `world`), `scene/` (all files;
  `Interiors`, `People`, `StreetTech` are new), `shaders/` (both files),
  `store/gameStore.js`, `ui/` (all files).
- Data and models, `project/public/`: `data/`, `models/` (`base`, `city/`,
  `inside/`, `props`, `people.bin`, `hero-lite`), `textures/`, `og.jpg`.
- Tests and tools: `project/tests/game.spec.js`,
  `project/scripts/build-visibility.mjs`.
- Documents: `Design_Language`, `Materials_Standards`, `Performance_Budgets`,
  `Web_Pipeline`, `Architecture_Decisions`, `Asset_Registry`, `Build_Log`,
  `Content_Placement`, `Known_Issues`, `Progress`, `World_State`,
  `06_Interaction_System`, `BACKLOG`, `project/README.md`.
**Afterwards, at the owner's request:** "Read as text", on the title screen and
in the guide, leads to The Grand Wanderer (`TEXT_SITE` in
`project/src/content.js`). Covered by a new test; Playwright 24 of 24.
Next: owner's silhouette check (TASK-004), project recordings, then hosting
(TASK-010).

## 2026-12-30 — Avatar movement rebuilt, cape removed (ADR-011)
Changed: `assets/blender/hero_motion.py` (new walk, jog, run, sprint, wall
sprint and climb; a taller idle stance), both avatar models and `hero.json`,
`project/src/scene/Hero.jsx` (cape gone, stride by distance, lean by
acceleration), `project/src/game/player.js` (climb by hand, Shift to run up),
`Experience.jsx` (footsteps from the stride), `materials.js` (cloth option of
the cape gone), `Guide.jsx` (controls).
Measured in the running game: a planted foot moves 0.3 m/s under a body running
at 8.4 m/s and 0.4 m/s at 12 m/s; hands and feet hold the wall within 0.1 m/s
while climbing.
Evidence: `project/evidence/CITY-movement.jpg`. Playwright 25 of 25.
**Link preview:** `project/index.html` now gives the full address of the live
site, https://chiragdawra.vercel.app, for the shared picture; `og.jpg` retaken
without the cape. Covered by a new test; Playwright 26 of 26.
