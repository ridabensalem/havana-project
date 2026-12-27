import AxeBuilder from '@axe-core/playwright';
import { BrowserContext, chromium, expect, Page, test } from '@playwright/test';
import { layLine } from './line';
import { codeFor, createStaff, now, PASSWORD, putInTeam } from './real-account';

const WCAG = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'];
const PHONE = { width: 390, height: 844 };
const PIN = '482915';

const button = (page: Page, name: string | RegExp) =>
  page.getByRole('button', { name, exact: true });
const card = (page: Page, name: string) => page.locator('hh-tonight li').filter({ hasText: name });

/** Goes there with Tab, and checks that the outline shows where the keyboard is. */
async function reach(page: Page, role: 'button' | 'link' | 'textbox' | 'checkbox', name: string) {
  const target = page.getByRole(role, { name, exact: role !== 'checkbox' });
  await expect(target).toBeVisible();
  for (let i = 0; i < 60; i++) {
    if (await target.evaluate((element) => element === document.activeElement)) break;
    await page.keyboard.press('Tab');
  }
  await expect(target).toBeFocused();
  await expect(target).toHaveCSS('outline-width', '3px');
}
async function press(page: Page, role: 'button' | 'link', name: string) {
  await reach(page, role, name);
  await page.keyboard.press('Enter');
}
async function type(page: Page, name: string, text: string) {
  await reach(page, 'textbox', name);
  await page.keyboard.press('ControlOrMeta+a');
  await page.keyboard.type(text);
}

/** The app itself says when it can open without a connection. */
const appIsStored = (page: Page) =>
  expect(page.getByRole('status')).toHaveText(/^Connected\. (Everything|The 2 examples?) /);

async function demoPhone(context: BrowserContext): Promise<Page> {
  await context.request.post('/api/v1/demo/login', { data: { persona: 'samir' } });
  const page = await context.newPage();
  await page.goto('/outreach/');
  await expect(page.getByRole('heading', { name: 'Tonight, Team Station' })).toBeVisible();
  return page;
}
async function meet(page: Page, name: string, place: string, bed = false) {
  await page.getByRole('link', { name: 'Meet someone new' }).click();
  await page.getByLabel('What should we call them?').fill(name);
  await page.getByLabel('Where are you?').fill(place);
  if (bed) await page.getByRole('checkbox', { name: /They want a bed tonight/ }).check();
  await page.getByRole('button', { name: /^Save/ }).click();
  await page.getByRole('link', { name: 'Back to tonight' }).click();
}
async function noViolations(page: Page) {
  const { violations } = await new AxeBuilder({ page }).withTags(WCAG).analyze();
  expect(violations.map(({ id, nodes }) => [id, nodes[0]?.html])).toEqual([]);
}

