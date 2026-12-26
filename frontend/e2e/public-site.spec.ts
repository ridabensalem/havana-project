import AxeBuilder from '@axe-core/playwright';
import { BrowserContext, expect, Page, test } from '@playwright/test';

const WCAG = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'];

async function open(context: BrowserContext, address: string): Promise<Page> {
  const page = await context.newPage();
  await page.goto(address);
  await page.waitForSelector('html[data-ready="true"]');
  return page;
}
async function openAsManager(context: BrowserContext, address = ''): Promise<Page> {
  await context.request.post('/api/v1/demo/login', { data: { persona: 'helena' } });
  return open(context, `/staff/volunteers${address}`);
}
const button = (page: Page, name: string | RegExp) =>
  page.getByRole('button', { name, exact: true });
const link = (page: Page, name: string | RegExp) => page.getByRole('link', { name, exact: true });
const field = (page: Page, name: string) => page.getByRole('textbox', { name, exact: true });

/** Fills in the form of a shift and opens the link that the demo shows instead of an email. */
async function take(page: Page, code: string, name: string, email: string): Promise<void> {
  await page.goto(`/shifts/${code}`);
  await field(page, 'Your name').fill(name);
  await field(page, 'Your email').fill(email);
  if (await page.getByRole('checkbox').count()) await page.getByRole('checkbox').check();
  await button(page, 'Take this shift').click();
  await link(page, 'Open the link here').click();
  await expect(page.getByRole('heading', { name: 'Your shifts' })).toBeVisible();
}

