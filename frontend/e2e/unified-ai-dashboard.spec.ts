import { expect, test } from '@playwright/test';
import { expectNoHorizontalOverflow, signInAsDemoRole } from './fixtures/test-helpers';
import type { PredictionOverviewOut } from '../src/types/prediction';

const HEALTH_PATH = '**/api/v1/health';
const PRED_OVERVIEW_PATH = '**/api/v1/gov/intelligence/predictions/overview**';
const PRED_EXPLAIN_PATH = '**/api/v1/gov/intelligence/predictions/explain**';
const M16_PATH = '**/api/v1/ai/complaints/analyze**';
const M17_PATH = '**/api/v1/ai/visual/analyze**';

function makeOverview(redacted = false): PredictionOverviewOut {
  return {
    window_days: 56,
    forecast_days: 30,
    is_advisory: true,
    read_only: true,
    methodology_version: 'civic_prediction_v1',
    is_platform_admin_redacted: redacted,
    data_sufficiency: {
      status: 'sufficient_data',
      total_issues: 14,
      active_weeks: 4,
      historical_span_days: 28.0,
      min_issues_required: 5,
      min_active_weeks_required: 2,
      seasonal_analysis_available: false,
      seasonal_min_days_required: 365,
      reason: 'Sufficient sample for short-horizon statistical trend projection.',
    },
    weekly_trends: [
      {
        week_label: 'W1',
        window_start: '2026-11-28T00:00:00Z',
        window_end: '2026-12-05T00:00:00Z',
        issue_count: 3,
        open_count: 1,
        resolved_or_closed_count: 2,
        safety_hazard_count: 1,
      },
      {
        week_label: 'W2',
        window_start: '2026-12-05T00:00:00Z',
        window_end: '2026-12-12T00:00:00Z',
        issue_count: 4,
        open_count: 2,
        resolved_or_closed_count: 2,
        safety_hazard_count: 0,
      },
    ],
    volume_projection: {
      forecast_days: 30,
      weekly_velocity_recent: 3.5,
      weekly_velocity_previous: 2.5,
      velocity_change_pct: 40.0,
      moving_average_weekly: 3.5,
      linear_slope_per_week: 0.5,
      projected_next_period: { low: 11.0, mid: 15.0, high: 19.0 },
      confidence_tier: 'medium',
      method_note: 'Blended moving average and damped linear trend.',
    },
    hotspot_risks: [],
    category_risks: [],
    asset_watchlist: [],
    preventive_priorities: [],
    heuristic_weights_documented: { volume_share: 0.3, safety_ratio: 0.25 },
    is_simulated_data_notice: 'Simulated demonstration data.',
    correlation_notice: 'Correlation does not establish causation.',
    disclaimer: 'Advisory read-only estimate requiring human verification.',
  };
}

