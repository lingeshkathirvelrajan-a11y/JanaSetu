import { expect, test } from '@playwright/test';
import { signInAsDemoRole } from './fixtures/test-helpers';

test.describe('Authentication & Route Protection', () => {
  test('unauthenticated users are redirected from protected routes to login', async ({ page }) => {
    for (const protectedPath of ['/citizen', '/citizen/report', '/gov', '/gov/queue', '/admin', '/notifications']) {
      await page.goto(protectedPath);
      await expect(page).toHaveURL(/\/login$/);
    }
  });

  test('login page renders required fields and shows safe error when Supabase is disconnected', async ({ page }) => {
    await page.goto('/login');
    await expect(page.getByRole('heading', { name: 'Sign in to JanaSetu' })).toBeVisible();

    const emailInput = page.getByLabel('Email Address');
    const passwordInput = page.getByLabel('Password');
    await expect(emailInput).toHaveAttribute('required', '');
    await expect(passwordInput).toHaveAttribute('required', '');

    await emailInput.fill('invalid@example.com');
    await passwordInput.fill('wrongpassword');
    await page.getByRole('button', { name: 'Sign in with Supabase Auth' }).click();

    await expect(page.getByRole('alert')).toContainText('Supabase Auth is not configured');
  });

  test('citizen can sign in, see role-scoped view, and sign out cleanly', async ({ page }) => {
    await signInAsDemoRole(page, 'citizen');
    await expect(page).toHaveURL(/\/citizen$/);
    await expect(page.getByRole('heading', { name: 'Citizen Dashboard' })).toBeVisible();

    // Citizen navigating directly to /admin sees restricted message
    await page.goto('/admin');
    await expect(page.getByRole('heading', { name: 'Access Restricted' })).toBeVisible();

    // Sign out clears session and restores redirect guard
    await page.getByRole('button', { name: 'Sign out' }).click();
    await expect(page).toHaveURL(/\/$/);
    await page.goto('/citizen');
    await expect(page).toHaveURL(/\/login$/);
  });
});
