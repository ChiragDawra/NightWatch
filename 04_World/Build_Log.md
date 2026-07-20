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
