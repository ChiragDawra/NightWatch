# Spec: Technical Implementation Baseline

**Covers task(s):** TASK-001, TASK-005, TASK-009

## Requirements
- Project scaffolded per `02_Standards/Web_Pipeline.md` exactly — don't
  substitute libraries without an Architecture Decision.
- GLB import via drei's `useGLTF`, with Draco decoder path configured to
  a self-hosted decoder (not the CDN default) and running in a Web
  Worker.
- Narrative/beat state centralized in one Zustand store — every system
  (camera, hologram, audio, interaction) reads from it rather than
  tracking its own local "what beat are we on" state.
- Progressive loading: rooftop scene's GLB preloaded and prioritized;
  main-street scene's GLB can lazy-load during the intro orbit (it's not
  visible yet, there's time).
- Mobile tier detection at init: reduce texture resolution, disable
  Bloom/post-processing, and cap pixel ratio on detected lower-tier
  devices. See `02_Standards/Performance_Budgets.md` for exact numbers.
- Full Playwright verification harness (screenshot diff + draw-call +
  FPS assertions) must exist and pass before any task is marked DONE —
  this is itself part of TASK-001, not optional infrastructure.
