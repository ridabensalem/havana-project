import AxeBuilder from '@axe-core/playwright';
import { Browser, BrowserContext, expect, Page, test } from '@playwright/test';

const WCAG = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'];

async function open(context: BrowserContext, address: string, persona = 'tomas'): Promise<Page> {
  await context.request.post('/api/v1/demo/login', { data: { persona } });
  const page = await context.newPage();
  await page.goto(`/staff${address}`);
  await page.waitForSelector('html[data-ready="true"]');
  return page;
}
const newPage = async (browser: Browser, address: string, persona: string) =>
  open(await browser.newContext(), address, persona);
const button = (page: Page, name: string | RegExp) => page.getByRole('button', { name });
const row = (page: Page, item: string) =>
  page.getByRole('row').filter({ has: page.getByRole('rowheader', { name: item, exact: true }) });

test.describe('kitchen', () => {
  test.describe.configure({ mode: 'serial' });
  test.beforeEach(async ({ context }) => {
    await context.request.post('/api/v1/demo/reset');
  });

  test('a count and a delivery with the keyboard only', async ({ context }) => {
    const page = await open(context, '/kitchen');
    const reach = async (name: string, role: 'button' | 'link' | 'textbox' | 'combobox') => {
      const target = page.getByRole(role, { name, exact: true });
      await expect(target).toBeVisible();
      for (let i = 0; i < 60; i++) {
        if (await target.evaluate((element) => element === document.activeElement)) break;
        await page.keyboard.press('Tab');
      }
      await expect(target).toBeFocused();
      await expect(target).toHaveCSS('outline-width', '3px');
    };
    await reach('Count stock', 'link');
    await page.keyboard.press('Enter');
    await reach('Milk, batch M-118, counted', 'textbox');
    await page.keyboard.type('4,5');
    await expect(page.getByText('1.5 litres less. What happened?')).toBeVisible();
    // Without a reason nothing is saved, and the first choice gets the focus.
    await reach('Save the count', 'button');
    await page.keyboard.press('Enter');
    await expect(page.getByText('Choose what happened.')).toBeVisible();
    await expect(button(page, 'Used')).toBeFocused();
    await page.keyboard.press('Space');
    await reach('Save the count', 'button');
    await page.keyboard.press('Enter');
    await expect(page.getByText('The count is saved. 1 batch counted, 1 changed.')).toBeVisible();
    await expect(row(page, 'Milk')).toContainText('4.5 litres');

    await reach('Record a delivery', 'link');
    await page.keyboard.press('Enter');
    await reach('Item', 'combobox');
    await page.keyboard.type('Something');
    await reach('What is it called?', 'textbox');
    await page.keyboard.type('Oats');
    await reach('We use each day, about', 'textbox');
    await page.keyboard.type('1');
    await reach('How much, in kg', 'textbox');
    await page.keyboard.type('10');
    for (let i = 0; i < 9; i++) {
      await page.keyboard.press('Tab');
      if (await page.getByRole('checkbox').evaluate((box) => box === document.activeElement)) break;
    }
    await page.keyboard.press('Space');
    await reach('Save the delivery', 'button');
    await page.keyboard.press('Enter');
    await expect(page.getByText('The delivery is saved. Write O-001 on the box.')).toBeVisible();
    await expect(row(page, 'Oats')).toContainText('10 days');
  });

  test('spare portions are saved after a moment', async ({ context }) => {
    const page = await open(context, '/kitchen');
    await button(page, 'One portion more').click();
    await button(page, 'One portion more').click();
    await expect(page.getByText('32', { exact: true })).toBeVisible();
    await expect(page.getByText('8 spare for the cold night.')).toBeVisible();
    await expect(page.getByText('10 spare for the cold night.')).toBeVisible();
    await button(page, 'One portion less').click();
    // Leaving at once still saves it.
    await page.getByRole('link', { name: 'Deliveries' }).click();
    await expect(page.getByRole('heading', { name: 'Deliveries' })).toBeVisible();
    await page.getByRole('link', { name: 'Kitchen', exact: true }).click();
    await expect(page.getByText('9 spare for the cold night.')).toBeVisible();
    await expect(page.getByText('31', { exact: true })).toBeVisible();
  });

  test('without an answer a delivery does not look saved, and counts once', async ({ context }) => {
    const page = await open(context, '/kitchen/delivery');
    await page.getByRole('combobox', { name: 'Item' }).selectOption('Red lentils');
    await page.getByRole('textbox', { name: 'How much, in kg' }).fill('10');
    await page.getByLabel(/^Use by/).fill('2020-01-01');
    await button(page, 'Save the delivery').click();
    await expect(page.getByText('This date has passed. Check the packet.')).toBeVisible();
    await page.getByLabel(/^Use by/).fill('2027-03-14');
    await page.getByRole('textbox', { name: 'Batch number (optional)' }).fill('L-042');
    await page.route('**/deliveries', async (route) => {
      await route.fetch(); // It arrives, but the answer gets lost.
      await route.abort();
      await page.unroute('**/deliveries');
    });
    await button(page, 'Save the delivery').click();
    await expect(page.getByText('Not saved yet')).toBeVisible();
    await expect(page.getByText('The delivery is saved.')).toBeVisible({ timeout: 15_000 });
    await expect(row(page, 'Red lentils')).toContainText('14 kg');
    await expect(row(page, 'Red lentils')).toContainText('Enough');
  });

  test('a wrong delivery is taken back and stays on the list', async ({ context }) => {
    const page = await open(context, '/deliveries');
    await expect(page.getByText('Red lentils')).toHaveCount(0);
    await button(page, 'This was wrong: Milk, 20 litres').click();
    await expect(page.getByText(/^Some of it is used already/)).toBeVisible();
    await button(page, 'This was wrong: Bread, 18 loaves').click();
    await expect(page.getByText(/Taken back at 18:40/)).toBeVisible();
    await expect(page.getByRole('heading', { name: 'Today' })).toBeFocused();
    await button(page, 'Show older').click();
    await expect(page.getByText('Red lentils, 12 kg')).toBeVisible();
    await page.getByRole('link', { name: 'Kitchen', exact: true }).click();
    await expect(row(page, 'Rice')).toBeVisible();
    await expect(row(page, 'Bread')).toHaveCount(0);
  });

  test('a sponsor for a day without one', async ({ context }) => {
    const page = await open(context, '/kitchen');
    await page.getByRole('link', { name: /^Wed 30/ }).click();
    await expect(page.getByRole('heading', { name: 'Wednesday 30 December' })).toBeVisible();
    await button(page, 'A sponsor').click();
    await button(page, 'Save the day').click();
    await expect(page.getByRole('textbox', { name: /^Name of the sponsor/ })).toBeFocused();
    await page.keyboard.type('Harbour choir');
    await page.getByRole('textbox', { name: 'What is there to eat?' }).fill('Potato soup');
    await button(page, 'Save the day').click();
    await expect(page.getByText('Wednesday 30 December is saved.')).toBeVisible();
    await expect(
      page.getByRole('link', { name: /^Wed 30 Harbour choir Potato soup/ }),
    ).toBeVisible();
  });

  test('what a guest needs reaches the kitchen as a number', async ({ context, browser }) => {
    const desk = await open(context, '/arrivals', 'dana');
    const kitchen = await newPage(browser, '/kitchen', 'tomas');
    const nuts = kitchen.locator('.need', { hasText: 'No nuts' });
    await expect(nuts).toContainText('2');
    await desk.getByRole('checkbox', { name: /^Food needs asked/ }).check();
    await button(desk, 'No nuts').click();
    const agrees = desk.getByRole('checkbox', { name: /^Emil agrees/ });
    await expect(agrees).not.toBeChecked();
    const saved = desk.waitForResponse((answer) => answer.url().endsWith('/food-needs'));
    await agrees.check();
    await saved;
    await expect(agrees).toBeChecked();
    await expect(async () => {
      await kitchen.reload();
      await expect(nuts).toContainText('3', { timeout: 2_000 });
    }).toPass();
    await expect(kitchen.getByText('Emil')).toHaveCount(0);
    await button(desk, 'Check in Emil').click();
    await expect(desk.getByText('Emil is checked in to bed 1-09.')).toBeVisible();
    await expect(agrees).toBeChecked();
    await kitchen.reload();
    await expect(kitchen.getByText(/21 guests in, 1 expected/)).toBeVisible();
    await kitchen.context().close();
  });

  test('a manager sees the kitchen, a desk worker does not', async ({ context, browser }) => {
    const manager = await open(context, '/kitchen', 'helena');
    await expect(manager.getByRole('heading', { name: 'Kitchen and stock' })).toBeVisible();
    const desk = await newPage(browser, '/kitchen', 'dana');
    await expect(desk).toHaveURL(/\/staff\/beds$/);
    await desk.context().close();
  });
});

for (const [address, persona] of [
  ['/kitchen', 'tomas'],
  ['/kitchen?draft=demo&state=few-guests', 'tomas'],
  ['/kitchen?draft=demo&state=no-stock', 'tomas'],
  ['/kitchen?draft=demo&state=no-connection', 'tomas'],
  ['/kitchen?draft=demo&state=load-failed', 'tomas'],
  ['/kitchen/count?draft=demo&state=filled', 'tomas'],
  ['/kitchen/delivery?draft=demo&state=new-item', 'tomas'],
  ['/kitchen/delivery?draft=demo&state=not-saved', 'tomas'],
  ['/kitchen/day/2026-12-30?draft=demo&state=sponsor', 'tomas'],
  ['/deliveries', 'tomas'],
  ['/deliveries?draft=demo&state=none', 'tomas'],
  ['/arrivals?draft=demo&state=food-needs', 'dana'],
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
