import { expect, test } from '@playwright/test';
import { expectNoHorizontalOverflow, signInAsDemoRole } from './fixtures/test-helpers';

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

    const emailInput = page.getByLabel('Email Address', { exact: true });
    const passwordInput = page.getByLabel('Password', { exact: true });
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

  test('demo admin access panel fills credentials, rejects bad password, and logs into admin dashboard', async ({ page }) => {
    await page.goto('/login');
    await expect(page.getByRole('heading', { name: 'Demo Admin Access' })).toBeVisible();
    await expect(page.getByText('admin@janasetu.demo')).toBeVisible();
    await expect(page.getByText('platform_admin', { exact: true }).first()).toBeVisible();
    await expect(page.getByRole('button', { name: 'Copy email' })).toBeVisible();
    await expect(page.getByRole('button', { name: 'Copy password' })).toBeVisible();
    await expectNoHorizontalOverflow(page, '/login (with Demo Admin Access)');

    // Fill demo credentials into Admin Login tab
    await page.getByRole('button', { name: 'Fill Demo Credentials' }).click();
    await expect(page.getByRole('heading', { name: 'Administrator Sign-In' })).toBeVisible();

    const adminEmail = page.locator('#admin-login-email');
    const adminPassword = page.locator('#admin-login-password');
    await expect(adminEmail).toHaveValue('admin@janasetu.demo');
    await expect(adminPassword).not.toHaveValue('');

    // Wrong password must fail safely on /login
    await adminPassword.fill('WrongPassword!999');
    await page.getByRole('button', { name: 'Sign in as Administrator' }).click();
    await expect(page.getByRole('alert')).toContainText('Invalid administrator email or password');
    await expect(page).toHaveURL(/\/login$/);

    // Refill valid demo admin credentials and sign in
    await page.getByRole('button', { name: 'Fill Demo Credentials' }).click();
    await page.getByRole('button', { name: 'Sign in as Administrator' }).click();
    await expect(page).toHaveURL(/\/admin$/);
    await expect(page.getByRole('heading', { name: 'Administration Console' })).toBeVisible();
    await expect(page.getByRole('heading', { name: 'Implemented Oversight Modules' })).toBeVisible();
    await expect(page.getByRole('heading', { name: /Audit Log Viewer/ })).toBeVisible();
    await expect(page.getByRole('heading', { name: /Jurisdiction Routing Rules/ })).toBeVisible();
    await expectNoHorizontalOverflow(page, '/admin');
  });

  test('homepage replaces Live API Status panel with four-stage accountability section', async ({ page }) => {
    await page.goto('/');
    await expect(page.getByText('Live API Status')).toHaveCount(0);
    await expect(page.getByText('Database Configured')).toHaveCount(0);
    await expect(page.getByRole('heading', { name: 'From Citizen Voice to Accountable Action' })).toBeVisible();
    for (const stage of ['REPORT', 'VERIFY', 'RESOLVE', 'TRACK']) {
      await expect(page.getByText(stage, { exact: true })).toBeVisible();
    }
    await expectNoHorizontalOverflow(page, '/ (desktop)');
    await page.setViewportSize({ width: 360, height: 800 });
    await expectNoHorizontalOverflow(page, '/ (mobile)');
  });

  test('citizen demo access displays credentials, logs into citizen dashboard, and enforces RBAC', async ({ page }) => {
    await page.goto('/login');
    await expect(page.getByRole('heading', { name: 'Citizen Demo Access' })).toBeVisible();
    await expect(page.getByText('Citizen Demo', { exact: true })).toBeVisible();
    await expect(page.getByText('citizen@janasetu.demo')).toBeVisible();
    await expect(page.getByRole('button', { name: 'Copy citizen email' })).toBeVisible();
    await expect(page.getByRole('button', { name: 'Copy citizen password' })).toBeVisible();

    // Password toggle works cleanly
    await page.getByRole('button', { name: 'Hide citizen password' }).click();
    await expect(page.getByRole('button', { name: 'Show citizen password' })).toBeVisible();
    await page.getByRole('button', { name: 'Show citizen password' }).click();

    await page.getByRole('button', { name: 'Sign in as Demo Citizen' }).click();
    await expect(page).toHaveURL(/\/citizen$/);
    await expect(page.getByRole('heading', { name: 'Citizen Dashboard' })).toBeVisible();

    // Citizen cannot access Admin or Gov dashboards
    for (const restricted of ['/admin', '/gov', '/gov/ai']) {
      await page.goto(restricted);
      await expect(page.getByRole('heading', { name: 'Access Restricted' })).toBeVisible();
    }
  });
});
