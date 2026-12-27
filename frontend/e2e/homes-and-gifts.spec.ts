import AxeBuilder from '@axe-core/playwright';
import { BrowserContext, expect, Page, test } from '@playwright/test';

const WCAG = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'];

async function open(context: BrowserContext, persona: string | null, address: string) {
  if (persona) await context.request.post('/api/v1/demo/login', { data: { persona } });
  const page = await context.newPage();
  await page.goto(address);
  await page.waitForSelector('html[data-ready="true"]');
  return page;
}

/** Goes there with Tab, and checks that the outline shows where the keyboard is. */
async function reach(
  page: Page,
  role: 'button' | 'link' | 'textbox' | 'checkbox',
  name: string | RegExp,
) {
  const target = page.getByRole(role, { name, exact: true });
  await expect(target).toBeVisible();
  for (let i = 0; i < 80; i++) {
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
async function type(page: Page, name: string | RegExp, text: string) {
  await reach(page, 'textbox', name);
  await page.keyboard.press('ControlOrMeta+a');
  await page.keyboard.type(text);
}
async function accessible(page: Page) {
  expect((await new AxeBuilder({ page }).withTags(WCAG).analyze()).violations).toEqual([]);
}
const heading = (page: Page, name: string) => page.getByRole('heading', { name, exact: true });

test.describe('homes and gifts', () => {
  test.describe.configure({ mode: 'serial' });
  test.beforeEach(async ({ context }) => {
    await context.request.post('/api/v1/demo/reset');
  });
  test.afterAll(async ({ request }) => {
    await request.post('/api/v1/demo/reset');
  });

  test('from an application to a home, and the plan follows', async ({ context }) => {
    const page = await open(context, 'amira', '/staff/homes');
    await press(page, 'link', 'Open Mill Lane 4');
    await expect(page.getByText('Visits on Wed 30 Dec. No application sent yet')).toBeVisible();
    await accessible(page);
    await expect(page.getByRole('link', { name: 'Rosa moves in' })).toHaveCount(0);

    await press(page, 'button', 'Write down that it was sent, for Rosa');
    await expect(page.getByText('sent on Fri 25 Dec. No answer yet')).toBeVisible();
    await press(page, 'button', 'Write down the answer, for Rosa');
    await expect(heading(page, 'Rosa')).toBeFocused();
    await press(page, 'button', 'Save the answer');
    await expect(page.getByText('Choose what the landlord said.')).toBeVisible();
    await page.keyboard.press('Enter');
    await expect(page.getByRole('button', { name: /^Yes/ })).toHaveAttribute(
      'aria-pressed',
      'true',
    );
    await accessible(page);
    await press(page, 'button', 'Save the answer');

    await press(page, 'link', 'Rosa moves in');
    await expect(heading(page, 'Rosa moves in')).toBeVisible();
    await press(page, 'button', 'Rosa moves in');
    await expect(page.getByText('Choose the day, within one year')).toBeVisible();
    await page.getByLabel('Moves in on').fill('2026-12-25');
    await type(page, 'We help with, in euros', '180.50');
    await page.getByLabel('Rent help until').fill('2027-06-30');
    await expect(page.getByText(/^Rosa pays 299.50 euros a month until 30 June/)).toBeVisible();
    await reach(page, 'checkbox', 'Bedding');
    await page.keyboard.press('Space');
    await accessible(page);
    await press(page, 'button', 'Rosa moves in');

    await expect(heading(page, 'Rosa at home')).toBeVisible();
    await expect(page.getByText('We pay 180.50 of 480 euros a month')).toBeVisible();
    await press(page, 'button', /^Still home, needs help/);
    await type(page, /^What should we remember/, 'The key does not turn well');
    await press(page, 'button', 'Save the visit');
    await expect(page.getByText('The visit is saved.')).toBeVisible();
    await expect(page.getByText(/needs help: The key does not turn well/)).toBeVisible();
    await press(page, 'button', 'Change the rent help');
    await type(page, 'We help with, in euros', '481');
    await press(page, 'button', 'Save');
    await expect(page.getByText('The help cannot be more than the rent')).toBeVisible();
    await accessible(page);

    await page.goto('/staff/reminders');
    await expect(page.getByRole('link', { name: /^Visit Rosa at home/ })).toHaveCount(3);
    await expect(page.getByText('Visit Mill Lane 4')).toHaveCount(0);
    await accessible(page);
    await page.goto('/staff/cases/rosa');
    await expect(page.locator('li', { hasText: 'Moved in' })).toContainText('Done');
    await page.goto('/staff/homes');
    await expect(page.getByText('Mill Lane 4', { exact: true })).toHaveCount(0);
  });

  test('add a home, plan a visit and stop it, by keyboard only', async ({ context }) => {
    const page = await open(context, 'amira', '/staff/homes');
    await press(page, 'link', 'Add a home');
    await press(page, 'button', 'Add this home');
    await expect(page.getByText('Write the address')).toBeVisible();
    await page.keyboard.type('Invented Lane 9');
    await type(page, 'For how many people?', '1');
    await type(page, 'Floor, 0 is ground', '5');
    await type(page, 'Rent a month, in euros', '410,5');
    await page.getByLabel('Free from').fill('2027-02-01');
    await type(page, 'Who rents it out?', 'Invented Homes');
    await press(page, 'button', 'Add this home');

    await expect(page.getByText('Flat for 1 person, floor 5. There are stairs.')).toBeVisible();
    await expect(page.getByText('410.50 euros a month, without heating.')).toBeVisible();
    await press(page, 'button', /^Rosa/);
    await page.getByLabel('On which day?').fill('2026-12-28');
    await press(page, 'button', 'Plan this visit');
    await expect(page.getByText('The visit is in the plan of Rosa.')).toBeVisible();
    await press(page, 'button', 'Stop, for Rosa');
    await expect(page.getByText(/^Stopped for Rosa/)).toBeVisible();

    await press(page, 'link', 'Change Invented Lane 9');
    await reach(page, 'checkbox', 'It is no longer free');
    await page.keyboard.press('Space');
    await press(page, 'button', 'Save the change');
    await expect(heading(page, 'Free homes')).toBeVisible();
    await expect(page.getByText('Mill Lane 4', { exact: true })).toBeVisible();
    await expect(page.getByText('Invented Lane 9')).toHaveCount(0);
  });

  test('a visitor gives money, the shelter uses it, and the visitor sees it', async ({
    context,
    browser,
  }) => {
    const outside = await browser.newContext();
    const visitor = await open(outside, null, '/');
    await press(visitor, 'link', 'give money');
    await expect(heading(visitor, 'Give money')).toBeVisible();
    await press(visitor, 'button', 'Give');
    await expect(visitor.getByText('Choose an amount.')).toBeVisible();
    await press(visitor, 'button', /^Another amount/);
    await expect(visitor.getByRole('textbox')).toBeFocused();
    await visitor.keyboard.type('12.50');
    await accessible(visitor);
    await press(visitor, 'button', 'Give 12.50 euros');
    await expect(heading(visitor, 'Thank you')).toBeFocused();
    const number = await visitor.getByText(/^HH-\d+$/).innerText();
    await accessible(visitor);
    await press(visitor, 'link', 'Follow this gift');
    await expect(visitor.getByText('Nothing is used yet.')).toBeVisible();
    expect(visitor.url()).not.toContain(number);

    const page = await open(context, 'helena', '/staff/donations');
    await expect(page.getByText('101.50 euros', { exact: true })).toBeVisible();
    await type(page, 'What did you buy?', '10 pairs of socks');
    await type(page, 'What did it cost, in euros?', '101.51');
    await press(page, 'button', 'Save');
    await expect(page.getByText('There is not enough money from gifts for this.')).toBeVisible();
    await accessible(page);
    await type(page, 'What did it cost, in euros?', '100');
    await press(page, 'button', 'Save');
    await expect(page.getByText('Saved: 10 pairs of socks, 100 euros.')).toBeVisible();
    await expect(page.getByText('1.50 euros', { exact: true })).toBeVisible();

    await press(visitor, 'button', 'Show my gift');
    await expect(visitor.getByText('Part of 10 pairs of socks, 11 euros')).toBeVisible();
    await expect(visitor.getByText('1.50 euros are not used yet.')).toBeVisible();
    await accessible(visitor);
    await outside.close();
  });

  test('someone brings what they promised and gets a receipt', async ({ context }) => {
    const page = await open(context, 'helena', '/staff/donations');
    await press(page, 'link', 'Something was brought');
    await type(page, /^Number of the promise/, 'P-WRONG');
    await type(page, 'What is it?', 'Blankets');
    await type(page, 'How many?', '9');
    await press(page, 'button', 'Save and give a receipt');
    await expect(page.getByText(/^We do not know this number/)).toBeVisible();
    await accessible(page);
    await type(page, /^Number of the promise/, 'p-dem0');
    await press(page, 'button', 'Save and give a receipt');
    await expect(heading(page, 'The receipt number')).toBeFocused();
    await accessible(page);

    // The stock room has 9 more, so we ask for 9 less, and the promise is kept.
    const needs = await context.request.get('/api/v1/public/needs');
    const { needs: list } = (await needs.json()) as {
      needs: { code: string; needed: number; promised: number }[];
    };
    expect(list.find((need) => need.code === 'blankets')).toMatchObject({
      needed: 16,
      promised: 0,
    });
  });
});

const SCREENS: [string | null, string][] = [
  ['amira', '/staff/homes?draft=demo'],
  ['amira', '/staff/homes/new'],
  ['amira', '/staff/homes/mill-lane-4?draft=demo&state=applied'],
  ['amira', '/staff/homes/station-court-3?draft=demo&state=visit'],
  ['amira', '/staff/homes/mill-lane-4/move-in/demo?draft=demo'],
  ['amira', '/staff/homes/lived-in/demo?draft=demo'],
  ['helena', '/staff/donations?draft=demo'],
  ['helena', '/staff/donations/new?draft=demo'],
  [null, '/give-money?draft=demo'],
  [null, '/give-money?draft=demo&state=done'],
  [null, '/?draft=demo&state=gift-partly'],
];
for (const [persona, address] of SCREENS) {
  test(`${address}: accessible and no sideways scrolling`, async ({ context }) => {
    const page = await open(context, persona, address);
    for (const width of [1360, 768, 390, 320]) {
      await page.setViewportSize({ width, height: 844 });
      const wider = await page.evaluate(
        () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
      );
      expect(wider, `at ${width}`).toBeLessThanOrEqual(0);
      await accessible(page);
    }
  });
}
