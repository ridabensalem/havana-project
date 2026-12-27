import { defineConfig } from '@playwright/test';

/** Needs the running system. CHROME_PATH uses an installed Chrome, as in design/check. */
export default defineConfig({
  testDir: 'e2e',
  fullyParallel: true,
  forbidOnly: !!process.env['CI'],
  outputDir: 'e2e/results',
  // These screens all change the one demo evening, so they take turns.
  projects: [
    { name: 'sign-in', testMatch: 'sign-in*.spec.ts' },
    { name: 'bed-board', testMatch: 'bed-board.spec.ts' },
    {
      name: 'bed-board-states',
      testMatch: 'bed-board-states.spec.ts',
      dependencies: ['bed-board'],
    },
    { name: 'new-guest', testMatch: 'new-guest.spec.ts', dependencies: ['bed-board-states'] },
    { name: 'arrivals', testMatch: 'arrivals.spec.ts', dependencies: ['new-guest'] },
    { name: 'journey', testMatch: 'journey.spec.ts', dependencies: ['arrivals'] },
    { name: 'cases', testMatch: 'cases.spec.ts', dependencies: ['journey'] },
    { name: 'kitchen', testMatch: 'kitchen.spec.ts', dependencies: ['cases'] },
    { name: 'public-site', testMatch: 'public-site.spec.ts', dependencies: ['kitchen'] },
    { name: 'admin', testMatch: 'admin.spec.ts', dependencies: ['public-site'] },
    { name: 'outreach', testMatch: 'outreach.spec.ts', dependencies: ['admin'] },
    { name: 'cold-night', testMatch: 'cold-night.spec.ts', dependencies: ['outreach'] },
    {
      name: 'homes-and-gifts',
      testMatch: 'homes-and-gifts.spec.ts',
      dependencies: ['cold-night'],
    },
    { name: 'languages', testMatch: 'languages.spec.ts', dependencies: ['homes-and-gifts'] },
  ],
  use: {
    baseURL: process.env['APP_URL'] ?? 'http://localhost:8080',
    locale: 'en-GB',
    launchOptions: { executablePath: process.env['CHROME_PATH'] || undefined },
  },
});
