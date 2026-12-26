import AxeBuilder from '@axe-core/playwright';
import { expect, test } from '@playwright/test';

const WCAG = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'];

test.beforeEach(async ({ page }) => {
  await page.goto('/staff/sign-in');
  await page.waitForSelector('html[data-ready="true"]');
});

for (const [name, width, height] of [
  ['console', 1360, 900],
  ['phone', 390, 844],
  ['small phone', 320, 640],
] as const) {
  test(`has no accessibility violations on a ${name}`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    const { violations } = await new AxeBuilder({ page }).withTags(WCAG).analyze();
    expect(violations).toEqual([]);
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );
    expect(overflow, 'no sideways scrolling').toBe(0);
  });
}

test('works with the keyboard only, in reading order', async ({ page }) => {
  const stops = [
    page.getByRole('button', { name: 'English' }),
    page.getByRole('button', { name: 'العربية' }),
    page.getByRole('button', { name: 'Français' }),
    page.getByLabel('Work email'),
    page.getByLabel('Password'),
    page.getByLabel('This is a shared computer'),
    page.getByRole('button', { name: 'Continue' }),
    page.getByRole('button', { name: 'Intake worker' }),
    page.getByRole('button', { name: 'Case worker' }),
    page.getByRole('button', { name: 'Kitchen lead' }),
    page.getByRole('button', { name: 'Shelter manager' }),
  ];
  for (const stop of stops) {
    await page.keyboard.press('Tab');
    await expect(stop).toBeFocused();
    await expect(stop).toHaveCSS('outline-width', '3px');
    await expect(stop).toHaveCSS('outline-color', 'rgb(224, 138, 0)');
  }
});

test('typing, unticking and pressing Enter never reloads the page or shows the password', async ({
  page,
}) => {
  await page.getByLabel('Work email').focus();
  await page.keyboard.type('name@example.org');
  await page.keyboard.press('Tab');
  await page.keyboard.type('invented');
  await page.keyboard.press('Enter');
  await expect(page.getByText('The email or password is not right.')).toBeVisible();
  await expect(page.getByLabel('Password')).toHaveValue('');
  await page.keyboard.press('Tab');
  await page.keyboard.press('Space');
  await expect(page.getByLabel('Work email')).toHaveValue('name@example.org');
  await expect(page.getByLabel('This is a shared computer')).not.toBeChecked();
  expect(new URL(page.url()).search).toBe('');
});