test.describe('public site', () => {
  test.describe.configure({ mode: 'serial' });
  test.beforeEach(async ({ context }) => {
    // Also forgets how many forms this computer sent.
    await context.request.post('/api/v1/demo/reset');
  });

  test('without JavaScript the page has its words, the phone and a preview', async ({
    browser,
  }) => {
    const context = await browser.newContext({ javaScriptEnabled: false });
    const page = await context.newPage();
    const answer = await page.goto('/');
    await expect(page).toHaveTitle(/^Havana Home Residence: a warm bed tonight/);
    await expect(page.getByRole('heading', { level: 1 })).toHaveText(
      'A warm bed tonight. A home of your own next.',
    );
    const phone = await page.locator('meta[name="shelter-phone"]').getAttribute('content');
    expect(phone).toBeTruthy();
    await expect(page.getByText(`Call ${phone}, at any hour.`)).toBeVisible();
    expect(await answer!.text()).not.toContain('{{');
    const image = await page.locator('meta[property="og:image"]').getAttribute('content');
    expect(image).toMatch(/^https?:\/\//);
    const preview = await context.request.get(new URL(image!).pathname);
    expect(preview.headers()['content-type']).toBe('image/png');
    const shift = await context.request.get('/shifts/serve-dinner-26-dec');
    expect(await shift.text()).not.toContain('{{');
  });

  test('take a shift, open the link and give it back with the keyboard only', async ({
    context,
  }) => {
    const page = await open(context, '/');
    const reach = async (name: string, role: 'button' | 'link' | 'textbox') => {
      const target = page.getByRole(role, { name, exact: true });
      await expect(target).toBeVisible();
      for (let i = 0; i < 40; i++) {
        if (await target.evaluate((element) => element === document.activeElement)) break;
        await page.keyboard.press('Tab');
      }
      await expect(target).toBeFocused();
      await expect(target).toHaveCSS('outline-width', '3px');
    };
    await reach('Take this shift: Serve dinner, Sat 26 Dec', 'link');
    await page.keyboard.press('Enter');
    await expect(page).toHaveTitle('Serve dinner, Havana Home Residence');
    await reach('Your name', 'textbox');
    await page.keyboard.press('Enter');
    await expect(page.getByText('Write your name.')).toBeVisible();
    await expect(field(page, 'Your name Write your name.')).toBeFocused();
    await page.keyboard.type('Ada Example');
    await page.keyboard.press('Tab');
    await expect(page.getByRole('textbox', { name: /^Your email/ })).toBeFocused();
    await page.keyboard.type('ada@example.org');
    await page.keyboard.press('Enter');
    await expect(page.getByRole('heading', { name: 'Look in your email' })).toBeFocused();
    await expect(page.getByText('The shift is not yours yet.')).toBeVisible();
    await reach('Open the link here', 'link');
    await page.keyboard.press('Enter');
    await expect(page.getByText('Serve dinner is yours.')).toBeVisible();
    await expect(page.getByText('Ring the bell and ask for the kitchen')).toBeVisible();
    await reach('I cannot come: Serve dinner', 'button');
    await page.keyboard.press('Enter');
    await expect(button(page, 'Yes, give it back')).toBeFocused();
    await page.keyboard.press('Enter');
    await expect(page.getByText('You have no shifts now.')).toBeVisible();
    await expect(page.getByRole('heading', { name: 'Your shifts' })).toBeFocused();
    expect((await new AxeBuilder({ page }).withTags(WCAG).analyze()).violations).toEqual([]);
  });

  test('two shifts at the same time', async ({ context, browser }) => {
    const manager = await openAsManager(await browser.newContext(), '/new');
    await field(manager, 'What will people do?').fill('Set the tables');
    await manager.getByLabel('Day').fill('2026-12-26');
    await manager.getByLabel('From').fill('19:00');
    await manager.getByLabel('Until').fill('21:00');
    await field(manager, 'How many people').fill('2');
    await button(manager, 'Publish the shift').click();
    await expect(manager.getByText('Set the tables is on the public site.')).toBeVisible();

    const page = await context.newPage();
    await take(page, 'serve-dinner-26-dec', 'Ada Example', 'ada@example.org');
    await expect(page.getByText('Serve dinner is yours.')).toBeVisible();
    await take(page, 'set-the-tables-26-dec', 'Ada Example', 'Ada@Example.org');
    await expect(
      page.getByText('Set the tables is not yours. You have another shift at the same time.'),
    ).toBeVisible();
    await expect(page.getByRole('listitem')).toHaveCount(1);
  });

  test('an old link gets a new one', async ({ context }) => {
    const page = await context.newPage();
    await take(page, 'serve-dinner-26-dec', 'Ada Example', 'ada@example.org');
    await page.goto('/my-shifts#not-a-real-key');
    await expect(
      page.getByRole('heading', { name: 'This link does not work any more' }),
    ).toBeVisible();
    await field(page, 'Your email').fill('ada@example.org');
    await button(page, 'Send me a new link').click();
    await expect(page.getByText('If we know this address, the link is on its way.')).toBeVisible();
    await link(page, 'Open the link here').click();
    await expect(page.getByText('Hello Ada.')).toBeVisible();
    await expect(page.getByRole('listitem')).toHaveCount(1);
  });

  test('without an answer a promise does not look made, and counts once', async ({ context }) => {
    const page = await open(context, '/');
    await expect(page.getByText('25 needed, 9 promised')).toBeVisible();
    await link(page, 'Promise some: Blankets').click();
    await field(page, 'How many can you bring?').fill('5');
    await page.route('**/public/pledges', async (route) => {
      await route.fetch(); // It arrives, but the answer gets lost.
      await route.abort();
      await page.unroute('**/public/pledges');
    });
    await button(page, 'Promise 5 blankets').click();
    await expect(page.getByText('Not sent yet')).toBeVisible();
    await expect(page.getByText('Thank you')).toHaveCount(0);
    await expect(page.getByText('We count on your 5 blankets.')).toBeVisible({ timeout: 15_000 });
    await link(page, 'Back to the list').click();
    await expect(page.getByText('25 needed, 14 promised')).toBeVisible();

    // Someone else was faster.
    await link(page, 'Promise some: Blankets').click();
    await field(page, 'How many can you bring?').fill('11');
    const others = { need: 'blankets', amount: 8 };
    const headers = { 'Idempotency-Key': crypto.randomUUID() };
    await context.request.post('/api/v1/public/pledges', { data: others, headers });
    await button(page, 'Promise 11 blankets').click();
    await expect(
      page.getByText('That is more than we need. We still need 3.', { exact: true }),
    ).toBeVisible();
  });

  test('a visitor finds a gift, and cannot send many forms', async ({ context }) => {
    const page = await open(context, '/');
    await field(page, 'Receipt number').fill('hh-2048');
    await button(page, 'Show my gift').click();
    await expect(page.getByText('It paid for this:')).toBeVisible();
    await field(page, 'Receipt number').fill('HH-9999');
    await page.keyboard.press('Enter');
    await expect(page.getByText('We do not know this number.')).toBeVisible();

    for (let i = 0; i < 10; i++) {
      await context.request.post('/api/v1/public/my-shifts/new-link', {
        data: { email: 'nobody@example.org' },
      });
    }
    await page.goto('/my-shifts');
    await field(page, 'Your email').fill('ada@example.org');
    await button(page, 'Send me a new link').click();
    await expect(page.getByText('You sent many forms. Wait an hour and try again.')).toBeVisible();
  });

  test('a manager sees a certificate and cancels a shift', async ({ context, browser }) => {
    const visitor = await (await browser.newContext()).newPage();
    await take(visitor, 'cook-for-the-shared-table-27-dec', 'Ada Example', 'ada@example.org');

    const page = await openAsManager(context);
    const shift = page
      .locator('section')
      .filter({ has: page.getByRole('heading', { name: 'Cook for the shared table' }) });
    await expect(shift).toContainText('ada@example.org. Certificate not seen yet');
    await button(page, 'I saw the certificate of Ada Example').click();
    await expect(shift).toContainText('ada@example.org. Certificate seen');

    await button(page, 'Cancel this shift: Cook for the shared table').click();
    await expect(button(page, 'Yes, cancel it')).toBeFocused();
    await button(page, 'Keep it').click();
    await expect(button(page, 'Cancel this shift: Cook for the shared table')).toBeFocused();
    await page.keyboard.press('Enter');
    await expect(button(page, 'Yes, cancel it')).toBeFocused();
    await page.keyboard.press('Enter');
    // The demo has no mail server, so the page must not promise an email.
    await expect(page.getByText(/is cancelled\. We cannot send emails\./)).toContainText(
      'Ada Example',
    );
    await expect(shift).toHaveCount(0);
    await visitor.reload();
    await expect(visitor.getByText('You do not need to come.')).toBeVisible();
    const home = await open(context, '/');
    await expect(home.getByText('Cook for the shared table')).toHaveCount(0);
  });

  test('only a manager opens the volunteers', async ({ context }) => {
    await context.request.post('/api/v1/demo/login', { data: { persona: 'dana' } });
    const answer = await context.request.get('/api/v1/sites/harbour-street/shifts');
    expect(answer.status()).toBe(403);
  });

  const draft = (address: string, state: string) => `${address}?draft=demo&state=${state}`;
  const COOK = '/shifts/cook-for-the-shared-table-27-dec';
  const pages = [
    '/',
    draft('/', 'gift'),
    draft('/', 'no-gift'),
    draft('/', 'nothing-needed'),
    draft('/', 'no-connection'),
    '/shifts/serve-dinner-26-dec',
    draft(COOK, 'filled'),
    draft(COOK, 'email'),
    draft(COOK, 'full'),
    '/my-shifts',
    draft('/my-shifts', 'taken'),
    draft('/my-shifts', 'clash'),
    draft('/my-shifts', 'cancel'),
    draft('/give/blankets', 'filled'),
    draft('/give/blankets', 'done'),
    '/give/red-lentils',
    '/staff/volunteers',
    draft('/staff/volunteers', 'none'),
    '/staff/volunteers/new',
  ];
  for (const width of [1360, 390, 320]) {
    test(`no accessibility violations or sideways scrolling at ${width}`, async ({ context }) => {
      test.setTimeout(90_000);
      await context.request.post('/api/v1/demo/login', { data: { persona: 'helena' } });
      for (const address of pages) {
        const page = await context.newPage();
        await page.setViewportSize({ width, height: 900 });
        await page.goto(address);
        await page.waitForSelector('html[data-ready="true"]');
        const { violations } = await new AxeBuilder({ page }).withTags(WCAG).analyze();
        expect(violations, `${address} at ${width}`).toEqual([]);
        const wide = await page.evaluate(
          () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
        );
        expect(wide, `${address} at ${width}`).toBe(0);
        await page.close();
      }
    });
  }
});
