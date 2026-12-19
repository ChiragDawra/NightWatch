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
