import AxeBuilder from '@axe-core/playwright';
import { BrowserContext, expect, Page, test } from '@playwright/test';

const WCAG = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'];
const FORM = '/staff/guests/new';
const BOARD = '/api/v1/sites/harbour-street/board';

interface BoardAnswer {
  counts: Record<string, number>;
  rooms: { beds: { id: string; label: string }[] }[];
  waiting: { who: { id: string; name: string } }[];
}

async function open(context: BrowserContext, address = FORM, persona = 'dana'): Promise<Page> {
  await context.request.post('/api/v1/demo/login', { data: { persona } });
  const page = await context.newPage();
  await page.goto(address);
  await page.waitForSelector('html[data-ready="true"]');
  return page;
}

const button = (page: Page, name: string | RegExp) => page.getByRole('button', { name });
const board = async (context: BrowserContext) =>
  (await (await context.request.get(BOARD)).json()) as BoardAnswer;

async function hold(context: BrowserContext, label: string, name: string): Promise<void> {
  const { rooms, waiting } = await board(context);
  const bed = rooms.flatMap((room) => room.beds).find((item) => item.label === label)?.id;
  const guest = waiting.find((entry) => entry.who.name === name)?.who.id;
  const token = (await context.cookies()).find((cookie) => cookie.name === '__Host-csrf')?.value;
  const answer = await context.request.post('/api/v1/bed-holds', {
    data: { bed, guest },
    headers: { 'Idempotency-Key': crypto.randomUUID(), 'X-CSRFToken': token ?? '' },
  });
  expect(answer.ok(), await answer.text()).toBe(true);
}

