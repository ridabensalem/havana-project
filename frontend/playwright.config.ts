import { defineConfig } from '@playwright/test';

/** Needs the running system. CHROME_PATH uses an installed Chrome, as in design/check. */
export default defineConfig({
  testDir: 'e2e',
  fullyParallel: true,
  forbidOnly: !!process.env['CI'],
  outputDir: 'e2e/results',
  use: {
    baseURL: process.env['APP_URL'] ?? 'http://localhost:8080',
    locale: 'en-GB',
    launchOptions: { executablePath: process.env['CHROME_PATH'] || undefined },
  },
});
