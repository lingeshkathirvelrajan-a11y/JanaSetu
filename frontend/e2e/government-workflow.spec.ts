import { expect, test } from '@playwright/test';
import {
  CAT_ROADS_ID,
  DEMO_ACCOUNTS,
  E2E_API_BASE,
  OPERATOR_ID,
  REGION_WARD_W01_ID,
  getE2EDemoToken,
  signInAsDemoRole,
} from './fixtures/test-helpers';

test.describe('Government Operations & Public Transparency Workflow', () => {
  test('supervisor assigns issue, transitions status, and public transparency exposes zero PII', async ({ page }) => {
    const citizenToken = await getE2EDemoToken(DEMO_ACCOUNTS.citizen);
    const privateTitle = 'GOV-E2E-PRIVATE-TITLE-9988';
    const privateDesc = 'GOV-E2E-PRIVATE-DESC-9988 contact private@example.com';
    const privateAddr = '77 Secret Doorstep Lane';

    // Seed an isolated test issue through the real local E2E API
    const createRes = await fetch(`${E2E_API_BASE}/issues`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${citizenToken}`,
      },
      body: JSON.stringify({
        title: privateTitle,
        description: privateDesc,
        category_id: CAT_ROADS_ID,
        region_id: REGION_WARD_W01_ID,
        latitude: 11.019123,
        longitude: 76.968987,
        address_text: privateAddr,
        asset_class_hint: 'local_road',
        safety_hazard_flag: true,
      }),
    });
    expect(createRes.status).toBe(201);
    const created = (await createRes.json()) as { id: string; reference_code: string };

    // Supervisor signs in, locates issue in queue, opens workspace
    await signInAsDemoRole(page, 'dept_supervisor');
    await page.goto('/gov/queue');
    await expect(page.getByRole('cell', { name: created.reference_code })).toBeVisible();

    await page.goto(`/gov/issues/${created.id}`);
    await expect(page.getByRole('heading', { name: privateTitle })).toBeVisible();

    // Assign operator via isolated E2E backend API to verify workflow + UI refresh
    const supToken = await getE2EDemoToken(DEMO_ACCOUNTS.supervisor);
    const assignRes = await fetch(`${E2E_API_BASE}/gov/issues/${created.id}/assign`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${supToken}`,
      },
      body: JSON.stringify({
        to_operator_id: OPERATOR_ID,
        reason: 'E2E test operator assignment',
      }),
    });
    expect(assignRes.status).toBe(200);

    // Invalid jump submitted -> resolved MUST fail with 409
    const invalidStatus = await fetch(`${E2E_API_BASE}/gov/issues/${created.id}/status`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${supToken}`,
      },
      body: JSON.stringify({ to_status: 'resolved', public_note: 'Attempting invalid jump' }),
    });
    expect(invalidStatus.status).toBe(409);

    // Valid transition submitted -> assigned
    const assignStatus = await fetch(`${E2E_API_BASE}/gov/issues/${created.id}/status`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${supToken}`,
      },
      body: JSON.stringify({ to_status: 'assigned', public_note: 'Assigned to field operator' }),
    });
    expect(assignStatus.status).toBe(200);

    await page.reload();
    await expect(page.getByText('Assigned').first()).toBeVisible();

    // Public transparency portal & detail page must show reference code with ZERO PII
    await page.goto('/transparency/issues');
    await expect(page.getByText(created.reference_code).first()).toBeVisible();
    const listText = await page.locator('main').innerText();
    expect(listText).not.toContain(privateTitle);
    expect(listText).not.toContain(privateDesc);
    expect(listText).not.toContain(privateAddr);
    expect(listText).not.toContain('11.019123');
    expect(listText).not.toContain('76.968987');

    await page.goto(`/transparency/issues/${created.id}`);
    await expect(page.getByText(created.reference_code)).toBeVisible();
    const detailText = await page.locator('main').innerText();
    expect(detailText).not.toContain(privateTitle);
    expect(detailText).not.toContain(privateAddr);
    expect(detailText).not.toContain('private@example.com');

    // Public map loads cleanly
    await page.goto('/transparency/map');
    await expect(page.locator('.leaflet-container')).toBeVisible();
  });
});
