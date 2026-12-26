import { expect, test, type Page } from '@playwright/test';
import {
  CAT_ROADS_ID,
  DEPT_ROADS_ID,
  REGION_WARD_W01_ID,
  expectNoHorizontalOverflow,
  signInAsDemoRole,
} from './fixtures/test-helpers';

const ANALYZE_URL = '**/api/v1/ai/complaints/analyze';
const SUBMIT_ISSUE_URL = '**/api/v1/issues';

function makeLlmAnalysisResponse(overrides: Record<string, unknown> = {}) {
  return {
    summary: 'Deep pothole near Gandhipuram bus stop causing two-wheeler skid hazards.',
    recommended_category: {
      category_id: CAT_ROADS_ID,
      category_code: 'roads_potholes',
      category_name: 'Roads & Potholes',
      category_name_ta: 'சாலைகள் & பள்ளங்கள்',
      base_severity: 3,
      confidence: 0.91,
      reason: 'Description specifically reports a deep road pothole affecting commuters.',
    },
    recommended_asset_class: {
      asset_class_hint: 'local_road',
      confidence: 0.84,
      reason: 'Residential municipal street cue indicates local road maintenance.',
      is_routing_hint: true,
    },
    severity_assessment: {
      suggested_safety_hazard_flag: true,
      base_severity: 3,
      reason: 'Two-wheeler skid hazard represents a non-emergency road safety risk.',
    },
    priority_recommendation: {
      formula_version: 'v2',
      priority_level: 'high',
      priority_score: 70,
      breakdown: {
        formula_version: 'v2',
        base_severity: 3,
        severity_points: 45,
        safety_hazard_flag: true,
        safety_hazard_points: 25,
        linked_duplicate_count: 0,
        duplicate_points: 0,
        age_days: 0,
        age_points: 0,
        raw_total: 70,
        total_score: 70,
      },
      reason: 'Computed deterministically by JanaSetu priority formula v2.',
    },
    department_recommendation: {
      evaluated: true,
      match_type: 'exact_asset',
      department_id: DEPT_ROADS_ID,
      department_name: 'Coimbatore Corporation Roads Wing',
      matched_region_id: REGION_WARD_W01_ID,
      matched_region_name: 'Ward W01 — Gandhipuram',
      routing_rule_id: '70000000-0000-0000-0000-000000000001',
      routing_explanation: 'Exact asset-class match routes local_road issues in Ward W01 to Roads Wing.',
      note: null,
    },
    missing_information: [
      {
        field: 'issue_duration',
        label: 'Issue duration',
        prompt: 'Mention how long the pothole has existed (optional).',
        is_optional: true,
      },
      {
        field: 'evidence_photo',
        label: 'Evidence photo',
        prompt: 'Attaching a clear photo helps verification (optional).',
        is_optional: true,
      },
    ],
    duplicate_warning: {
      evaluated: true,
      duplicate_count: 1,
      related_count: 1,
      candidates: [
        {
          issue_id: '90000000-0000-0000-0000-000000000101',
          reference_code: 'JS-CBE-2026-000101',
          title: 'Road crater near Cross Cut junction',
          status: 'under_review',
          category_code: 'roads_potholes',
          category_name: 'Roads & Potholes',
          public_lat: 11.017,
          public_lng: 76.967,
          distance_meters: 42.4,
          similarity_score: 0.78,
          relation_type: 'duplicate_of',
          submitted_at: '2026-12-20T09:00:00Z',
        },
        {
          issue_id: '90000000-0000-0000-0000-000000000102',
          reference_code: 'JS-CBE-2026-000102',
          title: 'Minor surface cracks on adjacent lane',
          status: 'submitted',
          category_code: 'roads_potholes',
          category_name: 'Roads & Potholes',
          public_lat: 11.0172,
          public_lng: 76.9675,
          distance_meters: 118.2,
          similarity_score: 0.51,
          relation_type: 'related_to',
          submitted_at: '2026-12-21T10:30:00Z',
        },
      ],
      note: 'Advisory read-only similarity check only. Never exposes reporter identity, exact coordinates, or private addresses.',
    },
    language: 'en',
    is_advisory: true,
    read_only: true,
    source_mode: 'llm',
    fallback_reason: null,
    model: 'gemini-3.5-flash-lite',
    disclaimer:
      'Advisory analysis only. Please review, accept, or edit every recommendation before submitting your complaint.',
    ...overrides,
  };
}

