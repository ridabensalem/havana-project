import AxeBuilder from '@axe-core/playwright';
import { Browser, BrowserContext, expect, Page, test } from '@playwright/test';
import { execFileSync } from 'node:child_process';

const WCAG = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'];
const REASON = 'The clinic is on the phone.';
const PNG = Buffer.from(
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==',
  'base64',
);

async function open(context: BrowserContext, address: string, persona = 'amira'): Promise<Page> {
  await context.request.post('/api/v1/demo/login', { data: { persona } });
  const page = await context.newPage();
  await page.goto(`/staff${address}`);
  await page.waitForSelector('html[data-ready="true"]');
  return page;
}
/**
 * The demo has no sign-in button for Jonas, the second case worker. So the test starts a
 * session inside the running system. No address of the API can do this.
 */
async function openAsJonas(browser: Browser): Promise<Page> {
  const script = [
    'from modules.access.models import StaffUser',
    'from modules.core.demo import demo_id',
    'from testing import signed_in',
    "user = StaffUser.objects.get(id=demo_id('staff', 'jonas'))",
    "print('session=' + signed_in(user).cookies['__Host-session'].value)",
  ].join('\n');
  const command = ['compose', 'exec', '-T', 'api', 'python', 'manage.py', 'shell', '-c', script];
  const output = execFileSync('docker', command, { cwd: '..', encoding: 'utf8' });
  const value = /session=(\w+)/.exec(output)?.[1] ?? '';
  const context = await browser.newContext();
  // Playwright sets such a cookie only for https. The browser then sends it to localhost too.
  const url = (test.info().project.use.baseURL ?? '').replace('http:', 'https:');
  await context.addCookies([{ name: '__Host-session', value, url, secure: true }]);
  await context.request.get('/api/v1/settings'); // Brings the CSRF cookie, as signing in does.
  return context.newPage();
}
const newPage = async (browser: Browser, address: string, persona: string) =>
  open(await browser.newContext(), address, persona);
const button = (page: Page, name: string | RegExp) => page.getByRole('button', { name });
const link = (page: Page, name: string | RegExp) => page.getByRole('link', { name });

