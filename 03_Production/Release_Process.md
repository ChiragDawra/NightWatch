# Release Process

Phase 1 has one release target: a deployed, publicly reachable build of
the vertical slice.

1. Final Playwright verification suite passes in full (all budgets, all
   scene screenshots) on a clean checkout.
2. Build with Vite production build (`vite build`), confirm output size
   against the ~15MB Phase 1 payload budget in
   `02_Standards/Performance_Budgets.md`.
3. Deploy to a static host (Vercel/Netlify/Cloudflare Pages — free tier,
   no budget constraint issue).
4. Smoke-test the deployed URL manually: rooftop loads, scroll triggers
   hologram + power-off, backflip + swing play, building click works, on
   both a desktop browser and a phone browser.
5. Log the release in `04_World/Build_Log.md` with the deployed URL and
   date.
