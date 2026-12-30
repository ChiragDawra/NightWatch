# Content Placement

Maps world locations to portfolio content. Text lives in
`project/src/content.js`; positions come from `pois` in
`project/public/data/district.json`, written by `build_district.py`.

| Key | World location | Portfolio content | Interaction |
|---|---|---|---|
| `watch` | Legacy Tower, clock tower on the main avenue (Midtown) | What this is about, competitions, milestones, certificates, career timeline | Panel, walk-in hall |
| `sentinel` | Sentinel Tower, blue glass on the avenue (Southgate) | Sentinel Ops: demo reel, airspace table, detection wall | Panel, walk-in lab |
| `exchange` | Innovation Exchange, two blocks north-east (Circuit) | Entity Forge, FakeShield: demo reels, matching bench, pipeline, image fingerprints | Panel, walk-in lab |
| `act` | Second Act Tower, one block east of the plaza (Midtown) | Second Act: demo reel, resume check, scoring desk, test board | Panel, walk-in office |
| `cloud` | Cloud Infrastructure Center, by the east wall (Circuit) | Cyvora: demo reel, event pipeline, indicator stream, spike detector | Panel, walk-in hall |
| `institute` | Research Institute, west side (Midtown) | Education, skills, learning floor, edge detection, SATAT review | Panel, walk-in lab |
| `home` | Residential Block, west of the plaza (Midtown) | About, travel journal, record shelf | Panel, walk-in flat |
| `station` | Transit Exchange, subway entrance on the plaza (Midtown) | Trains to seven stops | Panel, walk-in platform |
| `p0` | Hoarding on the avenue, north of the clock tower (Neon Row) | PatchProof | Street poster |
| `p1` | Corner under the elevated line (Old Town) | SATAT | Street poster |
| `p2` | Corner by the server halls (Circuit) | Cyvora | Street poster, points to `cloud` |
| `p3` | Corner behind the Night Market | Second Act | Street poster, points to `act` |
| `p4` | Corner by the depot yard (The Depot) | BodyHolics | Street poster |
| `p5` | Hoarding on the avenue, south of the clock tower (Southgate) | Sentinel Ops | Street poster, points to `sentinel` |
| `arcade` | Under the pink ARCADE sign (The Depot) | Tech stack | Pick a cartridge |
| `log` | Newsstand, far corner of Old Town | Hackathons | Page through issues |
| `phone` | Phone booth, north side of Neon Row | Contact | Panel with links |

Exhibits are canvas programs in `project/src/exhibits/`. Those marked Live
compute what they show. Where the data is made up, the panel says so.

Recorded demos: put the file in `project/public/videos/` and its path in
`project/public/data/media.json`. Without one, visitors see the display and the
text, never an empty player.

## Things to find

| Find | Count | Content |
|---|---|---|
| Signal shards | 12 | One fact each |
| Vending machines | 7 | One certificate each |
| Rooftops | 7 | Dome, roof garden, radar, observation deck, terrace, antennas, cooling yard |
| Neighbours | 9 | People who stop to talk, each about the building beside them |
| Courier drones | 3 | A hint each |
| Night Run | 17 gates | Best time |
| Old Town court | 1 | A basket |
| Elevated train | 1 | Ride it |
| Past the wall | 1 | See the outskirts |

## Street technology (ADR-010)

| Thing | Where | Shows |
|---|---|---|
| Hologram projector | Beside the door of the six project buildings | One published figure of the project |
| Entry terminal | Sentinel Tower, Cloud Center | What is inside; wakes up at 4.5 m |
| Way-finding totem | All seven stations | The six nearest places, distance and direction, visited or not |
| Next-bus display | Both ends of each bus shelter | Time until a bus really passes |

The same content is available without 3D at `?text=1`.
