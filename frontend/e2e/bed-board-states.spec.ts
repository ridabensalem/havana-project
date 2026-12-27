import AxeBuilder from '@axe-core/playwright';
import { BrowserContext, expect, Page, test } from '@playwright/test';

/* Apart from bed-board.spec.ts: these pictures need the demo evening as it was. */
const WCAG = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'];

async function open(context: BrowserContext, persona = 'dana', address = '/staff/beds') {
  await context.request.post('/api/v1/demo/login', { data: { persona } });
  const page = await context.newPage();
  await page.goto(address);
  await page.waitForSelector('html[data-ready="true"]');
  return page;
}

test.beforeAll(async ({ request }) => {
  await request.post('/api/v1/demo/reset');
});

const STATES = [
  'as it is',
  'taken',
  'taken-none',
  'nobody-waiting',
  'not-confirmed',
  'no-connection',
  'loading',
  'load-failed',
  'no-beds',
  'saved',
];

for (const state of STATES) {
  test(`${state}: accessible and no sideways scrolling on every size`, async ({ browser }) => {
    const page = await open(
      await browser.newContext(),
      'dana',
      state === 'as it is' ? '/staff/beds' : `/staff/beds?draft=demo&state=${state}`,
    );
    for (const [width, height] of [
      [1360, 900],
      [390, 844],
      [320, 640],
    ] as const) {
      await page.setViewportSize({ width, height });
      const { violations } = await new AxeBuilder({ page }).withTags(WCAG).analyze();
      expect(violations, `at ${String(width)} wide`).toEqual([]);
      const overflow = await page.evaluate(
        () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
      );
      expect(overflow, `at ${String(width)} wide`).toBe(0);
    }
  });
}
