import { expect, test } from '@playwright/test';
import {
  DEMO_ACCOUNTS,
  E2E_API_BASE,
  getE2EDemoToken,
  signInAsDemoRole,
} from './fixtures/test-helpers';

test.describe('Notifications Centre & Unread Badge', () => {
  test('unauthenticated user is redirected away from /notifications', async ({ page }) => {
    await page.goto('/notifications');
    await expect(page).toHaveURL(/\/login$/);
  });

  test('citizen sees bell badge, filters unread, marks one read, and marks all read', async ({ page }) => {
    // Ensure isolated E2E citizen starts in English regardless of prior spec order
    const citToken = await getE2EDemoToken(DEMO_ACCOUNTS.citizen);
    await fetch(`${E2E_API_BASE}/me`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${citToken}` },
      body: JSON.stringify({ preferred_language: 'en' }),
    });

    // Earlier tests already generated workflow notifications for citizen inside isolated SQLite
    await signInAsDemoRole(page, 'citizen');
    await expect(page).toHaveURL(/\/citizen$/);

    const bell = page.getByRole('banner').getByRole('link', { name: /Notifications/i });
    await expect(bell).toBeVisible();

    // Clicking the bell navigates to /notifications
    await bell.click();
    await expect(page).toHaveURL(/\/notifications$/);
    await expect(page.getByRole('heading', { name: 'Notifications', exact: true })).toBeVisible();

    // Unread filter works cleanly
    await page.getByRole('button', { name: 'Unread only' }).click();
    await expect(page.getByRole('heading', { name: 'Unread Notifications' })).toBeVisible();

    // Mark first unread notification as read if present
    const firstUnread = page.getByRole('button', { name: /Click to mark as read/i }).first();
    if (await firstUnread.isVisible()) {
      await firstUnread.click();
      await expect(
        page.getByRole('status').filter({ hasText: 'Notification marked as read' })
      ).toBeVisible();
    }

    // Mark All as Read clears remaining unread items if any remain
    const markAll = page.getByRole('button', { name: 'Mark All as Read' });
    if (await markAll.isVisible()) {
      await markAll.click();
      await expect(
        page.getByRole('status').filter({ hasText: 'marked as read' }).first()
      ).toBeVisible();
    }

    // Unread-only view now shows empty state
    await expect(page.getByText('No unread notifications')).toBeVisible();
    await expect(page.getByText('All caught up')).toBeVisible();
  });
});
