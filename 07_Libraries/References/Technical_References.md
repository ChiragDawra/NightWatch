# Technical References

Notable real-time 3D cinematic/scroll-driven sites studied for this
project's architecture (full detail in
`07_Libraries/Research/NightWatch_Portfolio_Research_Report.md`):

- **Bruno Simon** (bruno-simon.com) — Blender→glTF+Draco pipeline, zero
  real-time lights (matcap + baked shadows). Closest analog for the
  "baked over real-time" standard.
- **The Monolith Project** (via Codrops/webgpu.com case study) — R3F +
  GSAP, 13 scroll-driven scenes at 60fps. Closest analog for the overall
  narrative-scroll structure.
- **Igloo Inc** (Abeto studio, Awwwards case study) — Three.js +
  three-mesh-bvh + Svelte + GSAP, WebGL-rendered UI for performance.
  Reference for keeping UI/3D integration performant.
- **Lusion** (lusion.co) — pre-baked matcap/AO/thickness maps for
  real-time translucency, vertex-animation texture compression. Reference
  for the asset-baking philosophy applied throughout this spec.

Key libraries: React Three Fiber, @react-three/drei, GSAP ScrollTrigger,
Theatre.js, @react-three/postprocessing, Howler.js, gltf-transform.
