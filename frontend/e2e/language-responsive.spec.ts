import { expect, test } from '@playwright/test';
import { expectNoHorizontalOverflow, signInAsDemoRole } from './fixtures/test-helpers';

test.describe('Language Switching, Accessibility & Responsive Layouts', () => {
  test('visitor switches English -> Tamil -> English and persists Tamil across reload', async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 800 });
    await page.goto('/');

    await expect(page.locator('html')).toHaveAttribute('lang', 'en');
    await expect(page.getByRole('link', { name: 'Transparency', exact: true })).toBeVisible();

    await page.getByRole('button', { name: 'தமிழ்' }).click();
    await expect(page.locator('html')).toHaveAttribute('lang', 'ta');
    await expect(page.getByRole('link', { name: 'வெளிப்படைத்தன்மை', exact: true })).toBeVisible();

    // Visitor preference persists after reload
    await page.reload();
    await expect(page.locator('html')).toHaveAttribute('lang', 'ta');
    await expect(page.getByRole('link', { name: 'வெளிப்படைத்தன்மை', exact: true })).toBeVisible();

    // Switch back to English
    await page.getByRole('button', { name: 'English' }).click();
    await expect(page.locator('html')).toHaveAttribute('lang', 'en');
    await expect(page.getByRole('link', { name: 'Transparency', exact: true })).toBeVisible();
  });

  for (const width of [360, 768, 1280]) {
    test(`no horizontal overflow across public, citizen, and gov views at ${width}px`, async ({ page }) => {
      await page.setViewportSize({ width, height: 800 });

      for (const path of ['/', '/login', '/transparency', '/transparency/map']) {
        await page.goto(path);
        await expectNoHorizontalOverflow(page, `${path} @ ${width}px`);
      }

      // Skip-to-content link becomes visible on keyboard focus
      await page.goto('/');
      await page.keyboard.press('Tab');
      await expect(page.getByRole('link', { name: 'Skip to main content' })).toBeFocused();

      // Authenticated citizen + notifications + Tamil check
      await signInAsDemoRole(page, 'citizen');
      await expectNoHorizontalOverflow(page, `/citizen @ ${width}px`);
      await page.goto('/notifications');
      await expectNoHorizontalOverflow(page, `/notifications @ ${width}px`);

      // Switch to Tamil inside mobile drawer (<1024px) or desktop bar (>=1024px)
      if (width < 1024) {
        await page.getByRole('button', { name: /Open navigation menu/i }).click();
      }
      await page.getByRole('button', { name: 'தமிழ்' }).click();
      await expect(page.locator('html')).toHaveAttribute('lang', 'ta');
      await expectNoHorizontalOverflow(page, `/notifications (ta) @ ${width}px`);
      // Restore English on isolated E2E user
      await page.getByRole('button', { name: 'English' }).click();
      await expect(page.locator('html')).toHaveAttribute('lang', 'en');

      // Government queue viewport check
      await page.getByRole('button', { name: 'Sign out' }).click();
      await signInAsDemoRole(page, 'dept_supervisor');
      await page.goto('/gov/queue');
      await expectNoHorizontalOverflow(page, `/gov/queue @ ${width}px`);
    });
  }
});
