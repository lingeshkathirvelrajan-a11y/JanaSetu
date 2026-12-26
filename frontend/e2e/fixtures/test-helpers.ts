import { expect, type Page } from '@playwright/test';

export const E2E_API_BASE = 'http://127.0.0.1:8001/api/v1';

export const DEMO_ACCOUNTS = {
  citizen: 'citizen.demo@janasetu.local',
  operator: 'operator.demo@janasetu.local',
  supervisor: 'supervisor.demo@janasetu.local',
  district: 'district.demo@janasetu.local',
  platform: 'platform.demo@janasetu.local',
} as const;

export const CAT_ROADS_ID = '60000000-0000-0000-0000-000000000001';
export const REGION_WARD_W01_ID = '30000000-0000-0000-0000-000000000007';
export const DEPT_ROADS_ID = '50000000-0000-0000-0000-000000000001';
export const OPERATOR_ID = 'a0000000-0000-0000-0000-000000000002';

/**
 * Valid 1x1 PNG buffer (harmless generated test image, zero external assets).
 */
export function makeTinyPngBuffer(): Buffer {
  return Buffer.from(
    'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==',
    'base64'
  );
}

/**
 * Fetch a local offline demo JWT from the isolated E2E backend (port 8001 only).
 */
export async function getE2EDemoToken(email: string): Promise<string> {
  const res = await fetch(`${E2E_API_BASE}/auth/demo-token`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email }),
  });
  if (!res.ok) {
    throw new Error(`Failed to obtain isolated E2E demo token for ${email}: HTTP ${res.status}`);
  }
  const body = (await res.json()) as { access_token: string };
  return body.access_token;
}

/**
 * Sign into the UI using the simulated demo account panel on `/login`.
 */
export async function signInAsDemoRole(
  page: Page,
  roleCode: 'citizen' | 'dept_operator' | 'dept_supervisor' | 'district_admin' | 'state_admin' | 'platform_admin'
): Promise<void> {
  await page.goto('/login');
  const btn = page.getByRole('button', { name: `Enter as ${roleCode}` });
  await expect(btn).toBeVisible();
  await btn.click();
  await expect(page).not.toHaveURL(/\/login$/);
}

/**
 * Assert no unintended horizontal page overflow at the active viewport width.
 */
export async function expectNoHorizontalOverflow(page: Page, context: string): Promise<void> {
  const metrics = await page.evaluate(() => ({
    scrollWidth: document.documentElement.scrollWidth,
    clientWidth: document.documentElement.clientWidth,
  }));
  expect(
    metrics.scrollWidth,
    `Horizontal overflow on ${context}: scrollWidth=${metrics.scrollWidth} > clientWidth=${metrics.clientWidth}`
  ).toBeLessThanOrEqual(metrics.clientWidth + 1);
}
