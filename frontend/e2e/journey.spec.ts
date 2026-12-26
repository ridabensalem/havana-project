import { expect, test } from '@playwright/test';

/** Phase 1 in one go: an invented guest from the door to a home of their own. */
test('a guest is registered, checked in, checked out, and the bed is free again', async ({
  page,
}) => {
  await page.request.post('/api/v1/demo/reset');
  await page.goto('/staff/');
  await page.getByRole('button', { name: 'Intake worker' }).click();
  await page.getByRole('link', { name: 'New guest' }).click();

  await page.getByLabel('Nickname').fill('Quill');
  await page.getByRole('button', { name: 'Men', exact: true }).click();
  await page.getByRole('checkbox', { name: 'Bed and stay dates' }).check();
  await page.getByRole('button', { name: 'Save and hold Bed 1-07' }).click();
  await expect(page.getByText(/^Quill is registered\. Bed 1-07 is held until/)).toBeVisible();

  await expect(page.getByRole('heading', { name: 'Check in Quill' })).toBeVisible();
  for (const step of await page.getByRole('checkbox').all()) await step.check();
  await expect(page.getByText('5 of 5 done')).toBeVisible();
  await page.getByRole('button', { name: 'Check in Quill' }).click();
  await expect(page.getByText('Quill is checked in to bed 1-07.')).toBeVisible();

  await page.getByRole('link', { name: 'See the bed board' }).click();
  await page.getByRole('button', { name: '1-07 Quill', exact: true }).click();
  await page.getByRole('link', { name: 'Go to check out' }).click();
  await expect(page.getByRole('heading', { name: 'Check out Quill' })).toBeVisible();
  for (const step of await page.getByRole('checkbox').all()) await step.check();
  await expect(page.getByText('4 of 4 done')).toBeVisible();
  await page.getByLabel('Where are they going?').selectOption('A home of their own');
  await page.getByRole('button', { name: 'Check out Quill' }).click();
  await expect(page.getByText('Quill has left. Bed 1-07 needs cleaning.')).toBeVisible();

  await page.getByRole('link', { name: 'See the bed board' }).click();
  await page.getByRole('button', { name: '1-07 Cleaning' }).click();
  await page.getByRole('button', { name: 'Mark as ready' }).click();
  await expect(page.getByRole('button', { name: '1-07 Free' })).toBeVisible();
});
