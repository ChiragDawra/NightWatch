import { defineConfig } from '@playwright/test';

// NW_BROWSER points at any installed Chromium-based browser, for machines where
// `npx playwright install` has not been run.
const mac = process.platform === 'darwin';

export default defineConfig({
  workers: 1, // each page is a full 3D scene
  testDir: './tests',
  timeout: 60_000,
  expect: {
    toHaveScreenshot: { maxDiffPixelRatio: 0.02 },
  },
  use: {
    baseURL: 'http://localhost:5173',
    viewport: { width: 1280, height: 720 },
    launchOptions: {
      executablePath: process.env.NW_BROWSER || undefined,
      args: mac ? ['--use-angle=metal', '--enable-gpu-rasterization', '--ignore-gpu-blocklist'] : ['--ignore-gpu-blocklist'],
    },
  },
  webServer: {
    command: 'npm run dev',
    url: 'http://localhost:5173',
    reuseExistingServer: true,
    timeout: 30_000,
  },
});