function makeFallbackAnalysisResponse(language: 'en' | 'ta' = 'en') {
  const isTa = language === 'ta';
  return makeLlmAnalysisResponse({
    summary: isTa
      ? 'விதி அடிப்படையிலான சுருக்கம்: காந்திபுரம் பேருந்து நிறுத்தம் அருகே சாலைப் பள்ளம்.'
      : 'Rule-based summary: Deep pothole near Gandhipuram bus stop.',
    source_mode: 'rule_based_fallback',
    fallback_reason: 'AI_NOT_CONFIGURED',
    model: null,
    language,
    disclaimer: isTa
      ? 'வழிகாட்டுதல் பகுப்பாய்வு மட்டுமே. தானாக எதுவும் சமர்ப்பிக்கப்படாது.'
      : 'Advisory analysis only. Nothing is submitted or modified automatically.',
  });
}

async function openReportPageAsCitizen(page: Page) {
  await signInAsDemoRole(page, 'citizen');
  await page.goto('/citizen/report');
  await expect(page.getByRole('heading', { name: 'Report a Civic Issue' })).toBeVisible();
}

async function fillDraftComplaint(page: Page) {
  await page.locator('#issue-title').fill('Deep pothole near Gandhipuram bus stop');
  await page
    .locator('#issue-desc')
    .fill('Large deep pothole on the main residential street causing two-wheeler skid hazards every morning.');
  const wardOption = await page
    .locator('#issue-region option')
    .filter({ hasText: 'Gandhipuram' })
    .first()
    .getAttribute('value');
  expect(wardOption).toBeTruthy();
  await page.locator('#issue-region').selectOption(wardOption!);
  await page.locator('#manual-lat').fill('11.016842');
  await page.locator('#manual-lng').fill('76.967418');
  await page.locator('#address-text').fill('42 Private House Street');
  await page.locator('#landmark-text').fill('Opposite Gandhipuram bus stand');
}

function analyzerSection(page: Page) {
  return page.locator('section[aria-label="AI Complaint Analyzer"]');
}

