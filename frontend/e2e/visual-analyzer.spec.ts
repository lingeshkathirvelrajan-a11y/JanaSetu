import { expect, test, type Page } from '@playwright/test';
import {
  CAT_ROADS_ID,
  expectNoHorizontalOverflow,
  makeTinyPngBuffer,
  signInAsDemoRole,
} from './fixtures/test-helpers';

const VISUAL_URL = '**/api/v1/ai/visual/analyze';
const SUBMIT_ISSUE_URL = '**/api/v1/issues';
const ATTACH_URL = '**/api/v1/issues/*/attachments';

function makeLlmVisualResponse(overrides: Record<string, unknown> = {}) {
  return {
    visual_summary: 'Visible circular pothole surrounded by loose gravel on a paved road.',
    is_civic_issue_detected: true,
    detected_issue_label: 'Visible road surface pothole',
    recommended_category: {
      category_id: CAT_ROADS_ID,
      category_code: 'roads_potholes',
      category_name: 'Roads & Potholes',
      category_name_ta: 'சாலைகள் & பள்ளங்கள்',
      base_severity: 3,
      confidence: 0.87,
      reason: 'Paved carriageway shows an exposed cavity with broken edges.',
    },
    recommended_asset_class: {
      asset_class_hint: 'local_road',
      confidence: 0.87,
      reason: 'Urban street appearance; highway status cannot be verified from a photo.',
      is_routing_hint: true,
    },
    visual_observations: [
      'Circular depression visible on dark asphalt surface',
      'Loose gravel fragments near the rim',
    ],
    severity_observations: 'Uneven cavity may pose a non-emergency skid hazard for riders.',
    suggested_safety_hazard_flag: true,
    confidence: 0.87,
    image_quality: {
      status: 'good',
      blur_advisory: 'clear',
      brightness_advisory: 'balanced',
      low_contrast_detected: false,
      blank_image_suspected: false,
      width_px: 640,
      height_px: 480,
      warnings: [],
    },
    missing_information: [
      'Exact location and nearby landmark (cannot be proven from photo alone).',
      'How long the damage has existed.',
    ],
    manual_review_recommended: true,
    manual_review_reason: 'Confirm the exact road category before submitting.',
    language: 'en',
    is_advisory: true,
    read_only: true,
    source_mode: 'llm',
    fallback_reason: null,
    model: 'gemini-3.5-flash-lite',
    disclaimer:
      'Advisory visual analysis only. A photograph alone cannot prove exact location, ownership, cause, legal responsibility, or whether the issue is currently active.',
    ...overrides,
  };
}

function makeFallbackVisualResponse(language: 'en' | 'ta' = 'en') {
  const isTa = language === 'ta';
  return {
    visual_summary: isTa
      ? 'நேரடி AI காட்சிப் பகுப்பாய்வு கிடைக்கவில்லை. படத் தரச் சோதனை மட்டுமே முடிக்கப்பட்டது.'
      : 'Live AI visual analysis is unavailable. Offline image-quality checks completed without guessing a civic issue category.',
    is_civic_issue_detected: false,
    detected_issue_label: null,
    recommended_category: null,
    recommended_asset_class: null,
    visual_observations: [
      isTa
        ? 'பட அளவு: 640×480 px; மங்கல் நிலை: possibly_blurry; ஒளி நிலை: balanced.'
        : 'Image dimensions: 640×480 px; blur check: possibly_blurry; brightness check: balanced.',
    ],
    severity_observations: isTa
      ? 'தானியங்கி பாதுகாப்பு ஆபத்து மதிப்பீடு கிடைக்கவில்லை; கைமுறையாக மதிப்பாய்வு செய்யவும்.'
      : 'Automated safety-hazard visual observation is unavailable; please flag any non-emergency safety risk manually.',
    suggested_safety_hazard_flag: false,
    confidence: null,
    image_quality: {
      status: 'caution',
      blur_advisory: 'possibly_blurry',
      brightness_advisory: 'balanced',
      low_contrast_detected: false,
      blank_image_suspected: false,
      width_px: 640,
      height_px: 480,
      warnings: [
        isTa
          ? 'படம் மங்கலாக இருக்கலாம்; கைமுறையாகச் சரிபார்க்கவும்.'
          : 'Image may be blurry based on Laplacian variance; verify clarity manually.',
      ],
    },
    missing_information: [
      isTa ? 'துல்லியமான இடம் மற்றும் அருகிலுள்ள அடையாளம்.' : 'Exact location and nearby landmark.',
    ],
    manual_review_recommended: true,
    manual_review_reason: isTa
      ? 'நேரடி AI கிடைக்காததால் (AI_NOT_CONFIGURED) கைமுறை ஆய்வு பரிந்துரைக்கப்படுகிறது.'
      : 'Live AI unavailable (AI_NOT_CONFIGURED); please select the complaint category manually.',
    language,
    is_advisory: true,
    read_only: true,
    source_mode: 'rule_based_fallback',
    fallback_reason: 'AI_NOT_CONFIGURED',
    model: null,
    disclaimer: isTa
      ? 'வழிகாட்டுதல் காட்சிப் பகுப்பாய்வு மட்டுமே.'
      : 'Advisory visual analysis only.',
  };
}

