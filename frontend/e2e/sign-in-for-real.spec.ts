import { expect, Page, test } from '@playwright/test';
import { execFileSync } from 'node:child_process';
import { createHmac, randomUUID } from 'node:crypto';

const PASSWORD = 'an-invented-long-password';

/** Makes a new invented account in the running system, as an administrator would. */
function createStaff(): string {
  const email = `browser-test-${randomUUID().slice(0, 8)}@example.org`;
  const command = 'compose exec -T api python manage.py create_staff'.split(' ');
  execFileSync(
    'docker',
    [...command, email, 'Browser Test', 'intake_worker', '--site', 'harbour-street'],
    { input: `${PASSWORD}\n`, cwd: '..', stdio: ['pipe', 'ignore', 'pipe'] },
  );
  return email;
}

/** What an authenticator app does with the key. */
function codeFor(key: string, step: number): string {
  const letters = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ234567';
  const bits = [...key.replace(/\s/g, '')]
    .map((letter) => letters.indexOf(letter).toString(2).padStart(5, '0'))
    .join('');
  const secret = Buffer.from((bits.match(/.{8}/g) ?? []).map((byte) => parseInt(byte, 2)));
  const counter = Buffer.alloc(8);
  counter.writeBigUInt64BE(BigInt(step));
  const digest = createHmac('sha1', secret).update(counter).digest();
  const start = (digest.at(-1) ?? 0) & 15;
  return String((digest.readUInt32BE(start) & 0x7fffffff) % 1_000_000).padStart(6, '0');
}

const now = () => Math.floor(Date.now() / 30_000);

async function typePassword(page: Page, email: string): Promise<void> {
  await expect(page.getByRole('heading', { name: 'Staff sign in' })).toBeVisible();
  await page.getByLabel('Work email').focus();
  await page.keyboard.type(email);
  await page.keyboard.press('Tab');
  await page.keyboard.type(PASSWORD);
  await page.keyboard.press('Enter');
}

test('a new staff member sets up a phone, then signs in with password and code, by keyboard', async ({
  page,
}) => {
  test.setTimeout(90_000); // A code works once, so the test waits for the next one.
  const email = createStaff();
  await page.goto('/staff/');
  await typePassword(page, email);

  await expect(page.getByRole('heading', { name: 'Set up your phone' })).toBeVisible();
  await page.goto('/staff/beds');
  await expect(page, 'nothing opens before the phone is set up').toHaveURL(/sign-in\/set-up$/);

  const key = (await page.locator('.key strong').textContent()) ?? '';
  await page.getByRole('textbox', { name: 'Code' }).focus();
  await page.keyboard.type('000000');
  await page.keyboard.press('Enter');
  await expect(page.getByText('That code did not work.')).toBeVisible();
  await expect(page.getByRole('textbox', { name: 'Code' })).toBeFocused();
  const used = now();
  await page.keyboard.type(codeFor(key, used));
  await page.keyboard.press('Enter');

  await expect(page.getByRole('heading', { name: 'Save your recovery codes' })).toBeVisible();
  const codes = await page.getByRole('list', { name: 'Recovery codes' }).locator('li').all();
  expect(codes).toHaveLength(10);
  const recovery = (await codes[0]?.textContent()) ?? '';
  await page.getByRole('button', { name: 'Continue' }).focus();
  await page.keyboard.press('Enter');
  await expect(page.getByText('Save the codes first')).toBeVisible();
  await page.getByLabel('I have saved these codes.').focus();
  await page.keyboard.press('Space');
  await page.keyboard.press('Tab');
  await page.keyboard.press('Enter');

  await expect(page).toHaveURL(/\/staff\/beds$/);
  await expect(page.getByText('Browser Test')).toBeVisible();
  await page.getByRole('button', { name: 'Sign out' }).focus();
  await page.keyboard.press('Enter');

  await typePassword(page, email);
  await expect(page.getByRole('heading', { name: 'Enter your code' })).toBeVisible();
  await expect.poll(now, { timeout: 35_000 }).toBeGreaterThan(used);
  await expect(page.getByRole('textbox', { name: 'Code' })).toBeFocused();
  await page.keyboard.type(codeFor(key, now()));
  await page.keyboard.press('Enter');
  await expect(page).toHaveURL(/\/staff\/beds$/);
  await page.getByRole('button', { name: 'Sign out' }).click();

  await typePassword(page, email);
  await page.getByRole('button', { name: 'Use a recovery code' }).click();
  await page.keyboard.type(recovery);
  await page.keyboard.press('Enter');
  await expect(page).toHaveURL(/\/staff\/beds$/);
});

for (const [button, address, menu] of [
  ['Intake worker', '/staff/beds', ['Beds', 'New guest', 'Arrivals']],
  ['Case worker', '/staff/cases/rosa', ['My cases', 'Homes', 'Reminders']],
  ['Kitchen lead', '/staff/kitchen', ['Kitchen', 'Deliveries']],
  [
    'Shelter manager',
    '/staff/tonight',
    ['Tonight', 'Beds', 'Arrivals', 'Kitchen', 'Volunteers', 'Reports', 'Guest’s data'],
  ],
  ['Admin', '/staff/people', ['Reports', 'Staff', 'Shelters', 'Keeping records']],
  ['Auditor', '/staff/audit', ['Audit trail', 'Reports']],
] as const) {
  test(`"Try the demo as ${button}" opens ${address}, by keyboard`, async ({ page }) => {
    await page.goto('/staff/');
    await page.getByRole('button', { name: button }).focus();
    await page.keyboard.press('Enter');
    await page.waitForURL(`**${address}`);
    await expect(page.locator('nav a')).toHaveText([...menu]);
    await page.reload();
    await expect(page.locator('nav a'), 'still signed in').toHaveText([...menu]);
    expect(new URL(page.url()).pathname).toBe(address);
    await page.getByRole('button', { name: 'Sign out' }).click();
    await expect(page).toHaveURL(/\/staff\/sign-in$/);
    await page.goBack();
    await expect(page, 'going back shows nothing').toHaveURL(/\/staff\/sign-in$/);
  });
}
