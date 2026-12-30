import { test, expect } from '@playwright/test';

// TASK-001 baseline harness: app loads, canvas is non-blank, and the
// renderer stats bridge (draw calls + FPS) is readable. Numbers are
// trivial on the placeholder scene; real budgets are asserted from
// TASK-002 onward per 02_Standards/Performance_Budgets.md.

test('a shared link shows its picture', async ({ page, request }) => {
  await page.goto('/?text=1');
  const meta = await page.evaluate(() =>
    Object.fromEntries([...document.querySelectorAll('meta[property^="og:"]')].map((m) => [m.getAttribute('property'), m.content])));
  // services that draw previews do not resolve relative addresses
  const image = new URL(meta['og:image']);
  expect(image.protocol).toBe('https:');
  expect(image.origin).toBe(new URL(meta['og:url']).origin);
  // the picture exists in this build, at the size the page promises
  const file = await request.get(image.pathname);
  expect(file.headers()['content-type']).toBe('image/jpeg');
  const size = await page.evaluate(async (src) => {
    const img = Object.assign(new Image(), { src });
    await img.decode();
    return [String(img.naturalWidth), String(img.naturalHeight)];
  }, image.pathname);
  expect(size).toEqual([meta['og:image:width'], meta['og:image:height']]);
});

test('app renders a non-blank canvas with readable stats', async ({ page }) => {
  const consoleErrors = [];
  page.on('console', (msg) => {
    if (msg.type() === 'error') consoleErrors.push(msg.text());
  });
  page.on('pageerror', (err) => consoleErrors.push(String(err)));

  // ?capture keeps the drawing buffer, so the canvas can be read back
  await page.goto('/?capture');

  // Wait for the stats bridge to publish (first sample lands after ~1s).
  await page.waitForFunction(() => window.__nightwatch?.ready === true, null, {
    timeout: 40_000,
  });

  // Canvas exists and is non-blank: sample pixels and require variation
  // from a single flat color across the frame is not enough — require at
  // least one pixel differing from the clear color.
  const nonBlank = await page.evaluate(() => {
    const canvas = document.querySelector('canvas');
    if (!canvas) return false;
    const probe = document.createElement('canvas');
    probe.width = canvas.width;
    probe.height = canvas.height;
    const ctx = probe.getContext('2d');
    ctx.drawImage(canvas, 0, 0);
    const { data } = ctx.getImageData(0, 0, probe.width, probe.height);
    const first = [data[0], data[1], data[2]];
    for (let i = 4; i < data.length; i += 4) {
      if (
        Math.abs(data[i] - first[0]) > 8 ||
        Math.abs(data[i + 1] - first[1]) > 8 ||
        Math.abs(data[i + 2] - first[2]) > 8
      ) {
        return true;
      }
    }
    return false;
  });
  expect(nonBlank, 'canvas should not be a single flat color').toBe(true);

  // Draw-call + FPS reads succeed.
  const stats = await page.evaluate(() => ({
    drawCalls: window.__nightwatch.drawCalls,
    fps: window.__nightwatch.fps,
  }));
  expect(stats.drawCalls).toBeGreaterThan(0);
  expect(stats.fps).toBeGreaterThan(0);

  expect(consoleErrors, `console errors: ${consoleErrors.join('\n')}`).toEqual([]);

  // Screenshot evidence for the task's Verification section.
  await page.screenshot({ path: 'test-results/baseline-evidence.png' });
});
