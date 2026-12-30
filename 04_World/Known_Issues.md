# Known Issues

| ID | Description | Discovered in | Severity | Status |
|---|---|---|---|---|
| ISS-001 | No reference mood images exist in the repo. TASK-002's verification asks for a side-by-side against the blue-aerial-skyline and painted rooftop-street references, which `01_Environment_Rooftop.md` says the owner supplies. Blockout was verified against the written palette/spec only — the visual-match half of the check is unperformed, not passed. | TASK-002 | Quality | Closed 2026-12-28 — owner supplied a reference image with the Phase 3 brief; the city was rebuilt against it |
| ISS-002 | **Confirmed at TASK-003: shared mesh datablocks do NOT auto-instance.** Measured in-engine draw calls are 44 (rooftop) and 65 (main street) — exactly one per mesh object. Desktop budget (<100) passes; **mobile budget (<50) fails on both counts for main street**. GLTFLoader creates a separate `Mesh` per node regardless of shared geometry; collapsing them needs explicit `InstancedMesh` at import. The TASK-002 estimate of ~29 was wrong. | TASK-002 | Quality | Closed 2026-12-28 — each block is one mesh and street objects are batched; both tiers inside budget |
| ISS-005 | KTX2 texture compression (`Export_Pipeline.md` step 4) not performed — needs the Khronos `ktx` CLI, which has no Homebrew formula and would require downloading a release binary. Impact is currently low: the only texture is a 512px skyline window map, 6.2 KB on disk and ~1.4 MB VRAM, comfortably inside the budget. Will matter once character textures land in TASK-004. | TASK-003 | Deferred | Accepted 2026-12-28 — textures ship as WebP with a half-size set for the low tier |
| ISS-003 | `SM_Building_Hero_B_Shaft` is 12,096 tris, under the 15k floor of the hero budget in `Geometry_Standards.md`. It is the secondary hero at 26m off-centre and never fills frame, so the shortfall is cosmetic — raise its floor count or bay count if it reads bare once baked. | TASK-002 | Deferred | Closed 2026-12-28 — building replaced by the new city |
| ISS-004 | Blender MCP server is registered for `/Users/chiragdawra` and `/Users/chiragdawra/blender_mcp`, not for this repo, so no agent-driven Blender session is possible from here. Worked around by scripting the blockout and running Blender headless. Fix: `claude mcp add blender -- uvx blender-mcp` from the repo root, then restart the session. | TASK-002 | Quality | Closed 2026-12-28 — Blender connection works; builds run headless |
| ISS-006 | The TASK-004 avatar is a scripted procedural stand-in, not a hand-modelled or Quaternius-based character, and its six clips are hand-keyed in the script rather than Mixamo clips. Neither Mixamo nor the Quaternius CC0 pack could be downloaded from the build environment. The mesh is within the 10k-20k budget (11,296 tris) and uses the NightWatch palette, faceted helmet and visor slit, with no web pattern. Re-running `build_avatar.py` regenerates it. | TASK-004 | Quality | Closed 2026-12-28 — replaced by `build_hero.py`, 25 clips |
| ISS-007 | TASK-004's two mandatory checks are not done: (1) each clip playing in an isolated browser scene, and (2) the silhouette side-by-side against a reference Spider-Man image. Playwright browsers could not be downloaded in the build environment, and no reference image is in the repo. Blender renders of every clip (front and side) are in `project/evidence/TASK-004-avatar-clips.png` as interim evidence only. | TASK-004 | Blocker | Half open 2026-12-28 — clips play in the browser and are covered by tests; the owner still has to do the side-by-side silhouette check |

Severity: Blocker (stops Phase 1 ship) / Quality (works but not right) /
Deferred (acceptable to ship with, revisit Phase 2).

## Open (2026-12-30)
- No project recordings exist yet, so the five video slots show the project
  board instead. Files go to `project/public/videos/`, paths to
  `project/public/data/media.json`. Playback was checked with a generated test
  clip, which is not in the repository.
- The LinkedIn address on the site (`content.js`) differs from the one in the
  owner's resume. The owner has to say which one is right.
- The firing arm is aimed along its line at run time. Foot and hand placement on
  walls and ledges still comes from the clips, not from IK.
- `og:url` and `og:image` in `project/index.html` hold the full address of the
  live site. Change both if the site moves to another domain.
- Safari's engine was tested on macOS only, with the version of 2026-12-28. Not
  tried on real phones or in Firefox; sound has not been judged by ear.
- `project/public/models/` still holds the Phase 1 street, rooftop and avatar
  files. Only the TASK-003 tests use the first two; they add 0.46 MB to a deploy
  but are never requested by visitors.
