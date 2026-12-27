import AxeBuilder from '@axe-core/playwright';
import { BrowserContext, expect, Page, test } from '@playwright/test';
import { randomUUID } from 'node:crypto';
import { readFileSync } from 'node:fs';

const WCAG = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'];
const DANA = '/staff/people/730f35e8-4c33-56e2-bfff-235927e10700';

async function open(context: BrowserContext, persona: string, address: string): Promise<Page> {
  await context.request.post('/api/v1/demo/login', { data: { persona } });
  const page = await context.newPage();
  await page.goto(address);
  await page.waitForSelector('html[data-ready="true"]');
  return page;
}
const button = (page: Page, name: string | RegExp) =>
  page.getByRole('button', { name, exact: true });

/** Goes there with Tab, and checks that the outline shows where the keyboard is. */
async function reach(page: Page, role: 'button' | 'link' | 'textbox', name: string | RegExp) {
  const target = page.getByRole(role, { name, exact: true });
  await expect(target).toBeVisible();
  for (let i = 0; i < 120; i++) {
    if (await target.evaluate((element) => element === document.activeElement)) break;
    await page.keyboard.press('Tab');
  }
  await expect(target).toBeFocused();
  await expect(target).toHaveCSS('outline-width', '3px');
}
async function press(page: Page, role: 'button' | 'link', name: string | RegExp) {
  await reach(page, role, name);
  await page.keyboard.press('Enter');
}

