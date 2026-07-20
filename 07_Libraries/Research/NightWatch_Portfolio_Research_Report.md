# NightWatch Portfolio — Technical & Creative Build Spec (Research Report)

## TL;DR
- **A literal-3D (Three.js/React Three Fiber) cinematic web experience matching your NightWatch concept is technically feasible and has proven award-winning precedents** — but the full arc (both swings + wanted board + tech-stack cartridges + contact zoom) is NOT achievable at quality in 7 days solo. Ship a **polished vertical slice**: rooftop intro → hologram about-me → CRT power-off → backflip → one scripted swing to a landing + one clickable building. Defer the rest to Phase 2.
- **The winning architecture is R3F + drei + GSAP ScrollTrigger + Theatre.js**, with a low-poly instanced city (baked lighting, matcaps, no real-time shadows), a Mixamo-rigged CC0 humanoid (never actual Spider-Man — build an original "web-slinger"), and a scripted camera on a spline driven by scroll progress. Award-winning references (Bruno Simon, The Monolith Project at 60fps across 13 scenes, Igloo Inc, Lusion) confirm the pattern and the performance budgets.
- **For Claude Code, the single biggest success factor is a lean CLAUDE.md (<200 lines) plus per-task Playwright "self-verification"** (WebGL canvas screenshot diffs + draw-call/FPS budget assertions), with the build decomposed into small, independently gradable tasks under a research→plan→execute→review loop.

## Key Findings

### 1. Feasibility & architecture — the concept is buildable, the timeline is the constraint
The exact ingredients you want — a real 3D city, a rigged humanoid doing sit/stand/backflip/swing, scroll-and-click-driven cinematic camera, and holographic HTML/UI over the 3D scene — are all standard, well-trodden R3F patterns. The risk is not "can it be done" but "how much of it in a week." Real-time 3D scroll-films exist and win awards: **The Monolith Project** (creator Ethan Chiu, documented in a Codrops case study, Nov 29 2025) is a 13-scene scroll-driven WebGL "short film" built with Three.js + React Three Fiber + GSAP, whose modular systems keep the experience smooth at 60fps while allowing each scene its own identity. **Bruno Simon's** drivable-car portfolio is the canonical game-style site — and instructively, it uses no real lights or shadows at all (see §4).

### 2. Recommended tech stack (opinionated)
- **React Three Fiber (R3F)** + **@react-three/drei** — declarative Three.js; drei gives you `useGLTF`, `useAnimations`, `PerspectiveCamera`, `CameraControls`, `Html` (for holographic overlays anchored in 3D), `Environment`, `ScrollControls/useScroll`, `Instances`, and `Bounds` out of the box.
- **GSAP ScrollTrigger** for scroll-state orchestration + **Theatre.js** (`@theatre/core`, `@theatre/studio`, `@theatre/r3f`) for keyframing the cinematic camera. The dominant pattern: bind scroll progress to a Theatre.js sequence playhead (`sheet.sequence.position = scroll.offset * sequenceLength`) inside `useFrame`. Theatre.js gives a visual keyframe editor in-browser; GSAP handles scroll logic and discrete state transitions.
- **@react-three/postprocessing** for Bloom (essential for the neon/hologram glow) and selective glow.
- **Physics: optional and deferrable.** The first swing is scripted — do NOT build a physics rope for Phase 1. Animate the character along a spline (Catmull-Rom curve) with a Mixamo swing clip playing on top. Real pendulum/rope physics (Rapier via `@react-three/rapier`) is a Phase 2 upgrade.
- **Vite** as bundler; **Zustand** for cross-component scene/narrative state.

### 3. Assets — buy/borrow, do not model from scratch
- **City:** Use low-poly stylized building packs and **instance** them. Sketchfab has CC/CC0 night-city packs; **Kenney (CC0)** and **Quaternius (CC0)** are the safest licensing. jeromeetienne's `threex.proceduralcity` builds a whole city merged into a single geometry / single draw call, using vertex-color fake ambient occlusion. A practical hybrid: hero buildings near camera + a procedurally instanced skyline behind.
- **Character:** **Mixamo** auto-rigs a humanoid and provides sitting, standing, backflip, and falling/diving clips royalty-free. Start from a **CC0 base mesh** (Quaternius Universal Base Characters, ~13k tris, humanoid rig) so you own the mesh, then apply Mixamo animations via drei's `useAnimations`.
- **Licensing / IP — critical:** Do **NOT** build literal Spider-Man. Marvel/Disney hold both copyright and trademark on the character. Fair use is narrow and fact-specific; a homemade image only needs to be "substantially similar" to infringe. Build an **original web-slinger avatar**: different silhouette, mask, color palette, name. Mixamo assets are royalty-free for personal and commercial use — you just can't redistribute the raw files standalone.

