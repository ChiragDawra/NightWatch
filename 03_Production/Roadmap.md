# Roadmap — 7 Day Vertical Slice

Fallback triggers are explicit: if a benchmark is missed, cut scope
immediately rather than letting it slide into later days.

**Day 1 — Scaffold & Harness**
Vite + R3F + drei + GSAP + Theatre.js + Zustand project scaffold.
Playwright harness stood up (screenshot diff + draw-call + FPS
assertions) before any real scene work begins. CLAUDE.md, this Production
OS, and SPEC files finalized.

**Day 2 — City (Blender)**
Rooftop + main-street modular building kit built, instanced, baked, and
exported per `Export_Pipeline.md`. Benchmark: scene passes
`Performance_Budgets.md` on import, verified via harness, **before**
moving to Day 3.
> Fallback: if this benchmark is missed, simplify the skyline to a flat
> instanced backdrop and cut the second swing zone from Phase 1 scope now.

**Day 3 — Character**
Original avatar modeled/rigged (Rigify or Mixamo auto-rig), sit/stand/
backflip/fall clips sourced from Mixamo and adapted, imported and playing
in-engine via `useAnimations`.
> Fallback: if the custom model isn't rig-ready in time, use a CC0
> Quaternius base mesh reskinned with the NightWatch palette rather than
> blocking the week on original modeling.

**Day 4 — Camera Choreography**
Theatre.js sequence (or GSAP fallback) for the rooftop orbit intro, bound
to scroll via `useScroll`/ScrollTrigger.

**Day 5 — Hologram + Audio**
Hologram panel shader, CRT power-off effect, Jarvis beep, ambient wind/
traffic via Howler.
> Fallback: if the backflip/dive motion-blur transition isn't reading
> well by end of day, replace it with a hard cut + speed-line overlay.

**Day 6 — Swing + Interaction**
Scripted swing on a spline, landing, one clickable building with an info
reveal.

**Day 7 — Performance Pass & Deploy**
Draco/KTX2 verification, progressive loading, mobile tier detection +
fallback, final Playwright budget pass, deploy.

---

# Phase 3 — Cinematic Upgrade (ADR-007)

Rule for every stage: layout, colliders, landmarks, collectibles, controls
and interface stay as they are, and `project/tests/` must still pass.

| Stage | What changes | Bottleneck it answers |
|---|---|---|
| 1. Hero | Anatomical mesh, suit with baked normal, roughness and glow maps, motion-capture clips, foot placement, web strands | Hand-sculpted 14k-triangle body, keyed poses |
| 2. City | Photo-scanned surfaces, window frames, interiors behind glass, cornices, balconies, pipes, wires, clutter, denser neon | Flat vertex colour, no surface texture |
| 3. Light | Neon spill in the bake, haze that takes the colour of nearby light, sky reflection | Emissive-only mirror, flat fog |
| 4. Street | Asphalt with cracks, patches and puddles; rain rings; full-scene mirror near the camera | One wetness value for the whole road |
| 5. Life | Modelled cars with paint reflections, changing traffic lights, flicker, rain, steam | Extruded car blocks, static signals |
| 6. Camera and film | Damping, framing, occlusion handling; ambient occlusion, bloom, grade, grain | Comic filter |
| 7. Budget | Two asset tiers, distance levels, deferred detail file, quality setting | Phone tier already at 60 draw calls against 50 |

---

# Phase 4 — Open city (ADR-008)

Built on top of Phase 3. Layout, places and controls did change here; the
tests were rewritten to match.

| Stage | What it adds |
|---|---|
| 1. World | 36 blocks, 2.3 times the area, seven parts of town, loaded block by block |
| 2. Rooms | Furnished interiors rendered in Blender, shown with depth behind every window |
| 3. Contact | Solid posts, cars, bins, hydrants, each with its own response |
| 4. Movement | Wall run, dash, glide, launch, slam, thrown line |
| 5. Discovery | Street posters, vending machines, drones, train, court, outskirts |
| 6. Guide | Map, minimap, tracking, fast travel, progress |
| 7. Weather | Rain, clear and storm from one shared value |
