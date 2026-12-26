import { expect, test, type Page } from '@playwright/test';
import { expectNoHorizontalOverflow, signInAsDemoRole } from './fixtures/test-helpers';
import type {
  PredictionNarrativeOut,
  PredictionOverviewOut,
} from '../src/types/prediction';

const OVERVIEW_PATH = '**/api/v1/gov/intelligence/predictions/overview**';
const EXPLAIN_PATH = '**/api/v1/gov/intelligence/predictions/explain**';

function makeSufficientOverview(overrides?: Partial<PredictionOverviewOut>): PredictionOverviewOut {
  return {
    window_days: 56,
    forecast_days: 30,
    is_advisory: true,
    read_only: true,
    methodology_version: 'civic_prediction_v1',
    is_platform_admin_redacted: false,
    data_sufficiency: {
      status: 'sufficient_data',
      total_issues: 24,
      active_weeks: 6,
      historical_span_days: 49.0,
      min_issues_required: 5,
      min_active_weeks_required: 2,
      seasonal_analysis_available: false,
      seasonal_min_days_required: 365,
      reason: 'Sufficient sample for short-horizon statistical trend projection.',
    },
    weekly_trends: [
      {
        week_label: 'W1 (Nov 02)',
        window_start: '2026-11-02T00:00:00Z',
        window_end: '2026-11-09T00:00:00Z',
        issue_count: 3,
        open_count: 1,
        resolved_or_closed_count: 2,
        safety_hazard_count: 1,
      },
      {
        week_label: 'W2 (Nov 09)',
        window_start: '2026-11-09T00:00:00Z',
        window_end: '2026-11-16T00:00:00Z',
        issue_count: 4,
        open_count: 2,
        resolved_or_closed_count: 2,
        safety_hazard_count: 1,
      },
      {
        week_label: 'W3 (Nov 16)',
        window_start: '2026-11-16T00:00:00Z',
        window_end: '2026-11-23T00:00:00Z',
        issue_count: 5,
        open_count: 2,
        resolved_or_closed_count: 3,
        safety_hazard_count: 2,
      },
      {
        week_label: 'W4 (Nov 23)',
        window_start: '2026-11-23T00:00:00Z',
        window_end: '2026-11-30T00:00:00Z',
        issue_count: 6,
        open_count: 3,
        resolved_or_closed_count: 3,
        safety_hazard_count: 2,
      },
      {
        week_label: 'W5 (Nov 30)',
        window_start: '2026-11-30T00:00:00Z',
        window_end: '2026-12-07T00:00:00Z',
        issue_count: 3,
        open_count: 2,
        resolved_or_closed_count: 1,
        safety_hazard_count: 1,
      },
      {
        week_label: 'W6 (Dec 07)',
        window_start: '2026-12-07T00:00:00Z',
        window_end: '2026-12-14T00:00:00Z',
        issue_count: 3,
        open_count: 1,
        resolved_or_closed_count: 2,
        safety_hazard_count: 0,
      },
    ],
    volume_projection: {
      forecast_days: 30,
      weekly_velocity_recent: 4.0,
      weekly_velocity_previous: 3.0,
      velocity_change_pct: 33.3,
      moving_average_weekly: 4.2,
      linear_slope_per_week: 0.45,
      projected_next_period: { low: 14.0, mid: 18.0, high: 23.0 },
      confidence_tier: 'medium',
      method_note: 'Blended moving average and damped linear trend over observed UTC buckets.',
    },
    hotspot_risks: [
      {
        region_id: '30000000-0000-0000-0000-000000000007',
        region_code: 'CBE-W01',
        region_name: 'Ward W01 — RS Puram',
        category_code: 'ROAD_DAMAGE',
        category_name: 'Road Damage & Potholes',
        risk_score: 72.5,
        risk_level: 'high',
        classification: 'statistical_heuristic',
        observed_issues: 9,
        unresolved_issues: 4,
        safety_hazard_issues: 3,
        disputed_or_reopened_issues: 1,
        recurring_cluster_count: 2,
        factors: [
          {
            factor_key: 'volume_share',
            label: 'Observed Volume Share',
            raw_value: 9,
            normalized_value: 0.75,
            weight: 0.3,
            contribution: 22.5,
            explanation: 'Higher share of scoped issues within the 56-day window.',
          },
          {
            factor_key: 'safety_ratio',
            label: 'Safety Hazard Ratio',
            raw_value: 0.33,
            normalized_value: 0.67,
            weight: 0.25,
            contribution: 16.8,
            explanation: 'One-third of issues carry a citizen safety-hazard flag.',
          },
        ],
      },
    ],
    category_risks: [
      {
        category_code: 'ROAD_DAMAGE',
        category_name: 'Road Damage & Potholes',
        observed_issues: 12,
        recent_velocity_per_week: 2.0,
        previous_velocity_per_week: 1.0,
        velocity_change_pct: 100.0,
        unresolved_issues: 5,
        safety_hazard_ratio: 0.25,
        risk_score: 68.0,
        risk_level: 'elevated',
        factors: [
          {
            factor_key: 'velocity_growth',
            label: 'Velocity Growth',
            raw_value: 100.0,
            normalized_value: 0.8,
            weight: 0.3,
            contribution: 24.0,
            explanation: 'Recent weekly filing rate doubled compared with previous window.',
          },
        ],
      },
    ],
    asset_watchlist: [
      {
        asset_id: '70000000-0000-0000-0000-000000000001',
        asset_code: 'AST-CBE-RD-01',
        asset_type: 'arterial_road',
        name_en: 'DB Road Arterial Stretch',
        region_name: 'Ward W01 — RS Puram',
        condition_status: 'needs_inspection',
        is_simulated: true,
        watch_score: 64.0,
        risk_level: 'elevated',
        recurring_issue_count: 3,
        unresolved_issue_count: 2,
        disputed_or_reopened_count: 1,
        factors: [
          {
            factor_key: 'recurring_count',
            label: 'Recurring Issue History',
            raw_value: 3,
            normalized_value: 0.6,
            weight: 0.4,
            contribution: 24.0,
            explanation: 'Three recurring civic issues linked to this asset.',
          },
        ],
      },
    ],
    preventive_priorities: [
      {
        priority_id: 'prio-hotspot-1',
        priority_level: 'high',
        recommendation_category: 'hotspot_monitoring',
        reference_label: 'Ward W01 — RS Puram · Road Damage & Potholes',
        related_risk_score: 72.5,
        title: 'Monitor Ward W01 road-damage concentration',
        explanation: 'Elevated heuristic score driven by unresolved backlog and safety flags.',
        supporting_indicators: ['9 observed', '4 unresolved', '3 safety flags'],
        suggested_action: 'Schedule advisory ward inspection review with Roads Engineering.',
      },
    ],
    heuristic_weights_documented: {
      volume_share: 0.3,
      unresolved_ratio: 0.2,
      safety_ratio: 0.25,
      dispute_reopen: 0.15,
      recurring_cluster: 0.1,
    },
    is_simulated_data_notice: 'Simulated demonstration data — Coimbatore pilot environment.',
    correlation_notice:
      'Statistical heuristic indicators reflect historical correlation only and do not establish causation.',
    disclaimer:
      'All projections and risk scores are advisory, read-only estimates and require human verification.',
    ...overrides,
  };
}