test.describe('Day 5 — Unified AI Dashboard (/gov/ai)', () => {
  test('unauthenticated visitor is redirected to login and citizen is restricted', async ({ page }) => {
    await page.goto('/gov/ai');
    await expect(page).toHaveURL(/\/login$/);

    await signInAsDemoRole(page, 'citizen');
    await page.goto('/gov/ai');
    await expect(page.getByRole('heading', { name: 'Access Restricted' })).toBeVisible();
  });

  test('dept_operator sees AI Hub, M15 launcher, citizen-only M16/M17 info, and locked M18 with zero restricted API calls', async ({
    page,
  }) => {
    let predOverviewCalls = 0;
    let predExplainCalls = 0;
    let m16Calls = 0;
    let m17Calls = 0;

    await page.route(PRED_OVERVIEW_PATH, async (route) => {
      predOverviewCalls += 1;
      await route.abort();
    });
    await page.route(PRED_EXPLAIN_PATH, async (route) => {
      predExplainCalls += 1;
      await route.abort();
    });
    await page.route(M16_PATH, async (route) => {
      m16Calls += 1;
      await route.abort();
    });
    await page.route(M17_PATH, async (route) => {
      m17Calls += 1;
      await route.abort();
    });

    await page.setViewportSize({ width: 1280, height: 800 });
    await signInAsDemoRole(page, 'dept_operator');
    await page.goto('/gov/ai');

    await expect(page.getByRole('heading', { name: 'AI Hub', exact: true })).toBeVisible();
    await expect(page.getByRole('link', { name: 'AI Hub' })).toBeVisible();

    // Never claims fabricated Gemini Online status
    await expect(page.getByText(/Gemini Online|AI Model Connected|All AI Systems Operational/i)).toHaveCount(0);

    // Module 15 available & launches existing global assistant event
    await expect(page.getByRole('heading', { name: 'Smart Civic Assistant' })).toBeVisible();
    await page.getByRole('button', { name: 'Open Civic Assistant' }).click();
    await expect(page.getByRole('dialog')).toBeVisible();
    await page.getByRole('dialog').getByRole('button', { name: 'Close JanaSetu AI assistant' }).click();

    // Modules 16 & 17 displayed as citizen-intake-only info (zero launch buttons)
    await expect(page.getByRole('heading', { name: 'Complaint Analysis' })).toBeVisible();
    await expect(page.getByRole('heading', { name: 'Visual Civic Issue Detection' })).toBeVisible();
    await expect(page.getByText('Citizen Intake Only', { exact: true })).toHaveCount(2);
    await expect(page.getByText(/5 MB JPEG\/PNG\/WebP/)).toBeVisible();

    // Module 18 locked honestly for dept_operator
    await expect(page.getByRole('heading', { name: 'Scoped analytics permission required' })).toBeVisible();
    await expect(page.getByText('Permission Required', { exact: true })).toBeVisible();

    // Strictly zero unauthorized calls
    expect(predOverviewCalls).toBe(0);
    expect(predExplainCalls).toBe(0);
    expect(m16Calls).toBe(0);
    expect(m17Calls).toBe(0);
  });

  test('dept_supervisor and district_admin access M18 live predictions; existing /gov/intelligence works', async ({
    page,
  }) => {
    let predExplainCalls = 0;
    let m16Calls = 0;
    let m17Calls = 0;

    await page.route(PRED_OVERVIEW_PATH, async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(makeOverview(false)),
      });
    });
    await page.route(PRED_EXPLAIN_PATH, async (route) => {
      predExplainCalls += 1;
      await route.abort();
    });
    await page.route(M16_PATH, async (route) => {
      m16Calls += 1;
      await route.abort();
    });
    await page.route(M17_PATH, async (route) => {
      m17Calls += 1;
      await route.abort();
    });

    // Supervisor
    await signInAsDemoRole(page, 'dept_supervisor');
    await page.goto('/gov/ai');
    await expect(page.getByRole('heading', { name: 'Advisory Predictive Intelligence' })).toBeVisible();
    await expect(page.getByRole('link', { name: /Open Intelligence Dashboard/i })).toBeVisible();
    expect(predExplainCalls).toBe(0);
    expect(m16Calls).toBe(0);
    expect(m17Calls).toBe(0);

    // Existing /gov/intelligence route remains accessible and functional
    await page.getByRole('link', { name: /Open Intelligence Dashboard/i }).click();
    await expect(page).toHaveURL(/\/gov\/intelligence$/);
    await expect(page.getByRole('heading', { name: 'Civic Intelligence Dashboard' })).toBeVisible();
    await expect(page.getByRole('heading', { name: 'Advisory Predictive Intelligence' })).toBeVisible();

    // District admin
    await page.getByRole('button', { name: 'Sign out' }).click();
    await signInAsDemoRole(page, 'district_admin');
    await page.goto('/gov/ai');
    await expect(page.getByRole('button', { name: 'Open Civic Assistant' })).toBeVisible();
    await expect(page.getByRole('heading', { name: 'Advisory Predictive Intelligence' })).toBeVisible();
    expect(predExplainCalls).toBe(0);
  });

  test('platform_admin sees redacted governance notice and API health loading/healthy/unavailable states', async ({
    page,
  }) => {
    await page.route(PRED_OVERVIEW_PATH, async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(makeOverview(true)),
      });
    });

    // 1. Delayed healthy response verifies loading -> reachable
    let releaseHealth!: () => void;
    const gate = new Promise<void>((resolve) => {
      releaseHealth = resolve;
    });
    await page.route(HEALTH_PATH, async (route) => {
      await gate;
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          status: 'ok',
          service: 'JanaSetu API',
          version: '0.3.0',
          environment: 'test',
          timestamp: '2026-12-26T12:00:00Z',
          integrations: {
            database_configured: true,
            supabase_auth_configured: true,
            supabase_es256_jwks_configured: true,
            supabase_legacy_hs256_configured: false,
            demo_auth_enabled: true,
          },
          disclaimer: 'Simulated academic prototype.',
        }),
      });
    });

    await signInAsDemoRole(page, 'platform_admin');
    await page.goto('/gov/ai');
    await expect(page.getByText('Checking backend API reachability...')).toBeVisible();
    await expect(page.getByText('Redacted View', { exact: true })).toBeVisible();
    await expect(page.getByText('Redacted Access', { exact: true })).toBeVisible();

    releaseHealth();
    await expect(page.getByText('API reachable', { exact: true })).toBeVisible();
    await expect(page.getByText('Version 0.3.0')).toBeVisible();

    // 2. Unavailable health state renders safe error banner without crashing
    await page.unroute(HEALTH_PATH);
    await page.route(HEALTH_PATH, async (route) => {
      await route.fulfill({ status: 503, contentType: 'application/json', body: '{}' });
    });
    await page.goto('/gov/ai');
    await expect(page.getByText('Backend API unreachable', { exact: true })).toBeVisible();
    await expect(page.getByRole('heading', { name: 'AI Capabilities Overview' })).toBeVisible();
  });

  test('switches English -> Tamil and verifies zero horizontal overflow at 1280px, 768px, and 360px', async ({
    page,
  }) => {
    await page.route(PRED_OVERVIEW_PATH, async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(makeOverview(false)),
      });
    });

    await page.setViewportSize({ width: 1280, height: 800 });
    await signInAsDemoRole(page, 'district_admin');
    await page.goto('/gov/ai');

    for (const width of [1280, 768, 360]) {
      await page.setViewportSize({ width, height: 800 });
      await expectNoHorizontalOverflow(page, `/gov/ai (en) @ ${width}px`);
    }

    await page.setViewportSize({ width: 1280, height: 800 });
    await page.getByRole('button', { name: 'தமிழ்' }).click();
    await expect(page.locator('html')).toHaveAttribute('lang', 'ta');

    try {
      await expect(page.getByRole('heading', { name: 'AI மையம்', exact: true })).toBeVisible();
      await expect(page.getByRole('button', { name: 'குடிமை உதவியாளரைத் திற' })).toBeVisible();

      for (const width of [1280, 768, 360]) {
        await page.setViewportSize({ width, height: 800 });
        await expectNoHorizontalOverflow(page, `/gov/ai (ta) @ ${width}px`);
      }
    } finally {
      await page.setViewportSize({ width: 1280, height: 800 });
      await page.getByRole('button', { name: 'English' }).click();
      await expect(page.locator('html')).toHaveAttribute('lang', 'en');
    }
  });
});