test.describe('cases', () => {
  test.describe.configure({ mode: 'serial' });
  test.beforeEach(async ({ context }) => {
    await context.request.post('/api/v1/demo/reset');
  });

  test('a plan with the keyboard only', async ({ context }) => {
    const page = await open(context, '/cases');
    const reach = async (name: string, role: 'button' | 'link' | 'textbox' | 'checkbox') => {
      const target = page.getByRole(role, { name, exact: true });
      await expect(target).toBeVisible();
      for (let i = 0; i < 70; i++) {
        if (await target.evaluate((element) => element === document.activeElement)) break;
        await page.keyboard.press('Tab');
      }
      await expect(target).toBeFocused();
      await expect(target).toHaveCSS('outline-width', '3px');
    };
    await reach('Start a plan for Kofi', 'link');
    await page.keyboard.press('Enter');
    await reach('Goal for Income', 'textbox');
    await page.keyboard.type('Find morning work');
    await reach('Save the plan', 'button');
    await page.keyboard.press('Enter');
    await expect(page.getByRole('heading', { name: 'Kofi', exact: true })).toBeVisible();
    await expect(page.getByText('No steps yet')).toBeVisible();
    // Nothing about the guest is in the address.
    expect(page.url()).toMatch(/\/cases\/[0-9a-f-]{36}$/);

    await reach('Add a note', 'link');
    await page.keyboard.press('Enter');
    await reach('Note', 'textbox');
    await page.keyboard.type('Kofi wakes up early.');
    await reach('Save the note', 'button');
    await page.keyboard.press('Enter');
    await expect(page.getByText('Kofi wakes up early.')).toBeVisible();

    await page.goto('/staff/cases/rosa/change');
    await reach('Add a step for Health', 'button');
    await page.keyboard.press('Enter');
    await expect(page.getByRole('textbox', { name: 'Step', exact: true }).nth(2)).toBeFocused();
    await page.keyboard.type('Buy cough drops');
    await reach('Save the plan', 'button');
    await page.keyboard.press('Enter');
    await reach('Buy cough drops No date', 'checkbox');
    await page.keyboard.press('Space');
    await expect(page.getByText('1 of 2 done')).toHaveCount(3);
    await expect(page.getByRole('checkbox', { name: 'Buy cough drops Done 25 Dec' })).toBeChecked();
  });

  test('a changed note keeps the older version', async ({ context }) => {
    const page = await open(context, '/cases/rosa/notes/new');
    await link(page, 'Change the note of 24 December').click();
    await expect(page.getByRole('heading', { name: 'Change a note' })).toBeVisible();
    await page.getByRole('textbox', { name: 'Note' }).fill('Rosa prefers mornings.');
    await button(page, 'Save the change').click();
    await expect(page.getByText('Rosa prefers mornings.')).toBeVisible();
    await link(page, 'Add a note').click();
    await link(page, 'Change the note of 24 December').click();
    await expect(page.getByText(/^Rosa slept well/)).toBeVisible();
  });

  test('without an answer a note does not look saved, and is saved once', async ({ context }) => {
    const page = await open(context, '/cases/rosa/notes/new');
    await page.route('**/api/v1/cases/rosa/notes', async (route) => {
      await route.fetch(); // It arrives, but the answer gets lost.
      await route.abort();
      await page.unroute('**/api/v1/cases/rosa/notes');
    });
    await page.getByRole('textbox', { name: 'Note' }).fill('Rosa called today.');
    await button(page, 'Save the note').click();
    await expect(page.getByText('Not saved yet')).toBeVisible();
    await expect(page.getByText('Your note is still on this page.')).toBeVisible();
    await expect(page.getByRole('heading', { name: 'Who opened this record' })).toBeVisible({
      timeout: 15_000,
    });
    await expect(page.getByText('Rosa called today.')).toHaveCount(1);
  });

  test('someone outside the team needs a reason, and all are told', async ({
    browser,
    context,
  }) => {
    // Amira starts a case. Jonas is not in its team.
    const amira = await open(context, '/cases');
    await link(amira, 'Start a plan for Kofi').click();
    await amira.getByRole('textbox', { name: 'Goal for Papers' }).fill('A card');
    await button(amira, 'Save the plan').click();
    await expect(amira.getByRole('heading', { name: 'Kofi', exact: true })).toBeVisible();
    const address = new URL(amira.url()).pathname;

    const jonas = await openAsJonas(browser);
    await jonas.goto(address);
    await expect(jonas.getByRole('heading', { name: 'We could not load this case' })).toBeVisible();

    const manager = await newPage(browser, '/beds', 'helena');
    await jonas.goto('/staff/cases/open');
    await jonas.getByLabel('Nickname or bed number').fill('1-02');
    await button(jonas, 'Open for one hour').click();
    await expect(jonas.getByText('Write why you need it, in a few words')).toBeVisible();
    await jonas.getByLabel('Why do you need it now?').fill(REASON);
    await button(jonas, 'Open for one hour').click();
    await expect(jonas.getByText('You can read this case until 19:40.')).toBeVisible();
    await expect(link(jonas, 'Add a note')).toHaveCount(0);

    for (const page of [manager, amira]) {
      await expect(page.getByText('Jonas opened Kofi’s case at 18:40, for one hour.')).toBeVisible({
        timeout: 20_000,
      });
      await expect(page.getByText(`Reason: ${REASON}`)).toBeVisible();
    }
    await button(manager, 'I have seen this').click();
    await expect(button(manager, 'I have seen this')).toHaveCount(0);

    await button(jonas, 'Close it now').click();
    await expect(jonas.getByRole('heading', { name: 'My cases' })).toBeVisible();
    await jonas.goto(address);
    await expect(jonas.getByRole('heading', { name: 'We could not load this case' })).toBeVisible();
  });

  test('a paper is kept, opened and deleted', async ({ context }) => {
    const page = await open(context, '/cases/rosa/papers');
    await button(page, 'Save the paper').click();
    await expect(page.getByText('Say what it is')).toBeVisible();
    await button(page, 'Passport').click();
    const file = { name: 'invented.png', mimeType: 'image/png', buffer: PNG };
    await page.getByLabel('Photo or PDF, up to 10 MB').setInputFiles(file);
    const agrees = page.getByRole('checkbox', { name: 'Rosa agrees that we keep a copy' });
    await expect(agrees).not.toBeChecked();
    await button(page, 'Save the paper').click();
    await expect(page.getByText('Ask Rosa first, then tick the box')).toBeVisible();
    await agrees.check();
    await button(page, 'Save the paper').click();
    await expect(page.getByText('Added by Amira, 25 December')).toBeVisible();

    const opening = context.waitForEvent('page');
    await link(page, 'Open Passport').click();
    const picture = await opening;
    await expect(picture.locator('img')).toHaveJSProperty('naturalWidth', 1);
    await picture.close();

    await button(page, 'Delete Passport').click();
    await expect(button(page, 'Keep it')).toBeFocused();
    await button(page, 'Delete for good').click();
    await expect(page.getByText('There are none yet.')).toBeVisible();
  });

  test('paper for a partner has only what they need', async ({ context }) => {
    const page = await open(context, '/cases/rosa/referrals/new');
    await page.getByLabel('Where to?').fill('the partner clinic');
    await button(page, 'Health').click();
    await page.getByLabel('What do they need to know?').fill('A cough for two weeks.');
    await page.getByLabel('Remind me to ask on (optional)').fill('2026-12-29');
    await page.getByRole('checkbox', { name: /Rosa agrees/ }).check();
    await button(page, 'Save the referral').click();
    await expect(
      page.getByRole('heading', { name: 'Referral to the partner clinic' }),
    ).toBeVisible();
    await page.emulateMedia({ media: 'print' });
    expect((await page.locator('body').innerText()).trim().split(/\n+/)).toEqual([
      'About Rosa',
      'A cough for two weeks.',
      'From Amira S., Harbour Street',
      'Phone: [SHELTER PHONE]',
    ]);
    await page.emulateMedia({ media: 'screen' });
    await link(page, 'Reminders').click();
    await expect(link(page, 'Ask for an answer: the partner clinic')).toBeVisible();
    await page.getByRole('checkbox', { name: /Visit Mill Lane 4/ }).check();
    await expect(page.getByRole('checkbox', { name: /Visit Mill Lane 4.* Done$/ })).toBeChecked();
  });

  test('others cannot open cases', async ({ browser }) => {
    const page = await newPage(browser, '/cases/rosa', 'dana');
    await expect(page).toHaveURL(/\/staff\/beds$/);
    for (const path of ['cases', 'cases/rosa', 'reminders', 'case-notices']) {
      expect((await page.request.get(`/api/v1/${path}`)).status()).toBe(403);
    }
  });
});