function makeInsufficientOverview(): PredictionOverviewOut {
  return makeSufficientOverview({
    data_sufficiency: {
      status: 'insufficient_data',
      total_issues: 2,
      active_weeks: 1,
      historical_span_days: 3.0,
      min_issues_required: 5,
      min_active_weeks_required: 2,
      seasonal_analysis_available: false,
      seasonal_min_days_required: 365,
      reason: 'Only 2 issues across 1 active week (minimum 5 issues across 2 weeks required).',
    },
    volume_projection: {
      forecast_days: 30,
      weekly_velocity_recent: 0.5,
      weekly_velocity_previous: 0.0,
      velocity_change_pct: null,
      moving_average_weekly: null,
      linear_slope_per_week: null,
      projected_next_period: null,
      confidence_tier: 'insufficient',
      method_note: 'Projection withheld due to insufficient historical data.',
    },
    hotspot_risks: [],
    category_risks: [],
    asset_watchlist: [],
    preventive_priorities: [
      {
        priority_id: 'prio-data-1',
        priority_level: 'low',
        recommendation_category: 'data_collection',
        reference_label: 'Scoped Dataset',
        related_risk_score: null,
        title: 'Continue collecting historical issue observations',
        explanation: 'More active weeks are needed before reliable short-horizon projections apply.',
        supporting_indicators: ['2/5 issues', '1/2 active weeks'],
        suggested_action: 'Re-run predictive overview once additional weekly observations accumulate.',
      },
    ],
  });
}

