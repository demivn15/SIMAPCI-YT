import { defineConfig } from '@playwright/test';

// Cada escena es una prueba E2E y un clip del video. Corren en orden (un solo worker, por nombre
// de archivo) contra el backend y el frontend reales.
export const FRONTEND_URL = process.env.DEMO_FRONTEND_URL ?? 'http://localhost:5173';
export const API_URL = process.env.DEMO_API_URL ?? 'http://localhost:8000';

export default defineConfig({
  testDir: './e2e',
  testMatch: /\d\d-.*\.spec\.ts$/,
  fullyParallel: false,
  workers: 1,
  retries: 0,
  timeout: 120_000,
  expect: { timeout: 15_000 },
  outputDir: './test-results',
  reporter: [['list'], ['json', { outputFile: 'build/e2e-results.json' }]],
  use: {
    baseURL: FRONTEND_URL,
    viewport: { width: 1920, height: 1080 },
    video: { mode: 'on', size: { width: 1920, height: 1080 } },
    locale: 'es-EC',
    timezoneId: 'America/Guayaquil',
    actionTimeout: 20_000,
    launchOptions: {
      slowMo: Number(process.env.DEMO_SLOWMO ?? 200),
      args: ['--hide-scrollbars', '--font-render-hinting=none'],
    },
  },
  projects: [{ name: 'chromium', use: { browserName: 'chromium' } }],
});
