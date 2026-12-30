# Spec: Swing & Interaction System

**Covers task(s):** TASK-008

## Intent
The scripted first swing, landing, and the visitor's first real
interaction (clicking a building).

## Requirements
- **Swing is scripted, not physics-simulated**, in Phase 1 — character
  and camera follow a Catmull-Rom spline authored to feel like a real
  swing arc (per `01_Knowledge/Principles.md`, reuse/simplicity over
  building rope physics this week). A web-line drawn from hand to an
  off-screen anchor point sells the illusion.
- Swing clip (from Mixamo, adapted) plays on the character rig, blended
  with the spline motion so the character's body pose matches the arc's
  physical logic (leading with the swing direction, etc.).
- **Landing:** character settles into a stand/idle pose at the landing
  point in the main-street scene.
- **Look-and-wait:** after landing, character orients toward the
  designated clickable building; scene idles here waiting for input — no
  auto-advance.
- **Click interaction:** raycast on the building mesh; on click, reveal an
  info panel (reuse the hologram visual language from spec 05 for
  consistency) with "what this is about" content, supplied by the project
  owner.

## Out of scope for Phase 1
The second swing zone, the wanted board, and anything past the first
click reveal — all Phase 2.

## Free play (ADR-002, ADR-008)

After the landing the visitor plays freely. This section replaces the
out-of-scope note above for everything built since Phase 1.

### Movement
| Move | Keys | Rule |
|---|---|---|
| Swing | Hold Space in the air | The line always meets a real facade. Speed carries over from the arc. |
| Pull | Shift while swinging | Once per swing |
| Zip | Q or right click | To the ledge under the reticle. Space on arrival launches off it. |
| Dash | Shift in the air | One, refilled by the ground, a wall, a swing or a zip |
| Glide | Hold G in the air | Height becomes distance; steam vents lift |
| Climb | Walk at a facade | Hand over hand; Shift runs straight up. 104 m at most |
| Wall run | Meet a facade from the side in the air | Lasts 1.5 s |
| Dive | C | Above 19 m/s it lands as a slam that throws loose objects |
| Throw a line | Click or F | Far objects fly in, near ones fly off, heavy ones shake |

### Contact
Every street object is solid. The response scales with impact speed.

| Object | Response |
|---|---|
| Bins, crates, cones, bags, barrels, boards | Fly, tumble, bounce, come to rest; return home once out of sight |
| Lamp posts, traffic lights | Sway and flicker; a hard hit puts the lamp out for a while |
| Parked cars | Rock and slide on their springs, set off an alarm, dent when hit hard |
| Moving cars | Brake and sound the horn for a person ahead; knock a person down if they cannot stop |
| Hydrants | Break off and throw a jet that lifts the player |
| Vending machines | Drop a certificate |

### The wall
Crossable. Beyond it a 25 s signal countdown runs and a storm starts. At zero,
or past the last 2.5% of the world, the player is put back on the nearest
street.

## Buildings, people and street technology (ADR-009, ADR-010)

### Buildings
| Step | Rule |
|---|---|
| Go in | Eight buildings have an open door. A room loads and draws only near its glass front. |
| E at the door | Opens that building's panel: name, description, stack, figures, exhibits, links |
| E at an exhibit | Opens the panel on that exhibit; the camera looks for a view no column blocks |
| Arrow keys | Move between exhibits |
| Video | Plays inside the panel when `project/public/data/media.json` names one |
| Escape | Closes. The player stands exactly where they stood. |

Links open only when pressed, in a new tab. Nothing leaves the game by itself.

### Station
E opens the list of stops. Choosing one takes about 2 s and ends on that stop's
stairs.

### People
Walkers wait at the kerb for a gap, cross on the zebra and go around whatever
stands in the way. Drivers brake for walkers and for the player. Nine people
stop for a conversation: E to talk, E for the next line, Escape to leave.

### Street technology
Holograms, door terminals and station totems wake up as the player comes close.
At most one hologram exists at a time.
