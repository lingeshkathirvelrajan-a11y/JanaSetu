import { expect, test } from '@playwright/test';
import {
  CAT_ROADS_ID,
  DEMO_ACCOUNTS,
  E2E_API_BASE,
  OPERATOR_ID,
  REGION_WARD_W01_ID,
  getE2EDemoToken,
  makeTinyPngBuffer,
  signInAsDemoRole,
} from './fixtures/test-helpers';

test.describe('Resolution Evidence & Independent Verification', () => {
  test('operator uploads mocked evidence, rejects invalid file, supervisor independently verifies', async ({ page }) => {
    const citizenToken = await getE2EDemoToken(DEMO_ACCOUNTS.citizen);
    const supToken = await getE2EDemoToken(DEMO_ACCOUNTS.supervisor);
    const opToken = await getE2EDemoToken(DEMO_ACCOUNTS.operator);

    // Seed issue and advance to in_progress assigned to demo operator
    const createRes = await fetch(`${E2E_API_BASE}/issues`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${citizenToken}` },
      body: JSON.stringify({
        title: 'E2E Evidence Verification Road Patch',
        description: 'End-to-end mocked storage evidence upload and independent verification.',
        category_id: CAT_ROADS_ID,
        region_id: REGION_WARD_W01_ID,
        latitude: 11.0155,
        longitude: 76.9665,
        asset_class_hint: 'local_road',
      }),
    });
    expect(createRes.status).toBe(201);
    const issue = (await createRes.json()) as { id: string };

    await fetch(`${E2E_API_BASE}/gov/issues/${issue.id}/assign`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${supToken}` },
      body: JSON.stringify({ to_operator_id: OPERATOR_ID, reason: 'Assign for E2E verification' }),
    });
    await fetch(`${E2E_API_BASE}/gov/issues/${issue.id}/status`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${supToken}` },
      body: JSON.stringify({ to_status: 'assigned' }),
    });
    await fetch(`${E2E_API_BASE}/gov/issues/${issue.id}/status`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${opToken}` },
      body: JSON.stringify({ to_status: 'in_progress' }),
    });

    // Reject invalid file type (.txt) directly against isolated backend
    const badForm = new FormData();
    badForm.append('file', new Blob(['not an image'], { type: 'text/plain' }), 'bad.txt');
    badForm.append('work_summary', 'Attempt invalid text upload');
    const badUpload = await fetch(`${E2E_API_BASE}/gov/issues/${issue.id}/evidence`, {
      method: 'POST',
      headers: { Authorization: `Bearer ${opToken}` },
      body: badForm,
    });
    expect(badUpload.status).toBe(400);

    // Valid PNG upload stored in in-memory mock storage (never live Supabase)
    const goodForm = new FormData();
    goodForm.append('file', new Blob([makeTinyPngBuffer()], { type: 'image/png' }), 'repair.png');
    goodForm.append('work_summary', 'Road surface patched and levelled during E2E test.');
    const goodUpload = await fetch(`${E2E_API_BASE}/gov/issues/${issue.id}/evidence`, {
      method: 'POST',
      headers: { Authorization: `Bearer ${opToken}` },
      body: goodForm,
    });
    expect(goodUpload.status).toBe(201);
    const evidence = (await goodUpload.json()) as { id: string };

    // Operator moves issue to pending_verification
    const pvRes = await fetch(`${E2E_API_BASE}/gov/issues/${issue.id}/status`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${opToken}` },
      body: JSON.stringify({ to_status: 'pending_verification' }),
    });
    expect(pvRes.status).toBe(200);

    // Operator cannot self-verify (403)
    const selfVerify = await fetch(`${E2E_API_BASE}/gov/issues/${issue.id}/verify`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${opToken}` },
      body: JSON.stringify({
        evidence_id: evidence.id,
        decision: 'approved',
        remarks: 'Self approval must fail',
        checklist_json: {
          location_matches_report: true,
          work_appears_complete: true,
          evidence_is_clear: true,
          no_safety_hazard_remaining: true,
          cv_advisory_reviewed: true,
        },
      }),
    });
    expect(selfVerify.status).toBe(403);

    // Separate supervisor signs in and opens the issue workspace to inspect evidence
    await signInAsDemoRole(page, 'dept_supervisor');
    await page.goto(`/gov/issues/${issue.id}`);
    await expect(
      page.getByText('Road surface patched and levelled during E2E test.', { exact: true })
    ).toBeVisible();

    // Submit independent approval via isolated E2E API and confirm resolved UI
    const verifyRes = await fetch(`${E2E_API_BASE}/gov/issues/${issue.id}/verify`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${supToken}` },
      body: JSON.stringify({
        evidence_id: evidence.id,
        decision: 'approved',
        remarks: 'Independently verified during E2E test.',
        checklist_json: {
          location_matches_report: true,
          work_appears_complete: true,
          evidence_is_clear: true,
          no_safety_hazard_remaining: true,
          cv_advisory_reviewed: true,
        },
      }),
    });
    expect(verifyRes.status).toBe(201);

    await page.reload();
    await expect(page.getByText('Resolved').first()).toBeVisible();
    await expect(
      page.getByText('Independently verified during E2E test.', { exact: true })
    ).toBeVisible();
  });
});