test.describe('admin, auditor and reports', () => {
  test.describe.configure({ mode: 'serial' });
  test.beforeEach(async ({ context }) => {
    await context.request.post('/api/v1/demo/reset');
  });

  test('add someone, who then chooses a password, by keyboard only', async ({
    browser,
    context,
  }) => {
    const name = `New ${randomUUID().slice(0, 8)}`;
    const email = `${name.replace(' ', '-').toLowerCase()}@example.org`;
    const page = await open(context, 'vera', '/staff/people');
    await press(page, 'link', 'Add someone');
    await press(page, 'button', 'Make the account');
    await expect(page.getByText('Write a name.')).toBeVisible();
    await expect(page.getByRole('textbox', { name: /^Name/ })).toBeFocused();
    await page.keyboard.type(name);
    await page.keyboard.press('Tab');
    await page.keyboard.type(email);
    await press(page, 'button', 'Intake worker');
    await press(page, 'button', 'Harbour Street');
    await press(page, 'button', 'Make the account');
    await expect(page.getByRole('heading', { name: 'Their first password' })).toBeFocused();
    const first = (await page.locator('.password').textContent())!.trim();
    await press(page, 'button', 'I wrote it down');
    await expect(page.getByText(email)).toBeVisible();
    await expect(page.getByText(first)).toHaveCount(0);

    const theirs = await (await browser.newContext()).newPage();
    await theirs.goto('/staff/');
    await theirs.getByLabel('Work email').fill(email);
    await theirs.getByLabel('Password').fill(first);
    await theirs.keyboard.press('Enter');
    await expect(theirs.getByRole('heading', { name: 'Choose your own password' })).toBeVisible();
    await theirs.goto('/staff/beds');
    await expect(theirs, 'nothing else opens').toHaveURL(/sign-in\/new-password$/);
    const [one, two] = ['New password', 'The same password again'];
    await reach(theirs, 'textbox', one);
    await theirs.keyboard.type('password');
    await reach(theirs, 'textbox', two);
    await theirs.keyboard.type('password');
    await theirs.keyboard.press('Enter');
    await expect(theirs.getByText('This password is too easy to guess.')).toBeVisible();
    await theirs.getByLabel(one).fill('copper-lantern-river-9');
    await theirs.getByLabel(two).fill('copper-lantern-river-9');
    await press(theirs, 'button', 'Continue');
    await expect(theirs.getByRole('heading', { name: 'Set up your phone' })).toBeVisible();
    await theirs.context().close();

    // The end of the account signs them out for ever.
    await press(page, 'link', `Open: ${name}`);
    await press(page, 'button', 'End the account');
    await expect(button(page, 'Yes, end the account')).toBeFocused();
    await page.keyboard.press('Enter');
    await expect(page.getByText(`The account of ${name} has ended.`)).toBeVisible();
  });

  test('give and end a role, and see it in the last changes', async ({ context }) => {
    const page = await open(context, 'vera', DANA);
    await press(page, 'button', 'Add a role');
    await expect(button(page, 'Intake worker')).toBeFocused();
    await press(page, 'button', 'Kitchen and stock lead');
    await press(page, 'button', 'Linden House');
    await press(page, 'button', 'Give this role');
    await expect(page.getByText('Role given: kitchen and stock lead').first()).toBeVisible();
    await press(page, 'button', 'End this role: kitchen and stock lead');
    await expect(button(page, 'Yes, end it now')).toBeFocused();
    await page.keyboard.press('Enter');
    await expect(page.getByText('Role ended: kitchen and stock lead').first()).toBeVisible();
    await expect(button(page, 'End this role: kitchen and stock lead')).toHaveCount(0);
  });

  test('the manager is told when a phone is removed', async ({ browser, context }) => {
    const page = await open(context, 'vera', DANA);
    await press(page, 'button', 'Remove the phone');
    await expect(page.getByRole('textbox', { name: 'How do you know?' })).toBeFocused();
    await press(page, 'button', 'Remove the phone');
    await expect(page.getByText('Write how you know that it is them.')).toBeVisible();
    await page.keyboard.type('I met them at Harbour Street');
    await press(page, 'button', 'Remove the phone');
    await expect(page.getByRole('heading', { name: 'Their first password' })).toBeFocused();

    const helena = await open(await browser.newContext(), 'helena', '/staff/beds');
    const notice = helena.locator('.notice', { hasText: 'removed the phone of Dana K.' });
    await expect(notice).toContainText('I met them at Harbour Street');
    await notice.getByRole('button', { name: 'I have seen this' }).click();
    await expect(notice).toHaveCount(0);
    await helena.context().close();
  });

  test('close and open a bed, but never one with a guest, by keyboard', async ({ context }) => {
    const page = await open(context, 'vera', '/staff/shelters/harbour-street');
    await expect(page.getByText(/\b(Birch|Rosa|Sami)\b/)).toHaveCount(0);
    await press(page, 'button', '4-02');
    await expect(button(page, 'Repair')).toBeFocused();
    await press(page, 'button', 'Pests');
    await press(page, 'button', 'Close the bed');
    await expect(button(page, /^4-02\s*Closed: pests$/)).toBeFocused();
    await page.keyboard.press('Enter');
    await expect(button(page, 'Open the bed')).toBeFocused();
    await page.keyboard.press('Enter');
    await expect(button(page, '4-02')).toBeFocused();

    await press(page, 'button', '1-08');
    await press(page, 'button', 'Close the bed');
    await expect(page.getByText('A guest has this bed.')).toBeVisible();
  });

  test('add a shelter with a room and a bed', async ({ context }) => {
    const name = `Test ${randomUUID().slice(0, 6)}`;
    const page = await open(context, 'vera', '/staff/shelters');
    await press(page, 'link', 'Add a shelter');
    await reach(page, 'textbox', 'Name');
    await page.keyboard.type(name);
    await page.getByRole('checkbox').focus();
    await page.keyboard.press('Space');
    await press(page, 'button', 'Add the shelter');
    await expect(page.getByRole('heading', { name, level: 1 })).toBeVisible();
    await press(page, 'button', 'Add a room');
    await expect(page.getByRole('textbox', { name: 'Name', exact: true })).toBeFocused();
    await page.keyboard.type('Room 1');
    await press(page, 'button', 'Women');
    await reach(page, 'textbox', 'How many beds?');
    await page.keyboard.type('2');
    await press(page, 'button', 'Add the room');
    await expect(page.getByText('Women, 2 beds')).toBeVisible();
    await press(page, 'button', 'Add a bed: Room 1');
    await press(page, 'button', 'Add the bed');
    await expect(page.getByText('Women, 3 beds')).toBeVisible();

    const site = await context.request.get('/api/v1/public/shifts');
    expect(await site.text()).not.toContain(name);
  });

  test('change how long records stay', async ({ context }) => {
    const page = await open(context, 'vera', '/staff/keeping');
    const months = page.getByRole('textbox', { name: 'Guests and their stays, months' });
    await months.fill('0');
    await press(page, 'button', 'Save');
    await expect(page.getByText('Write a number from 1 to 120.')).toBeVisible();
    await expect(months).toBeFocused();
    await months.fill('36');
    await press(page, 'button', 'Save');
    await expect(page.getByText('Saved. It counts from the next clean-up.')).toBeVisible();
    await page.reload();
    await expect(months).toHaveValue('36');
  });

  test('reports hide small groups and change with the period', async ({ context }) => {
    const page = await open(context, 'ivo', '/staff/reports');
    const rowan = page.locator('section', { hasText: 'Rowan House' });
    await expect(rowan).toContainText('Fewer than 5 guests, so there are no numbers.');
    await expect(page.getByRole('img', { name: 'Fri 18: 18 of 30 beds taken' })).toBeVisible();
    await press(page, 'button', 'Last 30 nights');
    await expect(page.getByText('Each column is an average night of one week.')).toBeVisible();
    const answer = await context.request.get('/api/v1/reports?nights=7');
    const { shelters } = (await answer.json()) as {
      shelters: { slug: string; columns: { beds: unknown; dinners: unknown }[] }[];
    };
    const hidden = shelters.find((item) => item.slug === 'rowan-house')!;
    expect(hidden).toMatchObject({ no_numbers: true, dinners: null, percent: null });
    expect(hidden.columns.every(({ beds, dinners }) => beds === null && dinners === null)).toBe(
      true,
    );
    expect(await answer.text()).not.toMatch(/\b(Birch|Rosa|Sami)\b/);
  });

  test('an auditor reads the trail, without names of guests, and changes nothing', async ({
    context,
  }) => {
    const page = await open(context, 'ivo', '/staff/audit');
    await expect(page.locator('main').getByText(/\b(Birch|Rosa|Sami|Wren|Emil)\b/)).toHaveCount(0);
    const what = page.getByRole('combobox', { name: /^What happened/ });
    await page.getByLabel('From', { exact: true }).fill('2026-12-26');
    await expect(page.getByRole('heading', { name: 'Nothing found' })).toBeVisible();
    await press(page, 'button', 'Show everything');
    await expect(page.locator('tbody tr').first()).toBeVisible();
    await expect(what).toBeFocused();
    await what.selectOption('Bed held');
    await expect(page.getByRole('cell', { name: /^G-[A-Z0-9]{6}$/ }).first()).toBeVisible();
    await expect(page.locator('tbody tr', { hasNotText: 'Bed held' })).toHaveCount(0);
    for (const [method, address] of [
      ['PUT', 'keeping'],
      ['POST', 'shelters'],
      ['POST', 'people'],
      ['GET', 'sites/harbour-street/board'],
    ] as const) {
      const answer = await context.request.fetch(`/api/v1/${address}`, { method, data: {} });
      expect(answer.status(), address).toBe(403);
    }
  });

  test('a guest gets a copy, and is deleted only after they left', async ({ context }) => {
    const page = await open(context, 'helena', '/staff/guest-data');
    await reach(page, 'textbox', 'Which guest?');
    await page.keyboard.type('Birch');
    await page.keyboard.press('Enter');
    await expect(page.getByText('Bed 1-08, here since Thursday 24 December')).toBeVisible();
    const waiting = page.waitForEvent('download');
    await press(page, 'button', 'Make the copy');
    const file = await waiting;
    expect(file.suggestedFilename()).toBe('guest-data.html');
    const text = readFileSync(await file.path(), 'utf8');
    expect(text).toContain('What we know about Birch');
    expect(text).toContain('Harbour Street, bed 1-08');

    await press(page, 'button', 'Delete everything');
    await expect(page.getByText('Birch sleeps here tonight. Check out first.')).toBeVisible();
    await expect(button(page, 'Delete everything')).toHaveAttribute('aria-disabled', 'true');
    expect(page.url()).not.toContain('Birch');

    const search = page.getByRole('textbox', { name: 'Which guest?', exact: true });
    await search.fill('Ash');
    await page.keyboard.press('Enter');
    await expect(page.getByText(/^Was here until/)).toBeVisible();
    await press(page, 'button', 'Delete everything');
    await expect(page.getByRole('heading', { name: 'Delete everything about Ash?' })).toBeFocused();
    await page.keyboard.press('Tab');
    await page.keyboard.press('Space');
    await page.keyboard.press('Tab');
    await page.keyboard.type('Ash');
    await press(page, 'button', 'Delete everything');
    await expect(page.getByText('Everything about this guest is deleted.')).toBeVisible();
    await expect(search).toBeFocused();
    await page.keyboard.type('Ash');
    await page.keyboard.press('Enter');
    await expect(page.getByText('We found nobody with this name at your shelter.')).toBeVisible();
  });

  test('every part refuses the wrong role', async ({ browser }) => {
    const allowed: Record<string, readonly string[]> = {
      people: ['vera'],
      shelters: ['vera'],
      keeping: ['vera'],
      'audit-filters': ['ivo'],
      reports: ['vera', 'ivo', 'helena'],
    };
    for (const persona of ['dana', 'amira', 'tomas', 'helena', 'vera', 'ivo']) {
      const { request } = await browser.newContext();
      await request.post('/api/v1/demo/login', { data: { persona } });
      for (const [address, roles] of Object.entries(allowed)) {
        const answer = await request.get(`/api/v1/${address}`);
        expect(answer.status(), `${persona} ${address}`).toBe(roles.includes(persona) ? 200 : 403);
      }
    }
  });

  test('a manager reads the next nights by keyboard, and nobody else can', async ({ context }) => {
    const page = await open(context, 'helena', '/staff/reports/next-nights');
    await expect(page.getByRole('heading', { name: 'Next 7 nights' })).toBeVisible();
    // She runs one shelter, so she sees the numbers of one.
    await expect(page.getByText(/Most likely \d/)).toHaveCount(7);
    await expect(page.getByText(/On past nights this was wrong by/)).toHaveCount(1);
    await expect(page.getByText('Rowan House')).toHaveCount(0);
    // The menu has the same word, so this goes on to the link in the page.
    const back = page.getByRole('main').getByRole('link', { name: 'Reports' });
    for (let i = 0; i < 20; i++) {
      await page.keyboard.press('Tab');
      if (await back.evaluate((element) => element === document.activeElement)) break;
    }
    await expect(back).toBeFocused();
    await page.keyboard.press('Enter');
    await expect(page).toHaveURL(/\/staff\/reports$/);
    const other = await open(context, 'dana', '/staff/reports/next-nights');
    await expect(other.getByRole('heading', { name: 'Next 7 nights' })).toHaveCount(0);
  });

  const pages: Record<string, string[]> = {
    vera: [
      '/staff/people',
      '/staff/people/new?draft=demo',
      '/staff/people/new?draft=demo&state=added',
      `${DANA}?draft=demo&state=phone`,
      `${DANA}?draft=demo&state=end`,
      '/staff/shelters',
      '/staff/shelters/new',
      '/staff/shelters/harbour-street?draft=demo&state=close-bed',
      '/staff/keeping',
    ],
    ivo: ['/staff/audit', '/staff/audit?draft=demo&state=none', '/staff/reports'],
    helena: [
      '/staff/reports',
      '/staff/reports/next-nights',
      '/staff/guest-data',
      '/staff/guest-data?draft=demo&state=delete',
    ],
  };
  for (const width of [1360, 390, 320]) {
    test(`no accessibility violations or sideways scrolling at ${width}`, async ({ context }) => {
      test.setTimeout(90_000);
      const check = async (page: Page, name: string) => {
        const { violations } = await new AxeBuilder({ page }).withTags(WCAG).analyze();
        expect(violations, `${name} at ${width}`).toEqual([]);
        const wide = await page.evaluate(
          () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
        );
        expect(wide, `${name} at ${width}`).toBe(0);
      };
      const first = await context.newPage();
      await first.setViewportSize({ width, height: 900 });
      await first.goto('/staff/sign-in/new-password?draft=demo');
      await first.waitForSelector('html[data-ready="true"]');
      await check(first, 'new-password');
      for (const [persona, addresses] of Object.entries(pages)) {
        for (const address of addresses) {
          const page = await open(context, persona, address);
          await page.setViewportSize({ width, height: 900 });
          await check(page, address);
          if (address === '/staff/reports') {
            await button(page, 'Last 90 nights').click();
            await expect(page.getByText('Each column is an average night')).toBeVisible();
            await check(page, 'reports for 90 nights');
          }
          await page.close();
        }
      }
    });
  }
});
