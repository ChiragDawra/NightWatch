# Asset Registry

Single source of truth for every shippable asset — its source file, export
file, and current stats. Update on every export (see
`02_Standards/Export_Pipeline.md` step 6).

| Asset | Source (.blend) | Export (.glb) | Tris | Draw Calls | Size (post-compress) | Status |
|---|---|---|---|---|---|---|
| Rooftop city block | `assets/blender/NightWatch_Baked.blend` (`COL_RoofTop`) | `project/public/models/rooftop-city-block.glb` | 28,872 | 44 | 106 KB | Baked + exported |
| Main street / landing | `assets/blender/NightWatch_Baked.blend` (`COL_MainStreet`) | `project/public/models/main-street.glb` | 45,816 | 65 | 207 KB | Baked + exported |
| Skyline window map | procedural (`bake_and_export.py`) | packed in both GLBs | — | — | 6.2 KB PNG (~1.4 MB VRAM) | Not KTX2-compressed — see ISS-005 |
| NightWatch avatar (stand-in, see ISS-006) | `assets/blender/NightWatch_Avatar.blend` (built by `build_avatar.py`) | `project/public/models/nightwatch-avatar.glb` | 11,296 | 1 mesh, 1 material | 140 KB (Draco) | Rigged, 6 clips exported; in-browser check pending (ISS-007) |
| Building kit (5 pieces) | `assets/blender/NightWatch.blend` (`COL_Kit`) | never exported directly | — | — | — | Source only |

Triangle and draw-call figures are **measured in-engine** by
`project/tests/task-003-city.spec.js` reading
`renderer.info.render.calls`, not estimated. Triangle counts match Blender
exactly, confirming Draco round-tripped without loss.

Draw calls pass the desktop budget (<100) and **fail the mobile budget
(<50) for main street** — see ISS-002. Lighting is baked to vertex colours
with `KHR_materials_unlit`; zero real-time lights in either scene.