### 4. Performance budgets (the hard constraints)
- **Draw calls are the silent killer, not polygons.** Target **under 100 draw calls** desktop, **under 50 mobile**. `InstancedMesh` renders thousands of buildings in 1 draw call, or merge static geometry with `BufferGeometryUtils`. Check live with `renderer.info.render.calls`.
- **Lighting:** No real-time shadows in a night city. Use **baked lighting / matcaps**. Bruno Simon's portfolio uses zero real lights — shadows are baked in Blender and saved as PNG-8 files, combined with matcap shading. Lusion similarly pre-renders normal/AO/thickness/diffuse-illumination maps combined with matcaps for real-time translucency.
- **Assets:** glTF/GLB + **Draco** mesh compression (Bruno Simon reports 50-70% size reduction). Add **KTX2/Basis** textures, which stay compressed in VRAM (4-8x less GPU memory, 2-4x smaller on disk vs PNG/JPEG). Total scene budget under ~500k triangles.
- **Loading:** Progressive/streaming — rooftop opening appears fast (target first paint < 1.5s), later zones lazy-load. Draco decode runs in a Web Worker.
- **Mobile fallback:** Detect device tier at init; fewer instances, smaller textures, no post-processing, lower pixel ratio. R3F's `performance.regress()` scales quality dynamically on movement.

### 5. Claude Code execution structure
- **CLAUDE.md ≤ 200 lines**, project-specific constraints only. Don't put general advice Claude can infer from the repo.
- **Decompose into small, independently verifiable tasks** under a research→plan→execute→review→ship loop. Use a fresh context/subagent per task to avoid context-window degradation — quality drops noticeably starting around ~40% context use.
- **Self-verifying tasks via Playwright:** WebGL canvas cannot be read with `getImageData` — use `toDataURL()` or screenshot comparison. Use `toHaveScreenshot` with `maxDiffPixelRatio ~0.02`; assert the canvas is not blank; read `renderer.info.render.calls`/FPS to enforce the performance budget as an actual test. Every task ends with evidence (screenshot + numbers), not a claim of success.
- **One source of truth:** a SPEC the agent implements from; a reviewer step checks the diff against spec, flagging only gaps that affect correctness. Pin browser versions in CI so a Playwright upgrade doesn't invalidate baseline screenshots.

### 6. Realistic 7-day plan — vertical slice, not full arc
Solo-dev benchmarks put a polished first slice at 2-8 weeks in game-dev contexts. A believable, polished NightWatch vertical slice in 7 days is aggressive but doable if scope is frozen hard. Attempting the full arc at low fidelity would produce something that feels like a broken tech demo — the opposite of the "AAA cinematic" goal.

## Reference sites (verified stacks)
- **Bruno Simon** (bruno-simon.com) — Three.js + Cannon.js + Howler.js, Blender→glTF+Draco. Zero real lights (matcaps + PNG-8 baked shadows). MIT-licensed source on GitHub — the single best study resource.
- **The Monolith Project** — Three.js + React Three Fiber + GSAP, custom deferred rendering pipeline, 60fps across 13 scroll-driven scenes. FWA/Awwwards/GSAP Showcase. Closest single analog to this concept.
- **Igloo Inc** (studio Abeto) — Three.js, three-mesh-bvh, Svelte, GSAP, Vite. WebGL-rendered UI for performance. Awwwards SOTD.
- **Lusion** (lusion.co) — Three.js (WebGL/WebGPU), Houdini FX + Redshift, 16-bit-packed vertex-animation textures, pre-baked matcap/AO/thickness. Awwwards Site of the Month.

Note: none of these publicly state a draw-call count, and none use Theatre.js (they use GSAP or hand-coded camera easing) — Theatre.js remains a sound recommendation by pattern-fit, not one proven by these four sites.

## Recommendations
**Phase 1 (Week 1) — Vertical slice, frozen scope.** Rooftop intro → hologram about-me → CRT power-off → backflip → ONE scripted swing → landing → ONE clickable building. See `03_Production/Roadmap.md` for the day-by-day breakdown and fallback triggers derived from this report.

**Phase 2 (defer explicitly):** second swing zone, wanted board, tech-stack "cartridges," phone-zoom contact transition, physics-based user-controlled swinging, additional streets/zones.

## Caveats
- Draw-call figures for the reference sites are not published — the budgets come from general Three.js performance guides, not the award sites themselves.
- Theatre.js is a recommendation by pattern-fit, not proven by the cited award sites. GSAP timelines + spline cameras are a fully sufficient Plan B.
- Mixamo is offered as a "limited duration technology preview" — download and archive clips used now.
- IP risk is real and non-negotiable: any visual or naming resemblance to Spider-Man invites a takedown even for a free, non-commercial site.
- KTX2 memory savings are 4-8x, not 10x+ — plan texture budgets against uncompressed VRAM footprint, not file size.
- Solo-dev timeline data (2-8 weeks for a first slice) comes from game-dev contexts; 7 days remains aggressive and depends on Claude Code not losing context — the per-task self-verification harness is the mechanism most protecting the timeline.
