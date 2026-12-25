import { defineConfig } from '@playwright/test';

/** Needs the running system. CHROME_PATH uses an installed Chrome, as in design/check. */
export default defineConfig({
  testDir: 'e2e',
  fullyParallel: true,
  forbidOnly: !!process.env['CI'],
  outputDir: 'e2e/results',
  // The bed board and the form both change the one demo evening, so they take turns.
  projects: [
    { name: 'sign-in', testMatch: 'sign-in*.spec.ts' },
    { name: 'bed-board', testMatch: 'bed-board.spec.ts' },
    { name: 'new-guest', testMatch: 'new-guest.spec.ts', dependencies: ['bed-board'] },
  ],
  use: {
    baseURL: process.env['APP_URL'] ?? 'http://localhost:8080',
    locale: 'en-GB',
    launchOptions: { executablePath: process.env['CHROME_PATH'] || undefined },
  },
});
