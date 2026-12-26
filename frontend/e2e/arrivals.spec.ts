import AxeBuilder from '@axe-core/playwright';
import { Browser, BrowserContext, expect, Page, test } from '@playwright/test';

const WCAG = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'];
const ARRIVALS = '/staff/arrivals';

async function open(context: BrowserContext, address = ARRIVALS, persona = 'dana'): Promise<Page> {
  await context.request.post('/api/v1/demo/login', { data: { persona } });
  const page = await context.newPage();
  await page.goto(address);
  await page.waitForSelector('html[data-ready="true"]');
  return page;
}

const button = (page: Page, name: string | RegExp) => page.getByRole('button', { name });
const step = (page: Page, name: string) => page.getByRole('checkbox', { name });

async function twoWorkers(browser: Browser): Promise<[Page, Page]> {
  const pages: [Page, Page] = [
    await open(await browser.newContext()),
    await open(await browser.newContext(), ARRIVALS, 'helena'),
  ];
  await pages[1].waitForTimeout(1_000); // Both follow live updates before the clock starts.
  return pages;
}

// They share one demo evening, so they take turns.
test.describe('arrivals and departures', () => {
  test.describe.configure({ mode: 'serial' });

  test.beforeEach(async ({ context }) => {
    await context.request.post('/api/v1/demo/reset');
  });

  test('works with the keyboard only', async ({ context }) => {
    const page = await open(context);
    const reach = async (name: string | RegExp, role: 'button' | 'checkbox' | 'combobox') => {
      const target = page.getByRole(role, { name });
      for (let i = 0; i < 60; i++) {
        if (await target.evaluate((element) => element === document.activeElement)) break;
        await page.keyboard.press('Tab');
      }
      await expect(target).toBeFocused();
      await expect(target).toHaveCSS('outline-width', '3px');
    };
    await reach('House rules explained', 'checkbox');
    await page.keyboard.press('Space');
    await expect(page.getByText('3 of 5 done')).toBeVisible();
    // Steps are reminders. Two are still open.
    await reach('Check in Emil', 'button');
    await page.keyboard.press('Enter');
    await expect(page.getByText('Emil is checked in to bed 1-09.')).toBeVisible();
    await expect(page.getByRole('heading', { name: 'Check in Emil' })).toBeFocused();

    await reach(/^Check out$/, 'button');
    await page.keyboard.press('Enter');
    await reach(/^Ada /, 'button');
    await page.keyboard.press('Enter');
    await reach('Where are they going?', 'combobox');
    await page.keyboard.type('Prefers');
    await reach('Check out Ada', 'button');
    await page.keyboard.press('Enter');
    await expect(page.getByText('Ada has left. Bed 2-08 needs cleaning.')).toBeVisible();
  });

  test('another worker sees each step and continues', async ({ browser }) => {
    const [dana, helena] = await twoWorkers(browser);
    await step(dana, 'Food needs asked').check();
    await expect(step(helena, 'Food needs asked')).toBeChecked({ timeout: 2_000 });
    await expect(helena.getByText('3 of 5 done')).toBeVisible();
    await button(helena, 'Check in Emil').click();
    await expect(helena.getByText('Emil is checked in to bed 1-09.')).toBeVisible();
    await expect(
      dana.getByText('Emil is not on this list any more. Someone else may have finished.'),
    ).toBeVisible();
  });

  test('checking out someone chosen on the board sends the bed to cleaning', async ({
    browser,
  }) => {
    const [dana, helena] = await twoWorkers(browser);
    await helena.goto('/staff/beds');
    await dana.goto('/staff/beds');
    await button(dana, '1-02 Kofi').click();
    await dana.getByRole('link', { name: 'Go to check out' }).click();
    await expect(dana.getByRole('heading', { name: 'Check out Kofi' })).toBeVisible();
    expect(dana.url()).not.toMatch(/kofi/i);
    await button(dana, 'Check out Kofi').click();
    const where = dana.getByLabel('Where are they going?');
    await expect(where).toBeFocused();
    await expect(dana.getByText('Choose an answer. They may prefer not to say.')).toBeVisible();
    await where.selectOption('Prefers not to say');
    await button(dana, 'Check out Kofi').click();
    await expect(dana.getByText('Kofi has left. Bed 1-02 needs cleaning.')).toBeVisible();
    await expect(button(helena, '1-02 Cleaning')).toBeVisible({ timeout: 2_000 });
  });

  test('a new bed must be shown again', async ({ context }) => {
    const page = await open(context);
    await step(page, 'House rules explained').check();
    await expect(page.getByText('3 of 5 done')).toBeVisible();
    await button(page, 'Choose another bed').click();
    await expect(page.getByRole('heading', { name: 'Another bed for Emil' })).toBeVisible();
    await button(page, 'Hold Bed 1-07').click();
    await expect(button(page, /^Emil .*Bed 1-07 Hold ends in 15 min/)).toBeVisible();
    await expect(page.getByText('1 of 5 done')).toBeVisible();
    await expect(step(page, 'Bed shown')).not.toBeChecked();
    await expect(step(page, 'House rules explained')).toBeChecked();
  });

  test('someone on the way gets a bed first', async ({ context }) => {
    const page = await open(context);
    await button(page, /^Emre /).click();
    await button(page, 'Choose a bed first').click();
    await button(page, /^Hold Bed/).click();
    await expect(button(page, 'Check in Emre')).toBeVisible();
  });

  test('without an answer nobody looks checked in, and it happens once', async ({ context }) => {
    const page = await open(context);
    const keys: (string | undefined)[] = [];
    await page.route('**/api/v1/stays', async (route) => {
      keys.push(route.request().headers()['idempotency-key']);
      if (keys.length > 1) return route.continue();
      await route.fetch();
      await context.setOffline(true);
      return route.abort();
    });
    await button(page, 'Check in Emil').click();
    await expect(page.getByText('Not confirmed')).toBeVisible();
    await expect(page.getByText('is checked in')).toHaveCount(0);
    await context.setOffline(false);
    await expect(page.getByText('Emil is checked in to bed 1-09.')).toBeVisible({
      timeout: 10_000,
    });
    expect(new Set(keys).size).toBe(1);
  });

  test('a step ticked without a connection is saved later', async ({ context }) => {
    const page = await open(context);
    await context.setOffline(true);
    await step(page, 'Food needs asked').check();
    await expect(page.getByText('Not saved yet.')).toBeVisible();
    await expect(page.getByText('2 of 5 done')).toBeVisible();
    await context.setOffline(false);
    await expect(page.getByText('3 of 5 done')).toBeVisible({ timeout: 10_000 });
    await expect(page.getByText('Not saved yet.')).toHaveCount(0);
  });

  test('on a phone, a guest in the list leads to their steps', async ({ context }) => {
    const page = await open(context);
    await page.setViewportSize({ width: 390, height: 844 });
    await button(page, /^Wren /).click();
    const heading = page.getByRole('heading', { name: 'Check in Wren' });
    await expect(heading).toBeInViewport();
    await expect(heading).toBeFocused();
  });

  test('others cannot open it', async ({ context }) => {
    const page = await open(context, ARRIVALS, 'tomas');
    await expect(page).toHaveURL(/\/staff\/kitchen$/);
    const answer = await context.request.get('/api/v1/sites/harbour-street/arrivals');
    expect([403, 404]).toContain(answer.status());
  });
});

const STATES = [
  'start',
  'choose-bed',
  'no-other-bed',
  'hold-ended',
  'bed-taken',
  'no-connection',
  'not-confirmed',
  'check-out-no-plan',
  'nobody-arriving',
  'nobody-leaving',
  'load-failed',
  'saved',
];

for (const state of STATES) {
  test(`${state}: accessible and no sideways scrolling on every size`, async ({ context }) => {
    const page = await open(context, `${ARRIVALS}?draft=demo&state=${state}`);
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
