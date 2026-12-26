import AxeBuilder from '@axe-core/playwright';
import { expect, test } from '@playwright/test';

const WCAG = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'];
const PAGES = {
  'wrong-password': '/staff/sign-in?draft=demo&state=wrong',
  'signed-out': '/staff/sign-in?draft=demo&state=signed-out',
  code: '/staff/sign-in/code?draft=demo',
  'code-wrong': '/staff/sign-in/code?draft=demo&state=wrong',
  'recovery-code': '/staff/sign-in/code?draft=demo&state=recovery',
  'set-up': '/staff/sign-in/set-up?draft=demo',
  'new-password': '/staff/sign-in/new-password?draft=demo',
  'save-codes': '/staff/sign-in/recovery-codes?draft=demo',
  'not-ready': 'Kitchen lead',
};

for (const [name, url] of Object.entries(PAGES)) {
  for (const [size, width, height] of [
    ['console', 1360, 900],
    ['phone', 390, 844],
    ['small-phone', 320, 640],
  ] as const) {
    test(`${name} is accessible on a ${size}`, async ({ page }, info) => {
      await page.setViewportSize({ width, height });
      if (url.startsWith('/')) {
        await page.goto(url);
      } else {
        await page.goto('/staff/sign-in');
        await page.getByRole('button', { name: url }).click();
        await page.waitForURL('**/staff/kitchen');
        await expect(page.getByRole('heading', { level: 1, name: 'Kitchen' })).toBeVisible();
      }
      await page.waitForSelector('html[data-ready="true"]');
      await page.evaluate(() => document.fonts.ready);
      await page.screenshot({ path: info.outputPath(`${name}.${size}.png`), fullPage: true });
      const { violations } = await new AxeBuilder({ page }).withTags(WCAG).analyze();
      expect(violations).toEqual([]);
      const overflow = await page.evaluate(
        () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
      );
      expect(overflow, 'no sideways scrolling').toBe(0);
    });
  }
}