for (const [address, persona] of [
  ['/cases', 'amira'],
  ['/cases?draft=demo&state=none', 'amira'],
  ['/cases/rosa', 'amira'],
  ['/cases/rosa?draft=demo&state=no-connection', 'amira'],
  ['/cases/rosa?draft=demo&state=load-failed', 'amira'],
  ['/cases/example?draft=demo&state=emergency', 'amira'],
  ['/cases/rosa/change', 'amira'],
  ['/cases/rosa/papers?draft=demo&state=example', 'amira'],
  ['/cases/rosa/notes/new?draft=demo&state=not-saved', 'amira'],
  ['/cases/rosa/referrals/new', 'amira'],
  ['/cases/rosa/referrals/example?draft=demo&state=saved', 'amira'],
  ['/cases/open?draft=demo&state=not-found', 'amira'],
  ['/cases/open?draft=demo&state=over', 'amira'],
  ['/reminders?draft=demo&state=late', 'amira'],
  ['/reminders?draft=demo&state=none', 'amira'],
  ['/beds?draft=demo&state=manager-told', 'helena'],
] as const) {
  test(`${address}: accessible and no sideways scrolling`, async ({ context }) => {
    const page = await open(context, address, persona);
    for (const width of [1360, 390, 320]) {
      await page.setViewportSize({ width, height: 844 });
      const { violations } = await new AxeBuilder({ page }).withTags(WCAG).analyze();
      expect(violations.map(({ id, nodes }) => [id, nodes.map((n) => n.html)])).toEqual([]);
      const wide = await page.evaluate(
        () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
      );
      expect(wide).toBe(0);
    }
  });
}