test.describe('Module 16 — AI Complaint Analyzer', () => {
  test('A & B: renders panel, sends expected payload, and displays full AI-assisted analysis', async ({ page }) => {
    let capturedBody: Record<string, unknown> | null = null;
    let analyzeCalls = 0;
    let submitCalls = 0;

    await page.route(ANALYZE_URL, async (route) => {
      analyzeCalls += 1;
      capturedBody = route.request().postDataJSON() as Record<string, unknown>;
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(makeLlmAnalysisResponse()),
      });
    });
    await page.route(SUBMIT_ISSUE_URL, async (route) => {
      submitCalls += 1;
      await route.continue();
    });

    await openReportPageAsCitizen(page);
    const panel = analyzerSection(page);

    // A. Panel rendering & existing form fields intact
    await expect(panel).toBeVisible();
    await expect(panel.getByText('Advisory', { exact: true })).toBeVisible();
    await expect(panel.getByText('Read-Only', { exact: true })).toBeVisible();
    await expect(
      panel.getByText('AI suggestions are advisory only and never automatically submit or override your complaint.')
    ).toBeVisible();
    const analyzeBtn = panel.getByRole('button', { name: 'Analyze Complaint' });
    await expect(analyzeBtn).toBeVisible();
    await expect(analyzeBtn).toBeDisabled();
    await expect(page.locator('#issue-title')).toBeVisible();
    await expect(page.locator('#issue-desc')).toBeVisible();
    await expect(page.locator('#issue-category')).toBeVisible();
    await expect(page.locator('#issue-region')).toBeVisible();

    // B. Enter valid complaint and click Analyze
    await fillDraftComplaint(page);
    await expect(analyzeBtn).toBeEnabled();
    await analyzeBtn.click();

    await expect(panel.getByText('AI-Assisted Analysis')).toBeVisible();
    expect(analyzeCalls).toBe(1);
    expect(submitCalls).toBe(0);

    // Request payload verification (language, form values, no private address/auth/reporter fields)
    expect(capturedBody).not.toBeNull();
    expect(capturedBody?.language).toBe('en');
    expect(capturedBody?.title).toBe('Deep pothole near Gandhipuram bus stop');
    expect(capturedBody?.region_id).toBe(REGION_WARD_W01_ID);
    expect(capturedBody?.latitude).toBe(11.016842);
    expect(capturedBody?.longitude).toBe(76.967418);
    expect(capturedBody?.landmark_text).toBe('Opposite Gandhipuram bus stand');
    expect(capturedBody?.has_photo).toBe(false);
    expect(capturedBody?.selected_asset_class_hint).toBe('unknown');
    expect(capturedBody?.selected_safety_hazard_flag).toBe(false);
    expect(capturedBody).not.toHaveProperty('address_text');
    expect(capturedBody).not.toHaveProperty('reporter_id');
    expect(capturedBody).not.toHaveProperty('user_id');
    expect(capturedBody).not.toHaveProperty('email');
    expect(capturedBody).not.toHaveProperty('access_token');
    expect(capturedBody).not.toHaveProperty('authorization');

    // Verify all 9 sections rendered
    await expect(panel.getByText('Deep pothole near Gandhipuram bus stop causing two-wheeler skid hazards.')).toBeVisible();
    await expect(panel.getByText('Roads & Potholes')).toBeVisible();
    await expect(panel.getByText('Confidence: 91%')).toBeVisible();
    await expect(panel.getByText('Local Street / Municipal Road')).toBeVisible();
    await expect(panel.getByText('Safety hazard flag recommended')).toBeVisible();
    await expect(panel.getByText('Category base severity: 3/4')).toBeVisible();
    await expect(panel.getByText('High', { exact: true })).toBeVisible();
    await expect(panel.getByText('Score 70/100')).toBeVisible();
    await expect(panel.getByText('Formula v2', { exact: true })).toBeVisible();
    await expect(panel.getByText('Coimbatore Corporation Roads Wing')).toBeVisible();
    await expect(panel.getByText('Issue duration')).toBeVisible();
    await expect(panel.getByText('Evidence photo')).toBeVisible();
    await expect(panel.getByText('Optional', { exact: true }).first()).toBeVisible();
    await expect(panel.getByText('1 likely duplicate(s) · 1 related nearby')).toBeVisible();
    await expect(panel.getByText('JS-CBE-2026-000101')).toBeVisible();
    await expect(panel.getByText('42 m away · Similarity 78%')).toBeVisible();
    await expect(panel.getByText('JS-CBE-2026-000102')).toBeVisible();
    await expect(panel.getByText(/Generated with model gemini-3.5-flash-lite/)).toBeVisible();
    await expect(panel.getByText('Analysis Source & Status')).toBeVisible();
  });

  test('C: rule-based fallback displays honest fallback badge and reason without claiming AI succeeded', async ({ page }) => {
    await page.route(ANALYZE_URL, async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(makeFallbackAnalysisResponse('en')),
      });
    });

    await openReportPageAsCitizen(page);
    await fillDraftComplaint(page);

    const panel = analyzerSection(page);
    await panel.getByRole('button', { name: 'Analyze Complaint' }).click();

    await expect(panel.getByText('Rule-Based Fallback')).toBeVisible();
    await expect(panel.getByText('AI-Assisted Analysis')).toHaveCount(0);
    await expect(
      panel.getByText('Live AI was unavailable (AI_NOT_CONFIGURED); deterministic JanaSetu rules were used instead.')
    ).toBeVisible();
    await expect(panel.getByText(/Generated with model/)).toHaveCount(0);
  });

  test('D: individual apply, Accept All, Dismiss, and Re-analyze preserve user-authored fields', async ({ page }) => {
    let callCount = 0;
    await page.route(ANALYZE_URL, async (route) => {
      callCount += 1;
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(
          makeLlmAnalysisResponse({
            summary:
              callCount === 1
                ? 'Initial analysis summary.'
                : 'Updated analysis summary after citizen edit.',
          })
        ),
      });
    });

    await openReportPageAsCitizen(page);
    await fillDraftComplaint(page);

    const panel = analyzerSection(page);
    const originalTitle = await page.locator('#issue-title').inputValue();
    const originalDesc = await page.locator('#issue-desc').inputValue();
    const originalLat = await page.locator('#manual-lat').inputValue();
    const originalLng = await page.locator('#manual-lng').inputValue();
    const originalLandmark = await page.locator('#landmark-text').inputValue();
    const originalAddress = await page.locator('#address-text').inputValue();

    // Start with unrelated/empty fields
    await expect(page.locator('#issue-category')).toHaveValue('');
    await expect(page.locator('#asset-class-hint')).toHaveValue('unknown');
    const safetyCheckbox = page.locator('input[type="checkbox"]');
    await expect(safetyCheckbox).not.toBeChecked();

    await panel.getByRole('button', { name: 'Analyze Complaint' }).click();
    await expect(panel.getByText('Initial analysis summary.')).toBeVisible();

    // 19. Apply Category updates ONLY category
    await panel.getByRole('button', { name: 'Apply Category' }).click();
    await expect(page.locator('#issue-category')).toHaveValue(CAT_ROADS_ID);
    await expect(page.locator('#asset-class-hint')).toHaveValue('unknown');
    await expect(safetyCheckbox).not.toBeChecked();
    await expect(panel.getByRole('status')).toContainText('Updated the selected form field');

    // 20. Apply Asset Class updates ONLY asset hint
    await panel.getByRole('button', { name: 'Apply Asset Hint' }).click();
    await expect(page.locator('#asset-class-hint')).toHaveValue('local_road');
    await expect(safetyCheckbox).not.toBeChecked();

    // 21. Apply Safety Flag updates ONLY safety checkbox
    await panel.getByRole('button', { name: 'Apply Safety Flag' }).click();
    await expect(safetyCheckbox).toBeChecked();

    // Reset the three fields, then verify 22 & 23 Accept All Suggestions
    await page.locator('#issue-category').selectOption('');
    await page.locator('#asset-class-hint').selectOption('unknown');
    await safetyCheckbox.uncheck();

    await panel.getByRole('button', { name: 'Accept All Suggestions' }).click();
    await expect(page.locator('#issue-category')).toHaveValue(CAT_ROADS_ID);
    await expect(page.locator('#asset-class-hint')).toHaveValue('local_road');
    await expect(safetyCheckbox).toBeChecked();
    await expect(panel.getByRole('status')).toContainText(
      'Applied recommended category, asset hint, and safety-hazard flag.'
    );

    // User-authored fields untouched
    expect(await page.locator('#issue-title').inputValue()).toBe(originalTitle);
    expect(await page.locator('#issue-desc').inputValue()).toBe(originalDesc);
    expect(await page.locator('#manual-lat').inputValue()).toBe(originalLat);
    expect(await page.locator('#manual-lng').inputValue()).toBe(originalLng);
    expect(await page.locator('#landmark-text').inputValue()).toBe(originalLandmark);
    expect(await page.locator('#address-text').inputValue()).toBe(originalAddress);

    // 25. Re-analysis works after editing description
    await page.locator('#issue-desc').fill(`${originalDesc} Updated after rain yesterday.`);
    await panel.getByRole('button', { name: 'Re-analyze' }).click();
    await expect(panel.getByText('Updated analysis summary after citizen edit.')).toBeVisible();
    expect(callCount).toBe(2);

    // 24. Dismiss Analysis preserves existing form values
    await panel.getByRole('button', { name: 'Dismiss Analysis' }).click();
    await expect(panel.getByText('Updated analysis summary after citizen edit.')).toHaveCount(0);
    await expect(page.locator('#issue-category')).toHaveValue(CAT_ROADS_ID);
    await expect(page.locator('#asset-class-hint')).toHaveValue('local_road');
    await expect(safetyCheckbox).toBeChecked();
  });

  test('E1: handles HTTP 401, 403, 422, 429, 500, network failure, and Retry cleanly', async ({ page }) => {
    let scenario: '401' | '403' | '422' | '429' | '500' | 'network' | 'ok' = '401';

    await page.route(ANALYZE_URL, async (route) => {
      if (scenario === 'network') {
        await route.abort('failed');
        return;
      }
      if (scenario === 'ok') {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify(makeLlmAnalysisResponse()),
        });
        return;
      }
      const statusMap = {
        '401': { code: 'UNAUTHORIZED', message: 'raw auth token error' },
        '403': { code: 'FORBIDDEN', message: 'missing issue:create' },
        '422': { code: 'VALIDATION_ERROR', message: 'validation detail' },
        '429': { code: 'RATE_LIMITED', message: 'too many requests', details: { retry_after_seconds: 42 } },
        '500': { code: 'INTERNAL_ERROR', message: 'SECRET_STACK_TRACE_LEAK' },
      } as const;
      const err = statusMap[scenario];
      await route.fulfill({
        status: Number(scenario),
        contentType: 'application/json',
        body: JSON.stringify({ error: err }),
      });
    });

    await openReportPageAsCitizen(page);
    await fillDraftComplaint(page);
    const panel = analyzerSection(page);

    // 401
    await panel.getByRole('button', { name: 'Analyze Complaint' }).click();
    await expect(panel.getByRole('alert')).toContainText('Your session is missing or expired.');

    // 403
    scenario = '403';
    await panel.getByRole('button', { name: 'Retry Analysis' }).click();
    await expect(panel.getByRole('alert')).toContainText('does not have permission to run complaint analysis');

    // 422
    scenario = '422';
    await panel.getByRole('button', { name: 'Retry Analysis' }).click();
    await expect(panel.getByRole('alert')).toContainText('at least 15 characters');

    // 429
    scenario = '429';
    await panel.getByRole('button', { name: 'Retry Analysis' }).click();
    await expect(panel.getByRole('alert')).toContainText('wait about 42 seconds');

    // 500 — generic safe error, never leaks internal stack trace
    scenario = '500';
    await panel.getByRole('button', { name: 'Retry Analysis' }).click();
    await expect(panel.getByRole('alert')).toContainText('temporarily unavailable');
    await expect(panel.getByRole('alert')).not.toContainText('SECRET_STACK_TRACE_LEAK');

    // Network failure
    scenario = 'network';
    await panel.getByRole('button', { name: 'Retry Analysis' }).click();
    await expect(panel.getByRole('alert')).toContainText('Unable to reach the JanaSetu backend server.');

    // Retry recovers cleanly
    scenario = 'ok';
    await panel.getByRole('button', { name: 'Retry Analysis' }).click();
    await expect(panel.getByText('AI-Assisted Analysis')).toBeVisible();
  });

  test('E2: prevents duplicate simultaneous requests and handles client timeout gracefully', async ({ page }) => {
    test.setTimeout(50_000);
    let inFlightCalls = 0;
    let mode: 'delay_ok' | 'timeout' = 'delay_ok';

    await page.route(ANALYZE_URL, async (route) => {
      inFlightCalls += 1;
      if (mode === 'delay_ok') {
        await new Promise((resolve) => setTimeout(resolve, 600));
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify(makeLlmAnalysisResponse()),
        });
        return;
      }
      // Hold open past frontend 25s AbortController timeout
      await new Promise((resolve) => setTimeout(resolve, 27_000));
      try {
        await route.abort('timedout');
      } catch {
        // Request may already be aborted by client
      }
    });

    await openReportPageAsCitizen(page);
    await fillDraftComplaint(page);
    const panel = analyzerSection(page);

    const analyzeBtn = panel.getByRole('button', { name: 'Analyze Complaint' });
    await analyzeBtn.click();
    // Loading state disables the button and prevents duplicate simultaneous clicks
    const loadingBtn = panel.getByRole('button', { name: 'Analyzing...' });
    await expect(loadingBtn).toBeDisabled();
    await expect(loadingBtn).toBeVisible();
    await expect(panel.getByText('AI-Assisted Analysis')).toBeVisible();
    expect(inFlightCalls).toBe(1);

    // Timeout test triggers AbortController -> recoverable error banner
    mode = 'timeout';
    await panel.getByRole('button', { name: 'Re-analyze' }).click();
    await expect(panel.getByRole('alert')).toContainText('Analysis request timed out. Please try again.', {
      timeout: 32_000,
    });
    await expect(panel.getByRole('button', { name: 'Retry Analysis' })).toBeEnabled();
  });

  test('F: privacy, XSS inert rendering, and explicit-only complaint submission', async ({ page }) => {
    let analyzeCalls = 0;
    let submitCalls = 0;
    const consoleLogs: string[] = [];
    page.on('console', (msg) => consoleLogs.push(msg.text()));

    await page.route(ANALYZE_URL, async (route) => {
      analyzeCalls += 1;
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(
          makeLlmAnalysisResponse({
            summary: 'Advisory <script>window.__analyzerXss=1</script> <img src=x onerror="window.__analyzerXss=2">',
          })
        ),
      });
    });

    await page.route(SUBMIT_ISSUE_URL, async (route) => {
      if (route.request().method() === 'POST') {
        submitCalls += 1;
      }
      await route.continue();
    });

    await openReportPageAsCitizen(page);
    await fillDraftComplaint(page);
    const panel = analyzerSection(page);

    // Ensure every button inside the analyzer section is explicitly type="button"
    const buttonTypes = await panel.locator('button').evaluateAll((btns) =>
      btns.map((b) => b.getAttribute('type'))
    );
    expect(buttonTypes.length).toBeGreaterThan(0);
    for (const bt of buttonTypes) {
      expect(bt).toBe('button');
    }

    await panel.getByRole('button', { name: 'Analyze Complaint' }).click();
    await expect(panel.getByText('<script>window.__analyzerXss=1</script>')).toBeVisible();
    const xssFlag = await page.evaluate(
      () => (window as unknown as { __analyzerXss?: number }).__analyzerXss
    );
    expect(xssFlag).toBeUndefined();

    // No private reporter data rendered inside the panel
    const panelText = (await panel.textContent()) || '';
    expect(panelText).not.toContain('citizen.demo@janasetu.local');
    expect(panelText).not.toContain('42 Private House Street');

    // Apply all suggestions -> still ZERO POST /issues calls
    await panel.getByRole('button', { name: 'Accept All Suggestions' }).click();
    expect(analyzeCalls).toBe(1);
    expect(submitCalls).toBe(0);

    // No complaint text logged to browser console
    expect(consoleLogs.join('\n')).not.toContain('42 Private House Street');
    expect(consoleLogs.join('\n')).not.toContain('Deep pothole near Gandhipuram bus stop');

    // Explicit Submit Report triggers POST /api/v1/issues once
    await page.getByRole('button', { name: 'Submit Report' }).click();
    await expect(page.getByRole('button', { name: 'Go to Citizen Dashboard' })).toBeVisible();
    await expect(page.getByText(/JS-CBE-\d{4}-\d{6}/)).toBeVisible();
    expect(submitCalls).toBe(1);
  });

  test('G: Tamil & English localization preserves form data and localizes fallback and error states', async ({ page }) => {
    let returnError = false;
    await page.route(ANALYZE_URL, async (route) => {
      if (returnError) {
        await route.fulfill({
          status: 500,
          contentType: 'application/json',
          body: JSON.stringify({ error: { code: 'INTERNAL_ERROR', message: 'error' } }),
        });
        return;
      }
      const body = route.request().postDataJSON() as { language?: 'en' | 'ta' };
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(makeFallbackAnalysisResponse(body.language === 'ta' ? 'ta' : 'en')),
      });
    });

    await openReportPageAsCitizen(page);
    await fillDraftComplaint(page);

    // Switch to Tamil
    await page.getByRole('button', { name: 'தமிழ்' }).click();
    await expect(page.locator('html')).toHaveAttribute('lang', 'ta');

    // Form data preserved across language switch
    await expect(page.locator('#issue-title')).toHaveValue('Deep pothole near Gandhipuram bus stop');

    const taPanel = page.locator('section[aria-label="AI புகார் பகுப்பாய்வி"]');
    await expect(taPanel).toBeVisible();
    await expect(taPanel.getByText('ஆலோசனை', { exact: true })).toBeVisible();
    await expect(taPanel.getByText('படிப்பு மட்டும்', { exact: true })).toBeVisible();
    await taPanel.getByRole('button', { name: 'புகாரைப் பகுப்பாய்வு செய்' }).click();

    await expect(taPanel.getByText('விதி அடிப்படையிலான மாற்று')).toBeVisible();
    await expect(taPanel.getByText(/நேரடி AI கிடைக்கவில்லை \(AI_NOT_CONFIGURED\)/)).toBeVisible();

    // Localized Tamil error message
    returnError = true;
    await taPanel.getByRole('button', { name: 'மீண்டும் பகுப்பாய்வு செய்' }).click();
    await expect(taPanel.getByRole('alert')).toContainText('புகார் பகுப்பாய்வு சேவை தற்காலிகமாகக் கிடைக்கவில்லை.');

    // Switch back to English cleanly
    await page.getByRole('button', { name: 'English' }).click();
    await expect(page.locator('html')).toHaveAttribute('lang', 'en');
    await expect(analyzerSection(page)).toBeVisible();
    await expect(page.locator('#issue-title')).toHaveValue('Deep pothole near Gandhipuram bus stop');
  });

  test('H: responsive layouts at 360px, 768px, and 1280px plus keyboard accessibility', async ({ page }) => {
    await page.route(ANALYZE_URL, async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(
          makeLlmAnalysisResponse({
            summary:
              'Very long continuous reference string check JS-CBE-2026-000101-EXTRA-LONG-TOKEN-FOR-WRAP-VERIFICATION on Gandhipuram street.',
          })
        ),
      });
    });

    await openReportPageAsCitizen(page);
    await fillDraftComplaint(page);
    const panel = analyzerSection(page);

    // Keyboard reachability: focus Analyze button and activate via Enter
    const analyzeBtn = panel.getByRole('button', { name: 'Analyze Complaint' });
    await analyzeBtn.focus();
    await expect(analyzeBtn).toBeFocused();
    await page.keyboard.press('Enter');
    await expect(panel.getByText('AI-Assisted Analysis')).toBeVisible();

    // Keyboard reachability for recommendation buttons
    const acceptAllBtn = panel.getByRole('button', { name: 'Accept All Suggestions' });
    await acceptAllBtn.focus();
    await expect(acceptAllBtn).toBeFocused();

    // Overflow & usability checks at 360px, 768px, and 1280px
    for (const width of [360, 768, 1280]) {
      await page.setViewportSize({ width, height: 800 });
      await expectNoHorizontalOverflow(page, `/citizen/report with analyzer open @ ${width}px`);
      await expect(panel.getByRole('button', { name: 'Apply Category' })).toBeVisible();
      await expect(panel.getByRole('button', { name: 'Accept All Suggestions' })).toBeVisible();
    }

    // Also test mobile 360px in Tamil
    await page.setViewportSize({ width: 360, height: 800 });
    await page.getByRole('button', { name: /Open navigation menu/i }).click();
    await page.getByRole('button', { name: 'தமிழ்' }).click();
    await expect(page.locator('html')).toHaveAttribute('lang', 'ta');
    await expectNoHorizontalOverflow(page, `/citizen/report analyzer open (ta) @ 360px`);

    // Restore English for clean isolated user state
    await page.setViewportSize({ width: 1280, height: 800 });
    await page.getByRole('button', { name: 'English' }).click();
    await expect(page.locator('html')).toHaveAttribute('lang', 'en');
  });
});