function makeEnglishNarrative(
  sourceMode: 'llm' | 'rule_based_fallback' = 'llm'
): PredictionNarrativeOut {
  return {
    is_advisory: true,
    read_only: true,
    methodology_version: 'civic_prediction_v1',
    data_sufficiency: makeSufficientOverview().data_sufficiency,
    language: 'en',
    summary:
      sourceMode === 'llm'
        ? 'Advisory summary: Ward W01 shows elevated road-damage volume with 14–23 projected issues over the next 30 days.'
        : 'Deterministic fallback summary: 24 historical issues observed; advisory 30-day range is 14.0 to 23.0.',
    key_observations: [
      'Recent weekly velocity rose by 33.3% compared with the prior period.',
      'Road Damage & Potholes leads the heuristic risk list at 72.5/100.',
    ],
    recommended_focus: [
      'Review unresolved road-damage backlog in Ward W01.',
      'Verify DB Road Arterial Stretch inspection schedule.',
    ],
    source_mode: sourceMode,
    fallback_reason: sourceMode === 'rule_based_fallback' ? 'AI_NOT_CONFIGURED' : null,
    model: sourceMode === 'llm' ? 'gemini-2.5-flash' : null,
    is_simulated_data_notice: 'Simulated demonstration data — Coimbatore pilot environment.',
    correlation_notice:
      'Statistical heuristic indicators reflect historical correlation only and do not establish causation.',
    disclaimer:
      'All projections and risk scores are advisory, read-only estimates and require human verification.',
  };
}

function makeTamilNarrative(): PredictionNarrativeOut {
  return {
    is_advisory: true,
    read_only: true,
    methodology_version: 'civic_prediction_v1',
    data_sufficiency: makeSufficientOverview().data_sufficiency,
    language: 'ta',
    summary:
      'ஆலோசனைச் சுருக்கம்: அடுத்த 30 நாட்களில் 14 முதல் 23 புகார்கள் வரை பதிவாக வாய்ப்புள்ளது.',
    key_observations: ['வார்டு W01 பகுதியில் சாலைச் சேதப் புகார்கள் அதிகமாக உள்ளன.'],
    recommended_focus: ['DB சாலைப் பகுதியின் பராமரிப்பு ஆய்வுக்கு முன்னுரிமை அளிக்கவும்.'],
    source_mode: 'llm',
    fallback_reason: null,
    model: 'gemini-2.5-flash',
    is_simulated_data_notice: 'மாதிரித் தரவு — கோயம்புத்தூர் சோதனைச் சூழல்.',
    correlation_notice: 'புள்ளிவிவரக் குறிப்புகள் தொடர்பைக் காட்டுகின்றன; காரணத்தை நிரூபிக்கவில்லை.',
    disclaimer: 'அனைத்துக் கணிப்புகளும் ஆலோசனை மட்டுமே; மனித சரிபார்ப்பு அவசியம்.',
  };
}

async function openGovIntelligenceAsDistrictAdmin(page: Page): Promise<void> {
  await signInAsDemoRole(page, 'district_admin');
  await page.goto('/gov/intelligence');
  await expect(
    page.getByRole('heading', { name: 'Civic Intelligence Dashboard' })
  ).toBeVisible();
}