function visualSection(page: Page) {
  return page.locator('section[aria-label="AI Visual Civic Issue Detection"]');
}

async function openReportPageAsCitizen(page: Page) {
  await signInAsDemoRole(page, 'citizen');
  await page.goto('/citizen/report');
  await expect(page.getByRole('heading', { name: 'Report a Civic Issue' })).toBeVisible();
}

async function selectSamplePhoto(page: Page, name = 'road-pothole-sample.png') {
  await page.locator('#evidence-photo').setInputFiles({
    name,
    mimeType: 'image/png',
    buffer: makeTinyPngBuffer(),
  });
}

test.describe('Module 17 — AI Visual Civic Issue Detection (visual analyzer)', () => {
  test('A, B & C: hidden until photo selected, sends multipart FormData, prevents duplicates, renders all supported fields', async ({ page }) => {
    let analyzeCalls = 0;
    let rawMultipart = '';
    let contentTypeHeader = '';

    await page.route(VISUAL_URL, async (route) => {
      analyzeCalls += 1;
      contentTypeHeader = route.request().headers()['content-type'] || '';
      rawMultipart = route.request().postDataBuffer()?.toString('latin1') || '';
      await new Promise((resolve) => setTimeout(resolve, 400));
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(makeLlmVisualResponse()),
      });
    });

    await openReportPageAsCitizen(page);
    const panel = visualSection(page);

    // A. Hidden before photo is selected
    await expect(panel).toHaveCount(0);

    // Appears after valid image selection
    await selectSamplePhoto(page);
    await expect(panel).toBeVisible();
    await expect(panel.getByText('Advisory', { exact: true })).toBeVisible();
    await expect(panel.getByText('Read-Only', { exact: true })).toBeVisible();

    // Optional context note
    await panel.getByLabel(/Optional Context Note/i).fill('Crack near junction');

    // B. Click Analyze -> loading state disables button & prevents duplicate simultaneous requests
    await panel.getByRole('button', { name: 'Analyze Photo' }).click();
    const loadingBtn = panel.getByRole('button', { name: 'Analyzing Photo...' });
    await expect(loadingBtn).toBeVisible();
    await expect(loadingBtn).toBeDisabled();

    // C. Verify all supported response fields render
    await expect(panel.getByText('AI-Assisted Visual Analysis')).toBeVisible();
    expect(analyzeCalls).toBe(1);
    expect(contentTypeHeader.toLowerCase()).toContain('multipart/form-data; boundary=');
    expect(rawMultipart).toContain('name="file"');
    expect(rawMultipart).toContain('name="language"');
    expect(rawMultipart).toContain('name="context_note"');
    expect(rawMultipart).toContain('Crack near junction');
    expect(rawMultipart).not.toContain('name="latitude"');
    expect(rawMultipart).not.toContain('name="longitude"');
    expect(rawMultipart).not.toContain('name="exif"');
    expect(rawMultipart).not.toContain('name="gps"');

    await expect(panel.getByText('Civic issue observed')).toBeVisible();
    await expect(panel.getByText('Visible road surface pothole')).toBeVisible();
    await expect(panel.getByText('Visible circular pothole surrounded by loose gravel on a paved road.')).toBeVisible();
    await expect(panel.getByText('Circular depression visible on dark asphalt surface')).toBeVisible();
    await expect(panel.getByText('Loose gravel fragments near the rim')).toBeVisible();
    await expect(panel.getByText('Roads & Potholes')).toBeVisible();
    await expect(panel.getByText('Local Street / Municipal Road')).toBeVisible();
    await expect(panel.getByText('Uneven cavity may pose a non-emergency skid hazard for riders.')).toBeVisible();
    await expect(panel.getByText('Safety hazard flag suggested')).toBeVisible();
    await expect(panel.getByText('Advisory confidence: 87%')).toBeVisible();
    await expect(panel.getByText('Model estimate only — not a calibrated probability.')).toBeVisible();
    await expect(panel.getByText('Good quality')).toBeVisible();
    await expect(panel.getByText('Clear', { exact: true })).toBeVisible();
    await expect(panel.getByText('Balanced', { exact: true })).toBeVisible();
    await expect(panel.getByText('640 × 480 px')).toBeVisible();
    await expect(panel.getByText('Manual review recommended')).toBeVisible();
    await expect(panel.getByText('Exact location and nearby landmark (cannot be proven from photo alone).')).toBeVisible();
    await expect(panel.getByText(/Generated with model gemini-3.5-flash-lite/)).toBeVisible();
    await expect(panel.getByText(/Advisory visual analysis only\./)).toBeVisible();

    // Unsupported fields must never appear
    await expect(panel.getByText(/Recommended Department/i)).toHaveCount(0);
  });

  test('C2: rule-based fallback displays honest fallback status without claiming Gemini succeeded', async ({ page }) => {
    await page.route(VISUAL_URL, async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(makeFallbackVisualResponse('en')),
      });
    });

    await openReportPageAsCitizen(page);
    await selectSamplePhoto(page);
    const panel = visualSection(page);

    await panel.getByRole('button', { name: 'Analyze Photo' }).click();
    await expect(panel.getByText('Rule-Based Fallback')).toBeVisible();
    await expect(panel.getByText('AI-Assisted Visual Analysis')).toHaveCount(0);
    await expect(panel.getByText('No civic issue confirmed')).toBeVisible();
    await expect(panel.getByText('Caution', { exact: true })).toBeVisible();
    await expect(panel.getByText('Possibly blurry')).toBeVisible();
    await expect(panel.getByText('Manual review recommended')).toBeVisible();
    await expect(
      panel.getByText(
        'Live AI visual analysis was unavailable (AI_NOT_CONFIGURED); only offline image-quality checks ran.'
      )
    ).toBeVisible();
    await expect(panel.getByText(/Generated with model/)).toHaveCount(0);
  });

  test('D1: handles HTTP 400, 401, 403, 413, 422, 429, 500, network failure, and Retry safely', async ({ page }) => {
    let scenario: '400' | '401' | '403' | '413' | '422' | '429' | '500' | 'network' | 'ok' = '400';

    await page.route(VISUAL_URL, async (route) => {
      if (scenario === 'network') {
        await route.abort('failed');
        return;
      }
      if (scenario === 'ok') {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify(makeLlmVisualResponse()),
        });
        return;
      }
      const errMap = {
        '400': { code: 'INVALID_IMAGE', message: 'raw decode error' },
        '401': { code: 'UNAUTHENTICATED', message: 'bad jwt' },
        '403': { code: 'FORBIDDEN', message: 'missing issue:create' },
        '413': { code: 'FILE_TOO_LARGE', message: 'too big' },
        '422': { code: 'VALIDATION_ERROR', message: 'bad form' },
        '429': { code: 'RATE_LIMITED', message: 'slow down', details: { retry_after_seconds: 37 } },
        '500': { code: 'INTERNAL_ERROR', message: 'SENSITIVE_TRACE_LEAK_XYZ' },
      } as const;
      await route.fulfill({
        status: Number(scenario),
        contentType: 'application/json',
        body: JSON.stringify({ error: errMap[scenario] }),
      });
    });

    await openReportPageAsCitizen(page);
    await selectSamplePhoto(page);
    const panel = visualSection(page);

    await panel.getByRole('button', { name: 'Analyze Photo' }).click();
    await expect(panel.getByRole('alert')).toContainText('unsupported, mismatched, or corrupted');

    const expectedSubstrings: Array<['401' | '403' | '413' | '422' | '429' | '500' | 'network', string]> = [
      ['401', 'session is missing or expired'],
      ['403', 'does not have permission'],
      ['413', 'exceeds the 5 MB upload size limit'],
      ['422', 'valid image is selected'],
      ['429', 'wait about 37 seconds'],
      ['500', 'temporarily unavailable'],
      ['network', 'Unable to reach the JanaSetu backend server'],
    ];

    for (const [code, snippet] of expectedSubstrings) {
      scenario = code;
      await panel.getByRole('button', { name: 'Retry Analysis' }).click();
      await expect(panel.getByRole('alert')).toContainText(snippet);
      if (code === '500') {
        await expect(panel.getByRole('alert')).not.toContainText('SENSITIVE_TRACE_LEAK_XYZ');
      }
    }

    // Retry recovers cleanly
    scenario = 'ok';
    await panel.getByRole('button', { name: 'Retry Analysis' }).click();
    await expect(panel.getByText('AI-Assisted Visual Analysis')).toBeVisible();
  });

  test('D2: handles client timeout cleanly and allows retry', async ({ page }) => {
    test.setTimeout(55_000);
    await page.route(VISUAL_URL, async (route) => {
      await new Promise((resolve) => setTimeout(resolve, 32_000));
      try {
        await route.abort('timedout');
      } catch {
        // Already aborted by client 30s timeout
      }
    });

    await openReportPageAsCitizen(page);
    await selectSamplePhoto(page);
    const panel = visualSection(page);

    await panel.getByRole('button', { name: 'Analyze Photo' }).click();
    await expect(panel.getByRole('alert')).toContainText(
      'Visual analysis request timed out. Please try again.',
      { timeout: 36_000 }
    );
    await expect(panel.getByRole('button', { name: 'Retry Analysis' })).toBeEnabled();
  });

  test('E: image replacement/removal clears results and aborts stale delayed responses', async ({ page }) => {
    let callNum = 0;
    let releaseFirstResponse!: () => void;
    const firstResponseGate = new Promise<void>((resolve) => {
      releaseFirstResponse = resolve;
    });

    await page.route(VISUAL_URL, async (route) => {
      callNum += 1;
      const mine = callNum;
      if (mine === 1) {
        await firstResponseGate;
        try {
          await route.fulfill({
            status: 200,
            contentType: 'application/json',
            body: JSON.stringify(
              makeLlmVisualResponse({ visual_summary: 'STALE_PHOTO_1_SUMMARY' })
            ),
          });
        } catch {
          // Request may already be aborted by client when photo 2 replaced photo 1
        }
        return;
      }
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(
          makeLlmVisualResponse({ visual_summary: 'LATEST_PHOTO_2_SUMMARY' })
        ),
      });
    });

    await openReportPageAsCitizen(page);
    await selectSamplePhoto(page, 'photo-one.png');
    const panel = visualSection(page);

    // Start slow request for photo 1
    await panel.getByRole('button', { name: 'Analyze Photo' }).click();
    await expect(panel.getByRole('button', { name: 'Analyzing Photo...' })).toBeVisible();

    // Replace with photo 2 while photo 1 is still in flight
    await selectSamplePhoto(page, 'photo-two.png');
    await expect(panel.getByRole('button', { name: 'Analyze Photo' })).toBeEnabled();

    // Release delayed photo 1 response -> must NEVER paint onto photo 2
    releaseFirstResponse();
    await page.waitForTimeout(200);
    await expect(panel.getByText('STALE_PHOTO_1_SUMMARY')).toHaveCount(0);

    // Analyze photo 2 -> displays photo 2 summary cleanly
    await panel.getByRole('button', { name: 'Analyze Photo' }).click();
    await expect(panel.getByText('LATEST_PHOTO_2_SUMMARY')).toBeVisible();
    await expect(panel.getByText('STALE_PHOTO_1_SUMMARY')).toHaveCount(0);

    // Remove photo -> panel unmounts cleanly
    await page.getByRole('button', { name: 'Remove' }).click();
    await expect(panel).toHaveCount(0);

    // Selecting a photo again starts fresh (no prior analysis retained)
    await selectSamplePhoto(page, 'photo-three.png');
    await expect(panel).toBeVisible();
    await expect(panel.getByText('LATEST_PHOTO_2_SUMMARY')).toHaveCount(0);
  });

  test('F & G: explicit apply, XSS inertness, privacy safety, and explicit-only complaint & attachment submission', async ({ page }) => {
    let visualCalls = 0;
    let submitCalls = 0;
    let attachCalls = 0;
    const consoleLogs: string[] = [];
    page.on('console', (msg) => consoleLogs.push(msg.text()));

    await page.route(VISUAL_URL, async (route) => {
      visualCalls += 1;
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(
          makeLlmVisualResponse({
            visual_summary:
              'Visible crack <script>window.__visualXss=1</script> <img src=x onerror="window.__visualXss=2">',
          })
        ),
      });
    });
    await page.route(SUBMIT_ISSUE_URL, async (route) => {
      if (route.request().method() === 'POST') submitCalls += 1;
      await route.continue();
    });
    await page.route(ATTACH_URL, async (route) => {
      if (route.request().method() === 'POST') attachCalls += 1;
      await route.continue();
    });

    await openReportPageAsCitizen(page);
    await page.locator('#issue-title').fill('Citizen authored pothole title');
    await page
      .locator('#issue-desc')
      .fill('Citizen authored detailed description that must never be overwritten by AI.');
    const wardOption = await page
      .locator('#issue-region option')
      .filter({ hasText: 'Gandhipuram' })
      .first()
      .getAttribute('value');
    expect(wardOption).toBeTruthy();
    await page.locator('#issue-region').selectOption(wardOption!);
    await page.locator('#manual-lat').fill('11.016842');
    await page.locator('#manual-lng').fill('76.967418');
    await page.locator('#address-text').fill('Private House 99');
    await page.locator('#landmark-text').fill('Near school gate');

    await selectSamplePhoto(page, 'private-camera-filename.png');
    const panel = visualSection(page);

    // Every button inside the visual analyzer panel must be type="button"
    const buttonTypes = await panel.locator('button').evaluateAll((btns) =>
      btns.map((b) => b.getAttribute('type'))
    );
    expect(buttonTypes.length).toBeGreaterThan(0);
    for (const bt of buttonTypes) expect(bt).toBe('button');

    await panel.getByRole('button', { name: 'Analyze Photo' }).click();
    await expect(panel.getByText('<script>window.__visualXss=1</script>')).toBeVisible();
    const xssFlag = await page.evaluate(
      () => (window as unknown as { __visualXss?: number }).__visualXss
    );
    expect(xssFlag).toBeUndefined();

    // No image data in browser storage & no filename logged
    const storageDump = await page.evaluate(() =>
      JSON.stringify({ local: { ...localStorage }, session: { ...sessionStorage } })
    );
    expect(storageDump).not.toContain('private-camera-filename.png');
    expect(consoleLogs.join('\n')).not.toContain('private-camera-filename.png');

    // Individual applies update ONLY their target field
    const safetyCheckbox = page.locator('input[type="checkbox"]');
    await panel.getByRole('button', { name: 'Apply Category' }).click();
    await expect(page.locator('#issue-category')).toHaveValue(CAT_ROADS_ID);
    await expect(page.locator('#asset-class-hint')).toHaveValue('unknown');
    await expect(safetyCheckbox).not.toBeChecked();
    await expect(panel.getByRole('status').first()).toContainText('Updated the selected form field');

    await panel.getByRole('button', { name: 'Apply Asset Hint' }).click();
    await expect(page.locator('#asset-class-hint')).toHaveValue('local_road');
    await expect(safetyCheckbox).not.toBeChecked();

    await panel.getByRole('button', { name: 'Apply Safety Flag' }).click();
    await expect(safetyCheckbox).toBeChecked();

    // Reset and verify Accept Visual Suggestions
    await page.locator('#issue-category').selectOption('');
    await page.locator('#asset-class-hint').selectOption('unknown');
    await safetyCheckbox.uncheck();

    await panel.getByRole('button', { name: 'Accept Visual Suggestions' }).click();
    await expect(page.locator('#issue-category')).toHaveValue(CAT_ROADS_ID);
    await expect(page.locator('#asset-class-hint')).toHaveValue('local_road');
    await expect(safetyCheckbox).toBeChecked();

    // User-authored fields completely untouched
    expect(await page.locator('#issue-title').inputValue()).toBe('Citizen authored pothole title');
    expect(await page.locator('#issue-desc').inputValue()).toBe(
      'Citizen authored detailed description that must never be overwritten by AI.'
    );
    expect(await page.locator('#manual-lat').inputValue()).toBe('11.016842');
    expect(await page.locator('#manual-lng').inputValue()).toBe('76.967418');
    expect(await page.locator('#address-text').inputValue()).toBe('Private House 99');
    expect(await page.locator('#landmark-text').inputValue()).toBe('Near school gate');

    // Zero automatic issue creation or permanent photo upload
    expect(visualCalls).toBe(1);
    expect(submitCalls).toBe(0);
    expect(attachCalls).toBe(0);

    // Explicit Submit Report triggers both original endpoints once
    await page.getByRole('button', { name: 'Submit Report' }).click();
    await expect(page.getByRole('button', { name: 'Go to Citizen Dashboard' })).toBeVisible();
    await expect(page.getByText(/JS-CBE-\d{4}-\d{6}/)).toBeVisible();
    expect(submitCalls).toBe(1);
    expect(attachCalls).toBe(1);
  });

  test('H: Tamil & English localization, keyboard access, and responsive layouts at 360px, 768px, 1280px', async ({ page }) => {
    let seenLang = '';
    await page.route(VISUAL_URL, async (route) => {
      const body = route.request().postDataBuffer()?.toString('latin1') || '';
      seenLang = body.includes('\r\n\r\nta\r\n') || body.includes('\n\nta\n') ? 'ta' : 'en';
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(makeFallbackVisualResponse(seenLang === 'ta' ? 'ta' : 'en')),
      });
    });

    await openReportPageAsCitizen(page);
    await selectSamplePhoto(page);

    // Keyboard activation in English
    const enPanel = visualSection(page);
    const analyzeBtn = enPanel.getByRole('button', { name: 'Analyze Photo' });
    await analyzeBtn.focus();
    await expect(analyzeBtn).toBeFocused();
    await page.keyboard.press('Enter');
    await expect(enPanel.getByText('Rule-Based Fallback')).toBeVisible();

    // Responsive check at 360px, 768px, and 1280px
    for (const width of [360, 768, 1280]) {
      await page.setViewportSize({ width, height: 800 });
      await expectNoHorizontalOverflow(page, `/citizen/report with visual analyzer @ ${width}px`);
    }

    // Switch to Tamil and re-analyze
    await page.setViewportSize({ width: 1280, height: 800 });
    await page.getByRole('button', { name: 'தமிழ்' }).click();
    await expect(page.locator('html')).toHaveAttribute('lang', 'ta');

    const taPanel = page.locator('section[aria-label="AI காட்சி குடிமைப் பிரச்சினை கண்டறிதல்"]');
    await expect(taPanel).toBeVisible();
    await expect(taPanel.getByText('ஆலோசனை', { exact: true })).toBeVisible();
    await expect(taPanel.getByText('படிப்பு மட்டும்', { exact: true })).toBeVisible();
    await taPanel.getByRole('button', { name: 'மீண்டும் பகுப்பாய்வு செய்' }).click();
    await expect(taPanel.getByText('விதி அடிப்படையிலான மாற்று')).toBeVisible();
    expect(seenLang).toBe('ta');

    // Tamil 360px mobile overflow check
    await page.setViewportSize({ width: 360, height: 800 });
    await expectNoHorizontalOverflow(page, `/citizen/report visual analyzer (ta) @ 360px`);

    // Restore English cleanly via desktop header
    await page.setViewportSize({ width: 1280, height: 800 });
    await page.getByRole('button', { name: 'English' }).click();
    await expect(page.locator('html')).toHaveAttribute('lang', 'en');
  });
});
