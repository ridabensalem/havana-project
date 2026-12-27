import AxeBuilder from '@axe-core/playwright';
import { BrowserContext, expect, Page, test } from '@playwright/test';

const WCAG = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'];

async function open(context: BrowserContext, persona: string, address: string): Promise<Page> {
  await context.request.post('/api/v1/demo/login', { data: { persona } });
  const page = await context.newPage();
  await page.goto(address);
  await page.waitForSelector('html[data-ready="true"]');
  return page;
}

/** Goes there with Tab, and checks that the outline shows where the keyboard is. */
async function reach(
  page: Page,
  role: 'button' | 'link' | 'textbox' | 'slider',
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
  return target;
}
async function press(page: Page, role: 'button' | 'link', name: string | RegExp) {
  await reach(page, role, name);
  await page.keyboard.press('Enter');
}
async function accessible(page: Page) {
  expect((await new AxeBuilder({ page }).withTags(WCAG).analyze()).violations).toEqual([]);
}
const heading = (page: Page, name: string) => page.getByRole('heading', { name });

test.describe('a cold night', () => {
  test.describe.configure({ mode: 'serial' });
  test.beforeEach(async ({ context }) => {
    await context.request.post('/api/v1/demo/reset');
  });
  test.afterAll(async ({ request }) => {
    await request.post('/api/v1/demo/reset');
  });

  test('the temperature follows the pointer and the arrow keys', async ({ context }) => {
    const page = await open(context, 'helena', '/staff/tonight');
    const reading = page.locator('hh-temperature-chart .top strong');
    await expect(reading).toHaveText('02:00, −7°');
    await page.locator('hh-temperature-chart rect').nth(3).hover();
    await expect(reading).toHaveText('21:00, −5.4°');

    const chart = await reach(page, 'slider', 'Temperature by hour');
    await page.keyboard.press('ArrowRight');
    await expect(reading).toHaveText('22:00, −5.8°');
    await expect(chart).toHaveAttribute('aria-valuetext', '22:00, −5.8°');
    await page.keyboard.press('End');
    await expect(reading).toHaveText('09:00, −1.8°');

    const hours = page.getByRole('list', { name: 'Temperature of every hour' });
    await expect(hours.getByRole('img')).toHaveCount(16);
    await expect(hours.getByRole('img', { name: '20:00, −5°' })).toBeAttached();
    await accessible(page);
  });

  test('close the plan early and open it again, by keyboard only', async ({ context }) => {
    const page = await open(context, 'helena', '/staff/tonight');
    await press(page, 'button', 'Close the plan early');
    const reason = page.getByRole('textbox', { name: /^Why should the plan close early/ });
    await expect(reason).toBeFocused();
    await page.keyboard.press('Enter');
    await expect(page.getByText('Write a short reason.')).toBeVisible();
    await expect(heading(page, 'The cold night plan is open')).toBeVisible();
    await accessible(page);

    await page.keyboard.type('The forecast was wrong.');
    await page.keyboard.press('Enter');
    await expect(heading(page, 'The cold night plan is closed')).toBeFocused();
    await expect(page.getByText(/^Closed early by Helena M\./)).toContainText(
      '“The forecast was wrong.” The teams were told.',
    );
    await accessible(page);

    await press(page, 'button', 'Open it again');
    await expect(page.getByRole('textbox', { name: /^Why should the plan open/ })).toBeFocused();
    await page.keyboard.type('Snow is coming');
    await page.keyboard.press('Enter');
    await expect(heading(page, 'The cold night plan is open')).toBeFocused();
    await expect(page.getByText(/^Opened by Helena M\./)).toContainText('“Snow is coming”');
  });

  test('plan a ride, by keyboard only', async ({ context }) => {
    const page = await open(context, 'helena', '/staff/tonight');
    await press(page, 'link', 'Team Station, plan a ride');
    await expect(heading(page, 'Plan a ride')).toBeVisible();
    await press(page, 'button', 'Plan this ride');
    await expect(page.getByText('Choose who comes along.')).toBeVisible();
    await press(page, 'button', /^Emre/);
    await press(page, 'button', /^Linden House/);
    await reach(page, 'textbox', /^When do they arrive/);
    await page.keyboard.type('soon');
    await press(page, 'button', 'Plan this ride');
    await expect(page.getByText('Write a time, for example 19:10.')).toBeVisible();
    await expect(page.getByText('Rowan House')).toHaveCount(0);
    await accessible(page);
    const now = await page.request.get('/api/v1/cold-plans/tonight');
    const later = new Date(Date.parse(((await now.json()) as { now: string }).now) + 2_700_000);
    const time = later.toISOString().slice(11, 16);
    await page.keyboard.press('Shift+Tab');
    await page.getByRole('textbox').fill(time);
    await press(page, 'button', 'Plan this ride');
    await expect(page.getByText('Bringing Emre to Linden House')).toBeVisible();
    await expect(page.getByText(`Arrives ${time}`)).toBeVisible();
    await expect(page.getByText(/^Bringing Man, grey hat to Harbour Street/)).toBeVisible();
  });

  test('extra beds reach the bed board only when a manager says so', async ({ context }) => {
    const page = await open(context, 'helena', '/staff/tonight');
    await press(page, 'link', 'Harbour Street');
    await reach(page, 'textbox', /^How many extra beds are ready/);
    await page.keyboard.press('ControlOrMeta+a');
    await page.keyboard.type('9');
    await press(page, 'button', 'Save');
    await expect(page.getByText('Write a number from 1 to 8.')).toBeVisible();
    await page.keyboard.press('ControlOrMeta+a');
    await page.keyboard.type('3');
    await press(page, 'button', 'Save');
    await expect(page.getByText(/^3 extra beds are open tonight/)).toContainText('not on the bed');
    await accessible(page);

    const board = await context.newPage();
    await board.goto('/staff/beds');
    await expect(board.getByText('Room 5')).toBeVisible();
    await expect(board.getByText('Dining hall')).toHaveCount(0);

    await press(page, 'button', 'Show them on the bed board');
    await expect(page.getByText(/They are on the bed board/)).toBeVisible();
    // The open board hears it without a reload.
    await expect(board.getByRole('heading', { name: 'Dining hall' })).toBeVisible();
    await expect(board.getByRole('button', { name: /E-0\d/ })).toHaveCount(3);
    await accessible(board);

    await press(page, 'button', 'Close the extra beds');
    await expect(page.getByText(/^No extra beds are ready/)).toBeVisible();
    await expect(board.getByText('Dining hall')).toHaveCount(0);
  });

  test('someone who was turned away is said first, and clearly', async ({ context }) => {
    const page = await open(context, 'helena', '/staff/tonight?draft=demo&state=turned-away');
    await expect(page.getByRole('alert')).toContainText('1 person was turned away tonight');
    await accessible(page);
  });

  test('in Arabic the night runs from right to left', async ({ context }) => {
    await context.request.post('/api/v1/demo/login', { data: { persona: 'helena' } });
    const page = await context.newPage();
    await page.addInitScript(() => localStorage.setItem('havana-language', 'ar'));
    await page.goto('/staff/tonight');
    await page.waitForSelector('html[data-ready="true"]');
    await expect(page.locator('html')).toHaveAttribute('dir', 'rtl');
    const [first, last] = await Promise.all(
      [0, 15].map((place) =>
        page
          .locator('hh-temperature-chart rect')
          .nth(place)
          .boundingBox()
          .then((box) => box!.x),
      ),
    );
    expect(first).toBeGreaterThan(last!);
    // No word of the chart is cut off or on top of the numbers.
    const svg = (await page.locator('hh-temperature-chart svg').boundingBox())!;
    for (const text of await page.locator('hh-temperature-chart text').all()) {
      const box = (await text.boundingBox())!;
      expect(box.x).toBeGreaterThanOrEqual(svg.x - 1);
      expect(box.x + box.width).toBeLessThanOrEqual(svg.x + svg.width + 1);
    }
    await page.screenshot({ path: 'e2e/results/cold-night-ar.png', fullPage: true });
    await accessible(page);
  });
});