test.describe('Module 18 — AI Civic Prediction & Hotspot Intelligence', () => {
  test('authorized district_admin sees existing descriptive sections and predictive overview without auto-calling explain', async ({
    page,
  }) => {
    let overviewCalls = 0;
    let explainCalls = 0;
    let lastOverviewUrl = '';

    await page.route(OVERVIEW_PATH, async (route) => {
      overviewCalls += 1;
      lastOverviewUrl = route.request().url();
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(makeSufficientOverview()),
      });
    });

    await page.route(EXPLAIN_PATH, async (route) => {
      explainCalls += 1;
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(makeEnglishNarrative('llm')),
      });
    });

    await page.setViewportSize({ width: 1280, height: 800 });
    await openGovIntelligenceAsDistrictAdmin(page);

    // Existing descriptive intelligence sections remain intact
    await expect(page.getByRole('heading', { name: 'Issue Status Distribution' })).toBeVisible();
    await expect(page.getByRole('heading', { name: /Observed Civic Hotspots/i })).toBeVisible();
    await expect(
      page.getByRole('heading', { name: /Simulated Infrastructure Asset Registry/i })
    ).toBeVisible();

    // Prediction overview rendered cleanly
    const section = page.getByRole('region', { name: 'Advisory Predictive Intelligence' });
    await expect(section).toBeVisible();
    await expect(section.getByText('civic_prediction_v1')).toBeVisible();
    await expect(section.getByText('Sufficient data')).toBeVisible();
    expect(overviewCalls).toBeGreaterThanOrEqual(1);
    expect(lastOverviewUrl).toContain('window_days=56');
    expect(lastOverviewUrl).toContain('forecast_days=30');

    // Historical trend chart and separate forecast band
    await expect(section.getByRole('heading', { name: /Observed Weekly Issue Trends/i })).toBeVisible();
    await expect(section.getByRole('heading', { name: /Advisory Volume Projection/i })).toBeVisible();
    await expect(section.getByText('14.0')).toBeVisible();
    await expect(section.getByText('18.0')).toBeVisible();
    await expect(section.getByText('23.0')).toBeVisible();
    await expect(section.getByText('Medium confidence')).toBeVisible();

    // Hotspot risk card + factor breakdown expansion
    await expect(section.getByText('Statistical Heuristic', { exact: true })).toBeVisible();
    await expect(section.getByText(/Ward W01 — RS Puram — Road Damage & Potholes/)).toBeVisible();
    await section.getByText('View scoring factors (2)').first().click();
    await expect(section.getByText('Observed Volume Share')).toBeVisible();
    await expect(section.getByText('22.5')).toBeVisible();

    // Category risk card
    await expect(section.getByRole('heading', { name: /Category Risk & Velocity/i })).toBeVisible();
    await expect(section.getByText('+100.0%')).toBeVisible();

    // Asset watchlist exposes zero coordinates
    await expect(section.getByRole('heading', { name: /Infrastructure Asset Watchlist/i })).toBeVisible();
    await expect(section.getByText('DB Road Arterial Stretch')).toBeVisible();
    await expect(section.getByText('AST-CBE-RD-01')).toBeVisible();
    const sectionText = await section.innerText();
    expect(sectionText).not.toMatch(/11\.\d{3,}/);
    expect(sectionText).not.toMatch(/76\.\d{3,}/);

    // Preventive priorities are strictly advisory/read-only
    await expect(section.getByText('Monitor Ward W01 road-damage concentration')).toBeVisible();
    await expect(section.getByRole('button', { name: /assign|resolve|approve|delete|create/i })).toHaveCount(0);

    // Explain endpoint is NEVER auto-called on mount
    expect(explainCalls).toBe(0);

    // Changing window triggers updated overview query without auto-calling explain
    await section.getByLabel('Historical Window').selectOption('84');
    await expect.poll(() => lastOverviewUrl).toContain('window_days=84');
    expect(explainCalls).toBe(0);

    // Opt-in English LLM summary
    await section.getByRole('button', { name: 'Generate AI Summary' }).click();
    await expect(section.getByText('AI-Assisted Summary')).toBeVisible();
    await expect(section.getByText(/Ward W01 shows elevated road-damage volume/)).toBeVisible();
    await expect(section.getByText(/gemini-2\.5-flash/)).toBeVisible();
    expect(explainCalls).toBe(1);
  });

  test('renders honest insufficient_data state with null projections withheld', async ({ page }) => {
    await page.route(OVERVIEW_PATH, async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(makeInsufficientOverview()),
      });
    });

    await openGovIntelligenceAsDistrictAdmin(page);
    const section = page.getByRole('region', { name: 'Advisory Predictive Intelligence' });
    await expect(section.getByText('Insufficient historical data for volume projection')).toBeVisible();
    await expect(section.getByText(/Only 2 issues across 1 active week/)).toBeVisible();
    await expect(section.getByText('Not available').first()).toBeVisible();
    await expect(section.getByText('Continue collecting historical issue observations')).toBeVisible();
  });

  test('shows rule-based fallback badge and reason when live AI is unavailable', async ({ page }) => {
    await page.route(OVERVIEW_PATH, async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(makeSufficientOverview()),
      });
    });
    await page.route(EXPLAIN_PATH, async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(makeEnglishNarrative('rule_based_fallback')),
      });
    });

    await openGovIntelligenceAsDistrictAdmin(page);
    const section = page.getByRole('region', { name: 'Advisory Predictive Intelligence' });
    await section.getByRole('button', { name: 'Generate AI Summary' }).click();
    await expect(section.getByText('Rule-Based Fallback')).toBeVisible();
    await expect(section.getByText(/AI_NOT_CONFIGURED/)).toBeVisible();
    await expect(section.getByText(/Deterministic fallback summary/)).toBeVisible();
  });

  test('handles overview API error and 429 rate limit retry message safely', async ({ page }) => {
    let failOverview = true;
    await page.route(OVERVIEW_PATH, async (route) => {
      if (failOverview) {
        await route.fulfill({
          status: 500,
          contentType: 'application/json',
          body: JSON.stringify({
            error: { code: 'INTERNAL_ERROR', message: 'Boom stack trace should not show' },
          }),
        });
        return;
      }
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(makeSufficientOverview()),
      });
    });

    await page.route(EXPLAIN_PATH, async (route) => {
      await route.fulfill({
        status: 429,
        contentType: 'application/json',
        body: JSON.stringify({
          error: {
            code: 'RATE_LIMITED',
            message: 'Too many requests',
            details: { retry_after_seconds: 45 },
          },
        }),
      });
    });

    await openGovIntelligenceAsDistrictAdmin(page);
    const section = page.getByRole('region', { name: 'Advisory Predictive Intelligence' });
    await expect(section.getByText('Predictive intelligence unavailable')).toBeVisible();
    await expect(section.getByText(/temporarily unavailable/i)).toBeVisible();
    await expect(section.getByText(/stack trace/i)).toHaveCount(0);

    // Existing descriptive sections still render despite prediction error
    await expect(page.getByRole('heading', { name: 'Issue Status Distribution' })).toBeVisible();

    // Retry succeeds
    failOverview = false;
    await section.getByRole('button', { name: 'Try Again' }).click();
    await expect(section.getByText('Sufficient data')).toBeVisible();

    // 429 rate limit displays wait duration clearly
    await section.getByRole('button', { name: 'Generate AI Summary' }).click();
    await expect(section.getByText(/45 seconds/)).toBeVisible();
  });

  test('switches English -> Tamil, generates Tamil narrative, and checks responsive viewports', async ({
    page,
  }) => {
    let lastExplainLang = '';
    await page.route(OVERVIEW_PATH, async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(makeSufficientOverview()),
      });
    });
    await page.route(EXPLAIN_PATH, async (route) => {
      const body = route.request().postDataJSON() as { language?: string };
      lastExplainLang = body.language || '';
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(makeTamilNarrative()),
      });
    });

    await page.setViewportSize({ width: 1280, height: 800 });
    await openGovIntelligenceAsDistrictAdmin(page);

    await page.getByRole('button', { name: 'தமிழ்' }).click();
    await expect(page.locator('html')).toHaveAttribute('lang', 'ta');

    try {
      const taSection = page.getByRole('region', { name: 'ஆலோசனை முன்கணிப்பு நுண்ணறிவு' });
      await expect(taSection).toBeVisible();

      // Opt-in Tamil AI narrative
      await taSection.getByRole('button', { name: 'AI சுருக்கத்தை உருவாக்கு' }).click();
      await expect.poll(() => lastExplainLang).toBe('ta');
      await expect(taSection.getByText(/ஆலோசனைச் சுருக்கம்: அடுத்த 30 நாட்களில்/)).toBeVisible();

      // Zero horizontal overflow at 1280px, 768px, 360px
      for (const width of [1280, 768, 360]) {
        await page.setViewportSize({ width, height: 800 });
        await expectNoHorizontalOverflow(page, `/gov/intelligence (ta) @ ${width}px`);
      }
    } finally {
      // Restore English on the isolated E2E district_admin user
      await page.setViewportSize({ width: 1280, height: 800 });
      await page.getByRole('button', { name: 'English' }).click();
      await expect(page.locator('html')).toHaveAttribute('lang', 'en');
    }
  });
});