// They share one demo evening, so they take turns.
test.describe('registering a guest', () => {
  test.describe.configure({ mode: 'serial' });

  test.beforeEach(async ({ context }) => {
    await context.request.post('/api/v1/demo/reset');
  });

  test('works with the keyboard only', async ({ context }) => {
    const page = await open(context);
    const reach = async (name: string, role: 'button' | 'textbox' | 'checkbox' = 'button') => {
      const target = page.getByRole(role, { name, exact: role === 'button' });
      for (let i = 0; i < 60; i++) {
        if (await target.evaluate((element) => element === document.activeElement)) break;
        await page.keyboard.press('Tab');
      }
      await expect(target).toBeFocused();
      await expect(target).toHaveCSS('outline-width', '3px');
    };
    const press = async (name: string) => {
      await reach(name);
      await page.keyboard.press('Enter');
    };
    // Without a nickname the page says so and goes there.
    await press('Save without a bed');
    const nickname = page.getByLabel('Nickname');
    await expect(nickname).toBeFocused();
    await expect(page.getByText('Type a nickname. Any name is fine.')).toBeVisible();
    await page.keyboard.type('Sami');
    for (const box of await page.getByRole('checkbox').all()) await expect(box).not.toBeChecked();

    await press('Same person');
    await expect(button(page, 'Undo')).toBeFocused();
    await page.keyboard.press('Enter');
    await expect(button(page, 'Same person')).toBeFocused();
    await press('Different person');

    await press('Lower bunk');
    await reach('Bed and stay dates', 'checkbox');
    await page.keyboard.press('Space');
    await expect(page.getByText('Until 25 March')).toBeVisible();
    await press('Men');
    await reach(
      'Bed 1-07 Chosen Lower bunk, close to the toilets, quiet corner. No drawbacks found.',
    );
    await press('Save and hold Bed 1-07');

    await expect(page).toHaveURL(/\/staff\/arrivals$/);
    const result = page.getByText(/^Sami is registered\. Bed 1-07 is held until \d\d:\d\d\.$/);
    await expect(result).toBeVisible();
    await expect(page.locator('hh-saved-line [role=status]')).toBeFocused();
    await expect(button(page, /^Sami .*Bed 1-07/)).toHaveAttribute('aria-pressed', 'true');
  });

  test('only a nickname, and then someone still has to ask about the room', async ({ context }) => {
    const page = await open(context);
    await page.getByLabel('Nickname').fill('Quill');
    await button(page, 'Save without a bed').click();
    await expect(page.getByText('Quill is registered and on the waiting list.')).toBeVisible();
    for (const bed of ['1-07 Free', '4-01 Free']) {
      await button(page, bed).click();
      await expect(button(page, /^Quill .*Room not asked yet$/)).toBeVisible();
    }
    await page.getByRole('link', { name: 'Arrivals' }).click();
    await page.getByRole('link', { name: 'Beds' }).click();
    await expect(page.getByText('Quill is registered')).toHaveCount(0);
  });

  test('a link to an earlier record can be undone', async ({ context }) => {
    const page = await open(context, `${FORM}?draft=demo`);
    await button(page, 'Same person').click();
    await button(page, 'Save and hold Bed 1-07').click();
    await expect(page.getByText('Linked to Samy’s earlier record.')).toBeVisible();
    await button(page, 'Undo the link').click();
    await expect(page.getByText('Sami and Samy are two guests again.')).toBeVisible();
    await expect(button(page, 'Undo the link')).toHaveCount(0);
    await expect(page.locator('hh-saved-line [role=status]')).toBeFocused();
    await expect(button(page, /^Sami .*Bed 1-07/)).toBeVisible();
    // Sami was on the waiting list before, so there is still only one Sami.
    const { waiting } = await board(context);
    expect(waiting.filter((entry) => entry.who.name === 'Sami')).toEqual([]);
  });

  test('if someone else takes the bed, everything stays as typed', async ({ context }) => {
    const page = await open(context, `${FORM}?draft=demo`);
    await page.getByLabel('Legal name (optional)').fill('Invented Name');
    await button(page, 'Same person').click();
    await hold(context, '1-07', 'Joel');
    await button(page, 'Save and hold Bed 1-07').click();
    await expect(page.getByRole('alert')).toHaveText('Someone else took Bed 1-07');
    await expect(page.getByLabel('Legal name (optional)')).toHaveValue('Invented Name');
    await expect(page.getByLabel('Speaks')).toHaveValue('Arabic, some English');
    await expect(page.getByRole('checkbox', { name: 'Bed and stay dates' })).toBeChecked();
    await expect(page.getByText('Linked to Samy’s earlier record.')).toBeVisible();
    expect((await board(context)).waiting.map((entry) => entry.who.name)).toContain('Sami');
    await button(page, 'Save and hold Linden House 04').click();
    await expect(page.getByText('Linden House 04 is held until')).toBeVisible();
    expect((await board(context)).waiting.map((entry) => entry.who.name)).not.toContain('Sami');
  });

  test('without an answer it never looks saved, and it is saved once', async ({ context }) => {
    const page = await open(context);
    const keys: (string | undefined)[] = [];
    // The form arrives, but the answer gets lost on the way back.
    await page.route('**/api/v1/guests', async (route) => {
      keys.push(route.request().headers()['idempotency-key']);
      if (keys.length > 1) return route.continue();
      await route.fetch();
      await context.setOffline(true);
      return route.abort();
    });
    await page.getByLabel('Nickname').fill('Quill');
    await button(page, /^Men$/).click();
    await expect(button(page, /^Bed 1-07/)).toBeVisible();
    await button(page, 'Save and hold Bed 1-07').click();
    await expect(page.getByText('Not confirmed')).toBeVisible();
    await expect(page.getByText('We do not know yet if this is saved.')).toBeVisible();
    await expect(page.getByText('is registered')).toHaveCount(0);
    await expect(button(page, 'Save without a bed')).toHaveAttribute('aria-disabled', 'true');
    await context.setOffline(false);
    await expect(page.getByText('Quill is registered.')).toBeVisible({ timeout: 10_000 });
    expect(new Set(keys).size).toBe(1);
    expect((await board(context)).counts).toMatchObject({ free: 5, held: 3 });
  });

  test('a family gets beds in one room, in one step', async ({ context }) => {
    const page = await open(context);
    await page.getByLabel('Nickname').fill('Quill');
    await button(page, 'Link a family member').click();
    const field = page.getByLabel('Nickname').nth(1);
    await expect(field).toBeFocused();
    await field.fill('Mina');
    await button(page, /^Mina Waiting at the door/).click();
    await expect(button(page, 'Link a family member')).toBeFocused();
    await button(page, 'Link a family member').click();
    await field.fill('Nour');
    await button(page, 'Add Nour as a child').click();
    await button(page, 'Save and hold 3 beds').click();
    await expect(page.getByText(/Room 4, 3 beds are held until/)).toBeVisible();
    for (const name of ['4-01', '4-02', '4-03']) {
      await expect(button(page, new RegExp(`Bed ${name} Hold ends in`))).toBeVisible();
    }
  });

  test('a protected shelter is never offered or named', async ({ context }) => {
    const answers: string[] = [];
    const page = await context.newPage();
    page.on('response', (response) => {
      if (/duplicate-check|bed-suggestions/.test(response.url())) {
        void response.text().then((text) => answers.push(text));
      }
    });
    await context.request.post('/api/v1/demo/login', { data: { persona: 'dana' } });
    await page.goto(FORM);
    await page.getByLabel('Nickname').fill('Sami');
    await button(page, 'Women').click();
    await expect.poll(() => answers.length).toBeGreaterThan(1);
    expect(answers.join()).not.toContain('Rowan');
  });

  test('on a phone, a bed on the board leads to its panel', async ({ context }) => {
    const page = await open(context, '/staff/beds');
    await page.setViewportSize({ width: 390, height: 844 });
    await button(page, '1-07 Free').click();
    const heading = page.getByRole('heading', { name: 'Bed 1-07' });
    await expect(heading).toBeInViewport();
    await expect(heading).toBeFocused();
    await page.setViewportSize({ width: 1360, height: 900 });
    await button(page, /^1-01 /).click();
    await expect(page.getByRole('heading', { name: 'Bed 1-01' })).not.toBeFocused();
  });

  test('others cannot open it', async ({ context }) => {
    const page = await open(context, FORM, 'tomas');
    await expect(page).toHaveURL(/\/staff\/kitchen$/);
    const answer = await context.request.get('/api/v1/consent-options');
    expect(answer.status()).toBe(403);
  });
});

const STATES = [
  'empty',
  'example',
  'no-nickname',
  'family-open',
  'family-linked',
  'bed-taken',
  'bed-cleaning',
  'no-bed-fits',
  'not-saved',
];

for (const state of STATES) {
  test(`${state}: accessible and no sideways scrolling on every size`, async ({ context }) => {
    const more = state === 'example' ? '' : `&state=${state}`;
    const page = await open(context, `${FORM}?draft=demo${more}`);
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