test.describe('outreach', () => {
  test.describe.configure({ mode: 'serial' });
  test.use({ viewport: PHONE });
  test.beforeEach(async ({ context }) => {
    await context.request.post('/api/v1/demo/reset');
  });

  test('works offline and after a restart, by keyboard only, and a bed is confirmed only by the shelter', async ({
    browser,
  }, info) => {
    const folder = info.outputPath('phone');
    const { baseURL, launchOptions } = info.project.use;
    const line = await layLine(baseURL ?? '');
    const goOffline = async (phone: BrowserContext) => {
      line.cut();
      await phone.setOffline(true);
    };
    const start = () =>
      chromium.launchPersistentContext(folder, {
        ...launchOptions,
        baseURL: line.url,
        viewport: PHONE,
      });
    let phone = await start();
    let page = await demoPhone(phone);
    await expect(page.getByRole('status')).toHaveText(
      'Connected. The 2 example records stay on this phone.',
    );
    await appIsStored(page);

    await goOffline(phone);
    await expect(page.getByRole('status')).toContainText('No connection. 2 records wait');
    await press(page, 'link', 'Meet someone new');
    await press(page, 'button', 'Save on this phone');
    await expect(page.getByText('Write a name or a short description.')).toBeVisible();
    await expect(page.getByLabel('What should we call them?')).toBeFocused();
    await page.keyboard.type('Man, green hat');
    await type(page, 'Where are you?', 'Old harbour');
    await press(page, 'button', 'Socks');
    await reach(page, 'checkbox', 'They want a bed tonight');
    await page.keyboard.press('Space');
    await press(page, 'button', 'Save on this phone');
    await expect(
      page.getByRole('heading', { name: 'Saved, but no bed is confirmed yet' }),
    ).toBeFocused();
    await phone.close();

    // The phone was switched off. There is still no connection.
    phone = await start();
    await phone.setOffline(true); // The line is still cut.
    page = await phone.newPage();
    await page.goto('/outreach/');
    await expect(page.getByRole('status')).toContainText('No connection. 3 records wait');
    const mine = card(page, 'Man, green hat');
    await expect(mine).toContainText('Bed asked for, not sent yet');
    await expect(mine.locator('.box')).toHaveCSS('border-style', 'dashed');
    await page.goto('/outreach/contacts/new'); // Any page opens, not only the first.
    await expect(button(page, 'Save on this phone')).toBeVisible();
    await press(page, 'link', 'Back to tonight');

    line.mend();
    await phone.setOffline(false);
    await expect(mine).toContainText('Bed asked for, shelter is looking');
    await expect(mine).toContainText('No bed is confirmed yet');
    await expect(mine.locator('.yes')).toHaveCount(0);

    const desk = await browser.newContext({ baseURL, viewport: { width: 1440, height: 900 } });
    await desk.request.post('/api/v1/demo/login', { data: { persona: 'dana' } });
    const board = await desk.newPage();
    await board.goto('/staff/beds');
    await expect(board.getByText('Team Station asks for a bed: Man, green hat.')).toBeVisible();
    await noViolations(board);
    await board.getByRole('button', { name: /^1-07/ }).click();
    await board.getByRole('button', { name: /^Man, green hat/ }).click();
    await expect(board.getByText('The hold ends after 1 hour')).toBeVisible();
    await button(board, 'Hold bed for Man, green hat').click();
    await expect(board.getByText('Team Station asks for a bed')).toHaveCount(0);
    await expect(board.getByText('An outreach guest is on the way.')).toBeVisible();

    await page.reload();
    await expect(mine.locator('.yes')).toContainText('Bed confirmed');
    await expect(mine).toContainText('Harbour Street, bed 1-07, held until 19:4');
    await desk.close();
    await phone.close();
    line.remove();
  });

  test('a 12-hour shift without a connection loses nothing', async ({ context, page: other }) => {
    test.setTimeout(60_000);
    await other.close();
    const page = await demoPhone(context);
    await appIsStored(page);
    await page.clock.install();
    await context.setOffline(true);
    const hours = Array.from({ length: 12 }, (_, hour) => `Met in hour ${hour + 1}.`);
    for (const [hour, name] of hours.entries()) {
      await page.clock.fastForward('01:00:00');
      await meet(page, name, 'Old harbour', hour === 11);
      if (hour % 4 === 3) await page.reload(); // The phone closed the app to save power.
    }
    await expect(page.getByRole('status')).toContainText('No connection. 14 records wait');
    for (const name of hours) await expect(card(page, name)).toBeVisible();
    await expect(card(page, hours[11]!)).toContainText('Bed asked for, not sent yet');

    await context.setOffline(false);
    await page.clock.fastForward('00:01:00');
    await expect(page.getByRole('status')).toContainText('The 2 example records');
    for (const name of hours.slice(0, 11)) await expect(card(page, name)).toContainText('Sent');
    await expect(card(page, hours[11]!)).toContainText('No bed is confirmed yet');
    const answer = await context.request.get('/api/v1/outreach/tonight');
    const text = await answer.text();
    for (const name of hours) expect(text.split(name).length, name).toBe(2);
  });

  test('two phones change one record, and a person chooses', async ({ browser }) => {
    const [one, two] = await Promise.all([
      browser.newContext({ viewport: PHONE }),
      browser.newContext({ viewport: PHONE }),
    ]);
    const first = await demoPhone(one);
    await meet(first, 'Red bag', 'Mill bridge');
    await expect(card(first, 'Red bag')).toContainText('Sent');
    const second = await demoPhone(two);
    await expect(card(second, 'Red bag')).toBeVisible();
    await two.setOffline(true);

    const change = async (page: Page, place: string) => {
      await press(page, 'link', 'Change Red bag');
      await type(page, 'Where are you?', place);
      await page.keyboard.press('Enter');
      await page.getByRole('link', { name: 'Back to tonight' }).click();
    };
    await change(second, 'Mill bridge, south side');
    await change(first, 'Mill bridge, ticket hall');
    await expect(first.getByRole('status')).toContainText('The 2 example records');
    await two.setOffline(false);
    await expect(card(second, 'Red bag')).toContainText('Someone else changed this too');
    await expect(second.getByRole('status')).toContainText('1 record needs you');

    await press(second, 'link', 'Compare');
    for (const place of ['Mill bridge, south side', 'Mill bridge, ticket hall'])
      await expect(second.locator('section').filter({ hasText: place })).toBeVisible();
    await noViolations(second);
    await second.locator('section').first().getByRole('button').focus();
    await second.keyboard.press('Enter');
    await expect(card(second, 'Red bag')).toContainText('south side');
    await expect(second.getByRole('status')).toContainText('The 2 example records');
    await first.reload();
    await expect(card(first, 'Red bag')).toContainText('south side');
    await Promise.all([one.close(), two.close()]);
  });

  test('a real account chooses a PIN, is locked after a restart, and signs out', async ({
    context,
    page,
  }) => {
    test.setTimeout(90_000); // A code works once, so the test waits for the next one.
    const email = createStaff('outreach_worker');
    putInTeam(email, 'Team Station');
    await page.goto('/outreach/');
    const signIn = async () => {
      await type(page, 'Work email', email);
      await page.getByLabel('Password').fill(PASSWORD);
      await page.keyboard.press('Enter');
    };
    await signIn();
    await expect(page.getByText('Sign in on the staff page once')).toBeVisible();

    await page.goto('/staff/sign-in/set-up');
    const key = (await page.locator('.key strong').textContent()) ?? '';
    const used = now();
    await page.getByRole('textbox', { name: 'Code' }).fill(codeFor(key, used));
    await page.keyboard.press('Enter');
    await page.getByLabel('I have saved these codes.').check();
    await button(page, 'Continue').click();
    await expect(page, 'the staff page leads to the outreach app').toHaveURL(/\/outreach\/pin$/);

    await context.clearCookies();
    await page.goto('/outreach/');
    await signIn();
    await expect(page.getByRole('heading', { name: 'Enter your code' })).toBeVisible();
    await expect.poll(now, { timeout: 35_000 }).toBeGreaterThan(used);
    await page.keyboard.type(codeFor(key, now()));
    await page.keyboard.press('Enter');

    await expect(page.getByRole('heading', { name: 'Choose a PIN for tonight' })).toBeVisible();
    const choose = async (pin: string) => {
      await type(page, 'PIN, 6 numbers', pin);
      await type(page, 'The same PIN again', pin);
      await page.keyboard.press('Enter');
    };
    await choose('111111');
    await expect(page.getByText('This PIN is too easy to guess.')).toBeVisible();
    await choose(PIN);
    await expect(page.getByRole('heading', { name: 'Tonight, Team Station' })).toBeVisible();
    await appIsStored(page);

    await context.setOffline(true);
    await expect(page.getByRole('status')).toContainText('No connection');
    await meet(page, 'Blue coat', 'Market hall', true);
    await page.reload();
    await expect(page.getByRole('heading', { name: 'Enter your PIN' })).toBeVisible();
    await expect(page.getByText('1 record waits on this phone.')).toBeVisible();
    await expect(page.getByText('Blue coat')).toHaveCount(0);
    await page.goto('/outreach/contacts/new');
    await expect(page, 'no page opens without the PIN').toHaveURL(/\/pin$/);
    await page.keyboard.type('000000');
    await page.keyboard.press('Enter');
    await expect(page.getByText('That PIN is not right.')).toBeVisible();
    await page.keyboard.type(PIN);
    await page.keyboard.press('Enter');
    await expect(card(page, 'Blue coat')).toContainText('not sent yet');
    await expect(page.getByRole('link', { name: 'Sign out' })).toHaveCount(0);

    // The sign-in ended while the phone was away. The record waits for the same person.
    await context.clearCookies();
    await context.setOffline(false);
    await expect(page.getByRole('status')).toContainText('You are signed out');
    await expect(card(page, 'Blue coat')).toContainText('not sent yet');
    await page.getByRole('status').getByRole('link', { name: 'Sign in' }).click();
    await signIn();
    await expect(page.getByRole('heading', { name: 'Enter your code' })).toBeVisible();
    const last = now();
    await expect.poll(now, { timeout: 35_000 }).toBeGreaterThan(last);
    await page.keyboard.type(codeFor(key, now()));
    await page.keyboard.press('Enter');
    await expect(card(page, 'Blue coat')).toContainText('shelter is looking');

    await press(page, 'link', 'Sign out');
    await expect(page.getByText('Everything is sent. Signing out deletes')).toBeVisible();
    const tab = await context.newPage(); // The app is open twice.
    await tab.goto('/outreach/');
    await tab.getByLabel('PIN, 6 numbers').fill(PIN);
    await tab.keyboard.press('Enter');
    await expect(card(tab, 'Blue coat')).toBeVisible();
    await press(page, 'button', 'Sign out');
    await expect(page.getByRole('heading', { name: 'Outreach sign in' })).toBeVisible();
    await expect(tab.getByRole('heading', { name: 'Outreach sign in' })).toBeVisible();
    await page.goBack();
    await expect(page, 'going back shows nothing').toHaveURL(/\/sign-in$/);
  });

  test('has no accessibility violations, and fits small, tall and wide phones', async ({
    context,
  }) => {
    test.setTimeout(60_000);
    const page = await demoPhone(context);
    const pages = [
      '',
      '?draft=demo&state=online',
      '?draft=demo&state=answers',
      '?draft=demo&state=problems',
      'contacts/new',
      'contacts/new?draft=demo&state=sent',
      'pin?draft=demo&state=choose',
      'pin?draft=demo&state=wrong',
      'pin/forgot?draft=demo&state=unsent',
      'contacts/example/compare?draft=demo&state=conflict',
      'sign-out?draft=demo&state=unsent',
      'sign-in',
    ];
    for (const address of pages) {
      await page.goto('/outreach/' + address);
      await page.waitForSelector('html[data-ready="true"]');
      await noViolations(page);
      await page.setViewportSize({ width: 320, height: 568 });
      const wide = await page.evaluate(() => document.documentElement.scrollWidth);
      expect(wide, `${address} does not scroll sideways`).toBe(320);
      await page.setViewportSize(PHONE);
    }
    for (const size of [
      { width: 360, height: 640 },
      { width: 430, height: 932 },
      { width: 600, height: 1000 },
    ]) {
      await page.setViewportSize(size);
      await page.goto('/outreach/');
      const box = await page.getByRole('link', { name: 'Meet someone new' }).boundingBox();
      expect(box?.width).toBe(size.width - 40);
      const end = await page.evaluate(() => document.documentElement.scrollHeight);
      expect(end - (box?.y ?? 0), 'the button is at the bottom').toBeLessThan(150);
      expect(end).toBeGreaterThanOrEqual(size.height);
    }
  });
});
