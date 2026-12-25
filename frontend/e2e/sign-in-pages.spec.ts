import AxeBuilder from '@axe-core/playwright';
import { expect, test } from '@playwright/test';

const WCAG = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'];
const PAGES = {
  'wrong-password': '/staff/sign-in?state=wrong',
  'signed-out': '/staff/sign-in?state=signed-out',
  code: '/staff/sign-in/code',
  'code-wrong': '/staff/sign-in/code?state=wrong',
  'recovery-code': '/staff/sign-in/code?state=recovery',
  'set-up': '/staff/sign-in/set-up',
  'save-codes': '/staff/sign-in/recovery-codes',
  'not-ready': '/staff/beds',
};

for (const [name, url] of Object.entries(PAGES)) {
  for (const [size, width, height] of [
    ['console', 1360, 900],
    ['phone', 390, 844],
    ['small-phone', 320, 640],
  ] as const) {
    test(`${name} is accessible on a ${size}`, async ({ page }, info) => {
      await page.setViewportSize({ width, height });
      await page.goto(url);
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
