import { expect, test } from '@playwright/test';
import { signInAsDemoRole } from './fixtures/test-helpers';

test.describe('Citizen Issue Reporting & Tracking', () => {
  test('citizen validates required fields, submits report, sees it in My Reports & detail page', async ({ page }) => {
    await signInAsDemoRole(page, 'citizen');
    await page.goto('/citizen/report');

    await expect(page.getByRole('heading', { name: 'Report a Civic Issue' })).toBeVisible();

    // Trigger client-side validation with empty form
    await page.getByRole('button', { name: 'Submit Report' }).click();
    await expect(page.locator('#issue-title-error')).toBeVisible();
    await expect(page.locator('#issue-desc-error')).toBeVisible();
    await expect(page.locator('#issue-category-error')).toBeVisible();
    await expect(page.locator('#issue-region-error')).toBeVisible();

    const uniqueTitle = 'E2E Pothole on Cross Cut Road';
    await page.getByLabel(/Issue Title/i).fill(uniqueTitle);
    await page
      .getByLabel(/Detailed Description/i)
      .fill('Playwright E2E test report verifying safe local submission, routing, and tracking.');

    // Select Roads category & Ward W01 region
    await page.locator('#issue-category').selectOption({ index: 1 });
    const wardOption = await page
      .locator('#issue-region option')
      .filter({ hasText: 'Gandhipuram' })
      .first()
      .getAttribute('value');
    expect(wardOption).toBeTruthy();
    await page.locator('#issue-region').selectOption(wardOption!);

    await page.locator('#asset-class-hint').selectOption('local_road');
    await page.locator('#manual-lat').fill('11.016842');
    await page.locator('#manual-lng').fill('76.967418');

    await page.getByRole('button', { name: 'Submit Report' }).click();

    // Success confirmation with generated JS-CBE reference code
    await expect(page.getByText(/JS-CBE-\d{4}-\d{6}/)).toBeVisible();

    // Return to dashboard and verify it appears in My Reports
    await page.getByRole('button', { name: 'Go to Citizen Dashboard' }).click();
    await expect(page).toHaveURL(/\/citizen$/);
    await expect(page.getByText(uniqueTitle).first()).toBeVisible();

    // Open detail page and confirm safe description & status render
    await page.getByRole('link', { name: /View Details/i }).first().click();
    await expect(page).toHaveURL(/\/citizen\/issues\//);
    await expect(page.getByRole('heading', { name: uniqueTitle })).toBeVisible();
    await expect(page.getByRole('heading', { name: 'Status Timeline' })).toBeVisible();
  });
});
