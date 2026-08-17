import fs from 'node:fs';
import path from 'node:path';
import { test, expect } from '@playwright/test';

// TASK-003 verification: both exported city GLBs load in a minimal scene
// and stay inside 02_Standards/Performance_Budgets.md desktop budgets.
//
//   Draw calls          < 100
//   Scene triangles     < 500,000
//   Single GLB          < ~3MB post-compression (build-script budget)

const DESKTOP_DRAW_CALLS = 100;
const SCENE_TRIANGLES = 500_000;
const MAX_GLB_BYTES = 3 * 1024 * 1024;

const SCENES = [
  { key: 'rooftop', file: 'rooftop-city-block.glb' },
  { key: 'mainstreet', file: 'main-street.glb' },
];

const modelPath = (f) => path.join(process.cwd(), 'public', 'models', f);

test.describe('TASK-003 city bake & export', () => {
  for (const { key, file } of SCENES) {
    test(`${key}: loads within budget`, async ({ page }) => {
      // --- file size (Export_Pipeline.md step 6 logs this) ---
      const bytes = fs.statSync(modelPath(file)).size;
      expect(bytes, `${file} exists and is non-empty`).toBeGreaterThan(0);
      expect(
        bytes,
        `${file} is ${(bytes / 1024 / 1024).toFixed(2)}MB, budget 3MB`,
      ).toBeLessThan(MAX_GLB_BYTES);

      const consoleErrors = [];
      page.on('console', (m) => {
        if (m.type() === 'error') consoleErrors.push(m.text());
      });
      page.on('pageerror', (e) => consoleErrors.push(String(e)));

      await page.goto(`/?verify=${key}`);

      // The GLB must actually resolve — Suspense would otherwise leave an
      // empty scene that trivially "passes" every budget.
      await page.waitForFunction(() => window.__nightwatch?.model, null, {
        timeout: 30_000,
      });
      await page.waitForFunction(() => window.__nightwatch?.ready === true, null, {
        timeout: 30_000,
      });

      const stats = await page.evaluate(() => ({
        drawCalls: window.__nightwatch.drawCalls,
        triangles: window.__nightwatch.triangles,
        model: window.__nightwatch.model,
      }));

      console.log(
        `[${key}] ${(bytes / 1024).toFixed(0)}KB  ` +
          `meshes=${stats.model.meshes}  ` +
          `geometryTris=${Math.round(stats.model.geometryTriangles)}  ` +
          `drawCalls=${stats.drawCalls}  renderedTris=${stats.triangles}`,
      );

      expect(stats.model.meshes, 'GLB contained meshes').toBeGreaterThan(0);
      expect(
        stats.model.geometryTriangles,
        'Draco decoded to real geometry',
      ).toBeGreaterThan(0);

      expect(
        stats.drawCalls,
        `draw calls ${stats.drawCalls}, budget ${DESKTOP_DRAW_CALLS}`,
      ).toBeLessThan(DESKTOP_DRAW_CALLS);

      expect(
        stats.model.geometryTriangles,
        `triangles ${stats.model.geometryTriangles}, budget ${SCENE_TRIANGLES}`,
      ).toBeLessThan(SCENE_TRIANGLES);

      expect(
        consoleErrors,
        `console errors: ${consoleErrors.join('\n')}`,
      ).toEqual([]);

      await page.screenshot({ path: `test-results/TASK-003-${key}.png` });
    });
  }
});
