import AxeBuilder from '@axe-core/playwright';
import { Browser, BrowserContext, expect, Page, test } from '@playwright/test';

const WCAG = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'];
const BOARD = '/api/v1/sites/harbour-street/board';

async function open(context: BrowserContext, persona = 'dana', address = '/staff/beds') {
  await context.request.post('/api/v1/demo/login', { data: { persona } });
  const page = await context.newPage();
  await page.goto(address);
  await page.waitForSelector('html[data-ready="true"]');
  return page;
}

const reset = (page: BrowserContext) => page.request.post('/api/v1/demo/reset');
const bed = (page: Page, name: string) => page.getByRole('button', { name });

async function twoWorkers(browser: Browser): Promise<[Page, Page]> {
  const [one, two] = [await browser.newContext(), await browser.newContext()];
  await reset(one);
  const pages: [Page, Page] = [await open(one), await open(two, 'helena')];
  // Both follow live updates before the clock starts.
  for (const page of pages) await expect(page.getByText('Updates by itself.')).toBeVisible();
  await pages[1].waitForTimeout(1_000);
  return pages;
}

// They share one demo evening, so they take turns.
test.describe('the bed board', () => {
  test.describe.configure({ mode: 'serial' });

  test('two open browsers show the same change within 2 seconds', async ({ browser }) => {
    const [dana, helena] = await twoWorkers(browser);
    const steps: [Page, Page, string, string][] = [
      [dana, helena, 'Hold bed for Sami', '1-07 Sami, held'],
      [dana, helena, 'Release bed', '1-07 Free'],
    ];
    for (const [actor, watcher, button, result] of steps) {
      await bed(actor, button).click();
      const pressed = Date.now();
      await expect(bed(watcher, result)).toBeVisible({ timeout: 2_000 });
      console.log(`"${button}" reached the other browser in ${String(Date.now() - pressed)} ms`);
      await expect(bed(actor, result)).toBeVisible();
    }
    await bed(helena, '1-11 Cleaning').click();
    await bed(helena, 'Mark as ready').click();
    await expect(bed(dana, '1-11 Free')).toBeVisible({ timeout: 2_000 });
    await expect(bed(dana, 'Free 7')).toBeVisible();
  });

  test('someone who loses the bed hears why and gets another one', async ({ browser }) => {
    const [dana, helena] = await twoWorkers(browser);
    const sends: string[] = [];
    dana.on('request', (request) => {
      if (request.method() === 'POST') sends.push(request.url());
    });
    await bed(dana, '4-01 Free').click();
    // Dana's screen hears nothing, so she presses the button for a bed that is gone.
    await dana.route(`**${BOARD}`, (route) => route.abort());
    await bed(helena, '4-01 Free').click();
    await bed(helena, 'Hold bed for The Haddad family').click();
    await expect(bed(helena, '4-01 Family, held')).toBeVisible();
    await expect(dana.getByText('No connection.')).toBeVisible();
    await expect(bed(dana, '4-01 Free')).toBeVisible();
    await dana.unroute(`**${BOARD}`);
    await expect(bed(dana, '4-01 Family, held')).toBeVisible({ timeout: 8_000 });
    expect(sends).toEqual([]);

    // Now a real race: Joel gets 1-07 while Dana is choosing it for Sami.
    await bed(dana, '1-07 Free').click();
    await bed(helena, '1-07 Free').click();
    await bed(helena, 'Joel').click();
    await bed(helena, 'Hold bed for Joel').click();
    await expect(dana.getByRole('alert')).toHaveText('Someone else took this bed');
    await expect(dana.getByText('It is now held for Joel. Sami still needs a bed.')).toBeVisible();
    await bed(helena, '1-11 Cleaning').click();
    await bed(helena, 'Mark as ready').click();
    await bed(dana, 'Bed 1-11 Room 1, men').click();
    await bed(dana, 'Hold bed for Sami').click();
    await expect(bed(helena, '1-11 Sami, held')).toBeVisible();
  });

  test('the server refuses a bed that is already held, and the panel explains it', async ({
    browser,
  }) => {
    const [dana, helena] = await twoWorkers(browser);
    await bed(dana, '1-07 Free').click();
    // Dana's request waits until Helena has the bed.
    let go: () => void = () => undefined;
    const helenaIsDone = new Promise<void>((done) => (go = done));
    await dana.route('**/api/v1/bed-holds', async (route) => {
      await helenaIsDone;
      await route.continue();
    });
    const answer = dana.waitForResponse('**/api/v1/bed-holds');
    await bed(dana, 'Hold bed for Sami').click();
    await bed(helena, '1-07 Free').click();
    await bed(helena, 'Emre').click();
    await bed(helena, 'Hold bed for Emre').click();
    await expect(bed(helena, '1-07 Emre, held')).toBeVisible();
    go();
    expect((await answer).status()).toBe(409);
    await expect(dana.getByRole('alert')).toHaveText('Someone else took this bed');
    await expect(dana.getByText('No other free bed here suits Sami.')).toBeVisible();
  });

  test('without an answer a hold never looks confirmed, and is asked once', async ({ browser }) => {
    const context = await browser.newContext();
    await reset(context);
    const page = await open(context);
    const keys: (string | undefined)[] = [];
    // The request arrives, but the answer gets lost on the way back.
    await page.route('**/api/v1/bed-holds', async (route) => {
      keys.push(route.request().headers()['idempotency-key']);
      if (keys.length > 1) return route.continue();
      await route.fetch();
      await context.setOffline(true);
      return route.abort();
    });
    await bed(page, 'Hold bed for Sami').click();
    await expect(page.getByText('Not confirmed')).toBeVisible();
    await expect(page.getByText('No connection.')).toBeVisible();
    await expect(bed(page, '1-07 Free')).toBeVisible();
    await expect(page.getByText('Held for')).toHaveCount(0);
    await context.setOffline(false);
    await expect(page.getByText('Held for Sami')).toBeVisible({ timeout: 10_000 });
    expect(new Set(keys).size).toBe(1);
    const board = (await (await context.request.get(BOARD)).json()) as { counts: object };
    expect(board.counts).toMatchObject({ free: 5, held: 3 });
  });

  test('works with the keyboard only', async ({ browser }) => {
    const context = await browser.newContext();
    await reset(context);
    const page = await open(context);
    const press = async (name: string, key: string) => {
      const target = bed(page, name);
      for (let i = 0; i < 60; i++) {
        await page.keyboard.press('Tab');
        if (await target.evaluate((element) => element === document.activeElement)) break;
      }
      await expect(target).toBeFocused();
      await expect(target).toHaveCSS('outline-width', '3px');
      await page.keyboard.press(key);
    };
    await press('Free 6', 'Space');
    await expect(bed(page, 'Free 6')).toHaveAttribute('aria-pressed', 'true');
    await expect(bed(page, '1-01 Old Tom')).toHaveCSS('opacity', '0.22');
    await press('4-02 Free', 'Enter');
    await press('Hold bed for The Haddad family', 'Enter');
    await expect(bed(page, '4-02 Family, held')).toBeVisible();
    const heading = page.getByRole('heading', { name: 'Bed 4-02' });
    await expect(heading, 'focus is not lost').toBeFocused();
    await press('Release bed', 'Enter');
    await expect(bed(page, '4-02 Free')).toBeVisible();
    await expect(heading).toBeFocused();
  });

  test('a kitchen worker opens neither the page nor its data', async ({ browser }) => {
    const context = await browser.newContext();
    const asked: string[] = [];
    context.on('request', (request) => asked.push(new URL(request.url()).pathname));
    const page = await open(context, 'tomas');
    await expect(page).toHaveURL(/\/staff\/kitchen$/);
    await expect(page.getByRole('link', { name: 'Beds' })).toHaveCount(0);
    expect(asked.filter((path) => /board|live/.test(path))).toEqual([]);
    for (const address of [BOARD, '/api/v1/live?site=harbour-street']) {
      const answer = await context.request.get(address);
      expect(answer.status()).toBe(403);
      expect(await answer.text()).not.toMatch(/Sami|Rosa|Kofi/);
    }
  });

  test('a manager sees no button for a page they cannot open', async ({ browser }) => {
    const page = await open(await browser.newContext(), 'helena');
    await expect(page.getByRole('heading', { name: 'Beds at Harbour Street' })).toBeVisible();
    await expect(page.getByRole('link', { name: 'Register a guest' })).toHaveCount(0);
  });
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
