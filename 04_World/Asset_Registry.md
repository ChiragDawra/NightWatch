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

## Shipped with the open city (ADR-008)

| Asset | Built by | Export | Tris | Size |
|---|---|---|---|---|
| Ground, backdrop, far blocks | `build_district.py` | `project/public/models/base.glb` | 18,408 | 210 KB |
| 48 city blocks, loaded one by one | `build_district.py`, `city_parts.py`, `city_landmarks.py` | `project/public/models/city/*.glb` | 1,016,169 in all | 11.0 MB in all, largest 0.42 MB |
| Eight rooms, loaded when near | `city_interiors.py` | `project/public/models/inside/*.glb` | 74,528 in all | 0.77 MB in all, largest 0.15 MB |
| Seven vehicles in three levels of detail, 25 street objects | `city_vehicles.py`, `city_props.py` | `project/public/models/props.glb` | 4,763 to 7,413 per near vehicle, about 550 per far one | 0.42 MB |
| People: bodies, outfits, clips | `build_people.py` | `project/public/models/people.bin` | three levels of detail | 2.6 MB |
| NightWatch avatar, 26 clips | `build_hero.py`, `hero_motion.py` | `project/public/models/hero.glb` | 45,869 | 1.4 MB |
| The same avatar for phones | `build_hero.py -- --lite` | `project/public/models/hero-lite.glb` | 20,000 | 1.3 MB |
| Surface atlas (colour, normal) | `build_surfaces.py` | `project/public/textures/city-*.webp` | | 3.4 MB high, 0.65 MB low |
| Rooms and shops behind glass | `build_rooms.py` | `project/public/textures/windows*.webp` | | 260 KB high, 100 KB low |

The first five rows of the table above are the Phase 1 blockout. Only the
`?verify=` pages still load them.

## Sources and licences

Downloaded files stay out of the repository, in `assets/blender/source/`.

| Source | Used for | Licence |
|---|---|---|
| Blender Studio, Human Base Meshes bundle | Avatar body, people | CC0 |
| Poly Haven, scanned surfaces (asphalt, brick, concrete, plaster, granite, metal, fabric) | City and suit surfaces | CC0 |
| Poly Haven, `shanghai_bund` HDRI | Sky tint while baking | CC0 |
| Carnegie Mellon University Graphics Lab Motion Capture Database | Stop, jump, landing and backflip clips, and how people walk | Free to use and adapt, including commercially; the data itself may not be resold |
| Inter, by Rasmus Andersson | Interface type | SIL Open Font License 1.1 |

Everything else (buildings, props, signs, rooms, the suit, sound) is generated
by the scripts in this repository.

Triangle and draw-call figures are **measured in-engine** by
`project/tests/task-003-city.spec.js` reading
`renderer.info.render.calls`, not estimated. Triangle counts match Blender
exactly, confirming Draco round-tripped without loss.

Draw calls pass the desktop budget (<100) and **fail the mobile budget
(<50) for main street** — see ISS-002. Lighting is baked to vertex colours
with `KHR_materials_unlit`; zero real-time lights in either scene.
