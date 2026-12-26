import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  Bar,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  AlertTriangle,
  BarChart3,
  Cpu,
  Flame,
  Info,
  Loader2,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  TrendingUp,
} from 'lucide-react';
import { Badge } from './Badge';
import { Button } from './Button';
import { Card, CardContent, CardHeader } from './Card';
import { ErrorBanner, LoadingState } from './FeedbackStates';
import { useLanguage } from '../contexts/LanguageContext';
import {
  explainPredictions,
  fetchPredictionOverview,
  formatPredictionError,
  type PredictionFriendlyError,
} from '../services/predictionService';
import type {
  ConfidenceTier,
  PredictionLanguage,
  PredictionNarrativeOut,
  PredictionOverviewOut,
  PriorityCue,
  RecommendationCategory,
  RiskFactorOut,
  RiskLevel,
} from '../types/prediction';

const WINDOW_OPTIONS = [28, 56, 84, 112] as const;
const FORECAST_OPTIONS = [7, 14, 30, 60, 90] as const;

type BadgeTone = 'navy' | 'teal' | 'saffron' | 'slate' | 'red' | 'blue';

function getRiskTone(level: RiskLevel): BadgeTone {
  switch (level) {
    case 'high':
      return 'red';
    case 'elevated':
    case 'medium':
      return 'saffron';
    case 'low':
      return 'teal';
    case 'insufficient':
    default:
      return 'slate';
  }
}

function getPriorityTone(level: PriorityCue): BadgeTone {
  switch (level) {
    case 'critical':
      return 'red';
    case 'high':
      return 'saffron';
    case 'medium':
      return 'blue';
    case 'low':
    default:
      return 'slate';
  }
}

function getConfidenceTone(tier: ConfidenceTier): BadgeTone {
  switch (tier) {
    case 'high':
      return 'teal';
    case 'medium':
      return 'blue';
    case 'low':
      return 'saffron';
    case 'insufficient':
    default:
      return 'slate';
  }
}

function fmtNum(val: number | null | undefined, digits = 1): string {
  if (typeof val !== 'number' || Number.isNaN(val)) return '—';
  return val.toFixed(digits);
}

function fmtSignedPct(val: number | null | undefined): string {
  if (typeof val !== 'number' || Number.isNaN(val)) return '—';
  const sign = val > 0 ? '+' : '';
  return `${sign}${val.toFixed(1)}%`;
}

function fmtRatioPct(val: number | null | undefined): string {
  if (typeof val !== 'number' || Number.isNaN(val)) return '—';
  return `${(val * 100).toFixed(1)}%`;
}

interface FactorBreakdownProps {
  factors: RiskFactorOut[];
  toggleLabel: string;
  factorColumn: string;
  rawColumn: string;
  weightColumn: string;
  contributionColumn: string;
}

const FactorBreakdown: React.FC<FactorBreakdownProps> = ({
  factors,
  toggleLabel,
  factorColumn,
  rawColumn,
  weightColumn,
  contributionColumn,
}) => {
  if (factors.length === 0) return null;
  return (
    <details className="mt-2 rounded-lg border border-navy-100 bg-white/90 text-[11px]">
      <summary className="cursor-pointer px-3 py-2 font-medium text-navy-700 hover:text-navy-900">
        {toggleLabel}
      </summary>
      <div className="overflow-x-auto border-t border-navy-100">
        <table className="w-full text-left">
          <thead className="bg-navy-50 text-navy-700">
            <tr>
              <th className="px-3 py-1.5 font-semibold">{factorColumn}</th>
              <th className="px-3 py-1.5 font-semibold text-right">{rawColumn}</th>
              <th className="px-3 py-1.5 font-semibold text-right">{weightColumn}</th>
              <th className="px-3 py-1.5 font-semibold text-right">{contributionColumn}</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-navy-100">
            {factors.map((f) => (
              <tr key={f.factor_key}>
                <td className="px-3 py-1.5 text-navy-800 [overflow-wrap:anywhere]">
                  <span className="font-medium block">{f.label}</span>
                  <span className="text-[10px] text-navy-500">{f.explanation}</span>
                </td>
                <td className="px-3 py-1.5 text-right font-mono text-navy-700 whitespace-nowrap">
                  {fmtNum(f.raw_value, 2)}
                </td>
                <td className="px-3 py-1.5 text-right font-mono text-navy-700 whitespace-nowrap">
                  {Math.round(f.weight * 100)}%
                </td>
                <td className="px-3 py-1.5 text-right font-mono font-semibold text-navy-900 whitespace-nowrap">
                  {fmtNum(f.contribution, 1)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  );
};

interface NarrativeContextKey {
  language: PredictionLanguage;
  windowDays: number;
  forecastDays: number;
}

export const CivicPredictionSection: React.FC = () => {
  const { language, t } = useLanguage();

  const [windowDays, setWindowDays] = useState<number>(56);
  const [forecastDays, setForecastDays] = useState<number>(30);

  const [overview, setOverview] = useState<PredictionOverviewOut | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<PredictionFriendlyError | null>(null);

  const [narrative, setNarrative] = useState<PredictionNarrativeOut | null>(null);
  const [narrativeContext, setNarrativeContext] = useState<NarrativeContextKey | null>(null);
  const [narrativeLoading, setNarrativeLoading] = useState<boolean>(false);
  const [narrativeError, setNarrativeError] = useState<PredictionFriendlyError | null>(null);

  const overviewSeqRef = useRef<number>(0);
  const overviewAbortRef = useRef<AbortController | null>(null);
  const narrativeSeqRef = useRef<number>(0);
  const narrativeAbortRef = useRef<AbortController | null>(null);

  const getRiskLabel = useCallback(
    (level: RiskLevel): string => {
      switch (level) {
        case 'high':
          return t('prediction.riskHigh');
        case 'elevated':
          return t('prediction.riskElevated');
        case 'medium':
          return t('prediction.riskMedium');
        case 'low':
          return t('prediction.riskLow');
        case 'insufficient':
        default:
          return t('prediction.riskInsufficient');
      }
    },
    [t]
  );

  const getPriorityLabel = useCallback(
    (level: PriorityCue): string => {
      switch (level) {
        case 'critical':
          return t('prediction.priorityCritical');
        case 'high':
          return t('prediction.priorityHigh');
        case 'medium':
          return t('prediction.priorityMedium');
        case 'low':
        default:
          return t('prediction.priorityLow');
      }
    },
    [t]
  );

  const getConfidenceLabel = useCallback(
    (tier: ConfidenceTier): string => {
      switch (tier) {
        case 'high':
          return t('prediction.confidenceHigh');
        case 'medium':
          return t('prediction.confidenceMedium');
        case 'low':
          return t('prediction.confidenceLow');
        case 'insufficient':
        default:
          return t('prediction.confidenceInsufficient');
      }
    },
    [t]
  );

  const getRecommendationLabel = useCallback(
    (cat: RecommendationCategory): string => {
      switch (cat) {
        case 'hotspot_monitoring':
          return t('prediction.recHotspotMonitoring');
        case 'category_surge':
          return t('prediction.recCategorySurge');
        case 'asset_preventive_maintenance':
          return t('prediction.recAssetMaintenance');
        case 'backlog_intervention':
          return t('prediction.recBacklogIntervention');
        case 'data_collection':
        default:
          return t('prediction.recDataCollection');
      }
    },
    [t]
  );

  const loadOverview = useCallback(async () => {
    overviewAbortRef.current?.abort();
    const controller = new AbortController();
    overviewAbortRef.current = controller;
    const seq = ++overviewSeqRef.current;

    setLoading(true);
    setError(null);

    try {
      const data = await fetchPredictionOverview(
        { window_days: windowDays, forecast_days: forecastDays },
        controller.signal
      );
      if (seq !== overviewSeqRef.current) return;
      setOverview(data);
    } catch (err: unknown) {
      if (err instanceof DOMException && err.name === 'AbortError') return;
      if (seq !== overviewSeqRef.current) return;
      setError(formatPredictionError(err, language));
      setOverview(null);
    } finally {
      if (seq === overviewSeqRef.current) {
        setLoading(false);
      }
    }
  }, [windowDays, forecastDays, language]);

  useEffect(() => {
    void loadOverview();
    return () => {
      overviewAbortRef.current?.abort();
    };
  }, [loadOverview]);

  useEffect(() => {
    return () => {
      narrativeAbortRef.current?.abort();
    };
  }, []);

  const handleGenerateNarrative = useCallback(async () => {
    if (narrativeLoading) return;

    narrativeAbortRef.current?.abort();
    const controller = new AbortController();
    narrativeAbortRef.current = controller;
    const seq = ++narrativeSeqRef.current;

    const reqLang: PredictionLanguage = language;
    const reqWindow = windowDays;
    const reqForecast = forecastDays;

    setNarrativeLoading(true);
    setNarrativeError(null);

    try {
      const result = await explainPredictions(
        {
          language: reqLang,
          window_days: reqWindow,
          forecast_days: reqForecast,
        },
        controller.signal
      );
      if (seq !== narrativeSeqRef.current) return;
      setNarrative(result);
      setNarrativeContext({
        language: reqLang,
        windowDays: reqWindow,
        forecastDays: reqForecast,
      });
    } catch (err: unknown) {
      if (err instanceof DOMException && err.name === 'AbortError') return;
      if (seq !== narrativeSeqRef.current) return;
      setNarrativeError(formatPredictionError(err, reqLang));
    } finally {
      if (seq === narrativeSeqRef.current) {
        setNarrativeLoading(false);
      }
    }
  }, [narrativeLoading, language, windowDays, forecastDays]);

  const isNarrativeStale =
    narrative !== null &&
    narrativeContext !== null &&
    (narrativeContext.language !== language ||
      narrativeContext.windowDays !== windowDays ||
      narrativeContext.forecastDays !== forecastDays);

  const isInsufficient = overview?.data_sufficiency.status === 'insufficient_data';
  const projectionBand = overview?.volume_projection.projected_next_period ?? null;
  const maxBandVal =
    projectionBand && projectionBand.high > 0 ? projectionBand.high * 1.15 : 1;

  return (
    <section
      aria-labelledby="advisory-predictive-intelligence-heading"
      className="mt-8 pt-6 border-t border-navy-200 space-y-5 overflow-x-hidden"
    >
      {/* Header & Controls */}
      <div className="flex flex-col lg:flex-row lg:items-start lg:justify-between gap-4">
        <div className="space-y-1.5 min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <h2
              id="advisory-predictive-intelligence-heading"
              className="text-lg font-bold text-navy-900 flex items-center gap-2 [overflow-wrap:anywhere]"
            >
              <TrendingUp className="w-5 h-5 text-civicteal-600 shrink-0" aria-hidden="true" />
              {t('prediction.sectionTitle')}
            </h2>
            <Badge tone="blue">{t('prediction.advisoryBadge')}</Badge>
            <Badge tone="slate">{t('prediction.readOnlyBadge')}</Badge>
            {overview && (
              <Badge tone="navy">
                {t('prediction.methodologyBadge', { version: overview.methodology_version })}
              </Badge>
            )}
            {overview && (
              <Badge tone={isInsufficient ? 'saffron' : 'teal'}>
                {isInsufficient
                  ? t('prediction.insufficientBadge')
                  : t('prediction.sufficientBadge')}
              </Badge>
            )}
          </div>
          <p className="text-xs text-navy-600 max-w-3xl [overflow-wrap:anywhere]">
            {t('prediction.sectionSubtitle')}
          </p>
        </div>

        <div className="flex flex-wrap items-end gap-2.5 shrink-0">
          <label className="flex flex-col gap-1 text-[11px] font-medium text-navy-700">
            <span>{t('prediction.windowLabel')}</span>
            <select
              aria-label={t('prediction.windowLabel')}
              value={windowDays}
              onChange={(e) => setWindowDays(Number(e.target.value))}
              className="rounded-lg border border-navy-200 bg-white px-2.5 py-1.5 text-xs text-navy-900 focus:outline-none focus:ring-2 focus:ring-civicteal-500"
            >
              {WINDOW_OPTIONS.map((d) => (
                <option key={d} value={d}>
                  {t('prediction.daysOption', { days: d })}
                </option>
              ))}
            </select>
          </label>

          <label className="flex flex-col gap-1 text-[11px] font-medium text-navy-700">
            <span>{t('prediction.forecastLabel')}</span>
            <select
              aria-label={t('prediction.forecastLabel')}
              value={forecastDays}
              onChange={(e) => setForecastDays(Number(e.target.value))}
              className="rounded-lg border border-navy-200 bg-white px-2.5 py-1.5 text-xs text-navy-900 focus:outline-none focus:ring-2 focus:ring-civicteal-500"
            >
              {FORECAST_OPTIONS.map((d) => (
                <option key={d} value={d}>
                  {t('prediction.daysOption', { days: d })}
                </option>
              ))}
            </select>
          </label>

          <Button
            variant="outline"
            size="sm"
            onClick={() => void loadOverview()}
            disabled={loading}
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} aria-hidden="true" />
            {t('prediction.refreshButton')}
          </Button>
        </div>
      </div>

      {/* Loading & Error States */}
      {loading && <LoadingState label={t('prediction.loadingLabel')} />}

      {!loading && error && (
        <div className="space-y-3">
          <ErrorBanner title={t('prediction.errorTitle')} message={error.message} />
          <Button variant="outline" size="sm" onClick={() => void loadOverview()}>
            {t('prediction.retryButton')}
          </Button>
        </div>
      )}

      {!loading && !error && overview && (
        <div className="space-y-5 min-w-0">
          {/* Platform Admin Redaction Notice */}
          {overview.is_platform_admin_redacted && (
            <div className="rounded-lg border border-navy-200 bg-navy-50 px-4 py-2.5 text-xs text-navy-800 flex items-start gap-2">
              <ShieldCheck className="w-4 h-4 text-navy-700 mt-0.5 shrink-0" aria-hidden="true" />
              <span className="[overflow-wrap:anywhere]">{t('prediction.platformRedactedNotice')}</span>
            </div>
          )}

          {/* Insufficient Data Alert */}
          {isInsufficient && (
            <div
              role="status"
              className="rounded-xl border border-saffron-300 bg-saffron-50 px-4 py-3.5 text-xs text-saffron-900 flex items-start gap-2.5"
            >
              <AlertTriangle className="w-4 h-4 text-saffron-700 mt-0.5 shrink-0" aria-hidden="true" />
              <div className="space-y-1 min-w-0">
                <p className="font-semibold">{t('prediction.insufficientTitle')}</p>
                <p className="[overflow-wrap:anywhere]">{t('prediction.insufficientBody')}</p>
                <p className="font-medium text-saffron-800 [overflow-wrap:anywhere]">
                  {overview.data_sufficiency.reason}
                </p>
              </div>
            </div>
          )}

          {/* Data Sufficiency & Methodology Accordion */}
          <details className="rounded-xl border border-navy-100 bg-white px-4 py-3 text-xs text-navy-700">
            <summary className="cursor-pointer font-semibold text-navy-900 flex items-center gap-1.5">
              <Info className="w-4 h-4 text-civicteal-600 shrink-0" aria-hidden="true" />
              {t('prediction.methodologySummary')}
            </summary>
            <div className="mt-3 pt-3 border-t border-navy-100 space-y-3">
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
                <div className="rounded-lg bg-navy-50/70 p-2.5">
                  <p className="text-[11px] text-navy-500">{t('prediction.sampleSizeLabel')}</p>
                  <p className="font-mono font-bold text-navy-900">
                    {overview.data_sufficiency.total_issues} / {overview.data_sufficiency.min_issues_required}
                  </p>
                </div>
                <div className="rounded-lg bg-navy-50/70 p-2.5">
                  <p className="text-[11px] text-navy-500">{t('prediction.activeWeeksLabel')}</p>
                  <p className="font-mono font-bold text-navy-900">
                    {overview.data_sufficiency.active_weeks} /{' '}
                    {overview.data_sufficiency.min_active_weeks_required}
                  </p>
                </div>
                <div className="rounded-lg bg-navy-50/70 p-2.5">
                  <p className="text-[11px] text-navy-500">{t('prediction.historicalSpanLabel')}</p>
                  <p className="font-mono font-bold text-navy-900">
                    {fmtNum(overview.data_sufficiency.historical_span_days, 1)} {t('prediction.daysUnit')}
                  </p>
                </div>
                <div className="rounded-lg bg-navy-50/70 p-2.5">
                  <p className="text-[11px] text-navy-500">{t('prediction.seasonalLabel')}</p>
                  <p className="font-semibold text-navy-900">
                    {overview.data_sufficiency.seasonal_analysis_available
                      ? t('prediction.seasonalAvailable', {
                          days: overview.data_sufficiency.seasonal_min_days_required,
                        })
                      : t('prediction.seasonalUnavailable', {
                          days: overview.data_sufficiency.seasonal_min_days_required,
                        })}
                  </p>
                </div>
              </div>

              <div>
                <p className="font-semibold text-navy-900 mb-1.5">{t('prediction.weightsHeading')}</p>
                <div className="flex flex-wrap gap-2">
                  {Object.entries(overview.heuristic_weights_documented).map(([key, weight]) => (
                    <span
                      key={key}
                      className="rounded-md border border-navy-200 bg-navy-50 px-2 py-1 font-mono text-[11px] text-navy-800"
                    >
                      {key}: {Math.round(weight * 100)}%
                    </span>
                  ))}
                </div>
              </div>
            </div>
          </details>

          {/* Historical Weekly Trends + Separate Advisory Volume Projection */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-5 min-w-0">
            <Card className="lg:col-span-2 min-w-0">
              <CardHeader>
                <h3 className="text-sm font-semibold text-navy-900 flex items-center gap-2">
                  <BarChart3 className="w-4 h-4 text-navy-700 shrink-0" aria-hidden="true" />
                  {t('prediction.trendCardTitle')}
                </h3>
                <p className="text-xs text-navy-500 mt-0.5">{t('prediction.trendCardSubtitle')}</p>
              </CardHeader>
              <CardContent className="h-72 min-w-0" aria-label={t('prediction.trendCardTitle')}>
                {overview.weekly_trends.length === 0 ? (
                  <p className="text-xs text-navy-500 py-20 text-center">
                    {t('prediction.trendEmpty')}
                  </p>
                ) : (
                  <ResponsiveContainer width="100%" height="100%">
                    <ComposedChart data={overview.weekly_trends}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="week_label" tick={{ fontSize: 10 }} />
                      <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Legend wrapperStyle={{ fontSize: 11 }} />
                      <Bar
                        dataKey="issue_count"
                        name={t('prediction.seriesSubmitted')}
                        fill="#1e3a5f"
                        radius={[4, 4, 0, 0]}
                      />
                      <Bar
                        dataKey="safety_hazard_count"
                        name={t('prediction.seriesSafety')}
                        fill="#dc2626"
                        radius={[4, 4, 0, 0]}
                      />
                      <Line
                        type="monotone"
                        dataKey="open_count"
                        name={t('prediction.seriesOpen')}
                        stroke="#d97706"
                        strokeWidth={2}
                        dot={{ r: 3 }}
                      />
                      <Line
                        type="monotone"
                        dataKey="resolved_or_closed_count"
                        name={t('prediction.seriesResolved')}
                        stroke="#0f766e"
                        strokeWidth={2}
                        dot={{ r: 3 }}
                      />
                    </ComposedChart>
                  </ResponsiveContainer>
                )}
              </CardContent>
            </Card>

            <Card className="min-w-0 border-dashed border-civicteal-300 bg-civicteal-50/20">
              <CardHeader>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h3 className="text-sm font-semibold text-navy-900">
                    {t('prediction.projectionCardTitle')}
                  </h3>
                  <Badge tone={getConfidenceTone(overview.volume_projection.confidence_tier)}>
                    {getConfidenceLabel(overview.volume_projection.confidence_tier)}
                  </Badge>
                </div>
                <p className="text-xs text-navy-500 mt-0.5">
                  {t('prediction.projectionCardSubtitle', {
                    days: overview.volume_projection.forecast_days,
                  })}
                </p>
              </CardHeader>
              <CardContent className="space-y-4 text-xs">
                <div className="rounded-lg border border-civicteal-200 bg-white p-3 space-y-2.5">
                  <p className="font-semibold text-navy-800">
                    {t('prediction.projectionBandLabel', {
                      days: overview.volume_projection.forecast_days,
                    })}
                  </p>
                  {projectionBand ? (
                    <>
                      <div className="grid grid-cols-3 gap-2 text-center">
                        <div className="rounded-md bg-navy-50 p-2">
                          <span className="block text-[10px] text-navy-500">
                            {t('prediction.projectionLow')}
                          </span>
                          <span className="font-mono text-base font-bold text-navy-800">
                            {fmtNum(projectionBand.low, 1)}
                          </span>
                        </div>
                        <div className="rounded-md bg-civicteal-50 border border-civicteal-200 p-2">
                          <span className="block text-[10px] text-civicteal-700">
                            {t('prediction.projectionMid')}
                          </span>
                          <span className="font-mono text-base font-bold text-civicteal-800">
                            {fmtNum(projectionBand.mid, 1)}
                          </span>
                        </div>
                        <div className="rounded-md bg-saffron-50 p-2">
                          <span className="block text-[10px] text-saffron-700">
                            {t('prediction.projectionHigh')}
                          </span>
                          <span className="font-mono text-base font-bold text-saffron-800">
                            {fmtNum(projectionBand.high, 1)}
                          </span>
                        </div>
                      </div>
                      <div className="relative h-2.5 w-full rounded-full bg-navy-100 overflow-hidden">
                        <div
                          className="absolute top-0 bottom-0 rounded-full bg-civicteal-300"
                          style={{
                            left: `${Math.min(100, (projectionBand.low / maxBandVal) * 100)}%`,
                            width: `${Math.max(
                              4,
                              ((projectionBand.high - projectionBand.low) / maxBandVal) * 100
                            )}%`,
                          }}
                        />
                        <div
                          className="absolute top-0 bottom-0 w-1 bg-civicteal-800"
                          style={{
                            left: `${Math.min(98, (projectionBand.mid / maxBandVal) * 100)}%`,
                          }}
                        />
                      </div>
                      <p className="text-[11px] text-navy-500 text-right">
                        {t('prediction.projectionIssuesUnit')}
                      </p>
                    </>
                  ) : (
                    <p className="font-semibold text-saffron-800 py-2">
                      {t('prediction.notAvailable')}
                    </p>
                  )}
                </div>

                <dl className="space-y-1.5 text-[11px]">
                  <div className="flex justify-between gap-2">
                    <dt className="text-navy-600">{t('prediction.recentVelocityLabel')}</dt>
                    <dd className="font-mono font-semibold text-navy-900">
                      {fmtNum(overview.volume_projection.weekly_velocity_recent, 2)}{' '}
                      {t('prediction.perWeekUnit')}
                    </dd>
                  </div>
                  <div className="flex justify-between gap-2">
                    <dt className="text-navy-600">{t('prediction.previousVelocityLabel')}</dt>
                    <dd className="font-mono font-semibold text-navy-900">
                      {fmtNum(overview.volume_projection.weekly_velocity_previous, 2)}{' '}
                      {t('prediction.perWeekUnit')}
                    </dd>
                  </div>
                  <div className="flex justify-between gap-2">
                    <dt className="text-navy-600">{t('prediction.velocityChangeLabel')}</dt>
                    <dd className="font-mono font-semibold text-navy-900">
                      {overview.volume_projection.velocity_change_pct !== null
                        ? fmtSignedPct(overview.volume_projection.velocity_change_pct)
                        : t('prediction.notAvailable')}
                    </dd>
                  </div>
                  <div className="flex justify-between gap-2">
                    <dt className="text-navy-600">{t('prediction.movingAvgLabel')}</dt>
                    <dd className="font-mono font-semibold text-navy-900">
                      {overview.volume_projection.moving_average_weekly !== null
                        ? fmtNum(overview.volume_projection.moving_average_weekly, 2)
                        : t('prediction.notAvailable')}
                    </dd>
                  </div>
                  <div className="flex justify-between gap-2">
                    <dt className="text-navy-600">{t('prediction.linearSlopeLabel')}</dt>
                    <dd className="font-mono font-semibold text-navy-900">
                      {overview.volume_projection.linear_slope_per_week !== null
                        ? fmtNum(overview.volume_projection.linear_slope_per_week, 2)
                        : t('prediction.notAvailable')}
                    </dd>
                  </div>
                </dl>

                <p className="text-[11px] text-navy-500 border-t border-navy-100 pt-2 [overflow-wrap:anywhere]">
                  {overview.volume_projection.method_note}
                </p>
              </CardContent>
            </Card>
          </div>

          {/* Heuristic Hotspot Risk Cards */}
          <Card>
            <CardHeader>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-sm font-semibold text-navy-900 flex items-center gap-2">
                  <Flame className="w-4 h-4 text-red-600 shrink-0" aria-hidden="true" />
                  {t('prediction.hotspotsTitle')} ({overview.hotspot_risks.length})
                </h3>
                <Badge tone="navy">{t('prediction.heuristicBadge')}</Badge>
              </div>
              <p className="text-xs text-navy-500 mt-0.5">{t('prediction.hotspotsSubtitle')}</p>
            </CardHeader>
            <CardContent className="text-xs">
              {overview.hotspot_risks.length === 0 ? (
                <p className="text-navy-500 text-center py-6">{t('prediction.hotspotsEmpty')}</p>
              ) : (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  {overview.hotspot_risks.map((h) => (
                    <div
                      key={`${h.region_id}-${h.category_code}`}
                      className="rounded-lg border border-navy-100 bg-navy-50/40 p-3.5 min-w-0 space-y-2"
                    >
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <div className="min-w-0">
                          <p className="font-semibold text-navy-900 [overflow-wrap:anywhere]">
                            {h.region_name} — {h.category_name}
                          </p>
                          <p className="font-mono text-[10px] text-navy-500">
                            {h.region_code} · {h.category_code}
                          </p>
                        </div>
                        <div className="flex items-center gap-1.5 shrink-0">
                          <span className="font-mono text-sm font-bold text-navy-900">
                            {fmtNum(h.risk_score, 1)}/100
                          </span>
                          <Badge tone={getRiskTone(h.risk_level)}>
                            {getRiskLabel(h.risk_level)}
                          </Badge>
                        </div>
                      </div>
                      <div className="flex flex-wrap gap-x-3 gap-y-1 text-[11px] text-navy-700">
                        <span>
                          {t('prediction.observedLabel')}: <strong>{h.observed_issues}</strong>
                        </span>
                        <span>
                          {t('prediction.unresolvedLabel')}: <strong>{h.unresolved_issues}</strong>
                        </span>
                        <span>
                          {t('prediction.safetyLabel')}: <strong>{h.safety_hazard_issues}</strong>
                        </span>
                        <span>
                          {t('prediction.disputedLabel')}:{' '}
                          <strong>{h.disputed_or_reopened_issues}</strong>
                        </span>
                        <span>
                          {t('prediction.recurringLabel')}:{' '}
                          <strong>{h.recurring_cluster_count}</strong>
                        </span>
                      </div>
                      <FactorBreakdown
                        factors={h.factors}
                        toggleLabel={t('prediction.factorsToggle', { count: h.factors.length })}
                        factorColumn={t('prediction.factorColumn')}
                        rawColumn={t('prediction.rawColumn')}
                        weightColumn={t('prediction.weightColumn')}
                        contributionColumn={t('prediction.contributionColumn')}
                      />
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>

          {/* Category Risks */}
          <Card>
            <CardHeader>
              <h3 className="text-sm font-semibold text-navy-900">
                {t('prediction.categoriesTitle')} ({overview.category_risks.length})
              </h3>
              <p className="text-xs text-navy-500 mt-0.5">{t('prediction.categoriesSubtitle')}</p>
            </CardHeader>
            <CardContent className="text-xs">
              {overview.category_risks.length === 0 ? (
                <p className="text-navy-500 text-center py-6">{t('prediction.categoriesEmpty')}</p>
              ) : (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  {overview.category_risks.map((c) => (
                    <div
                      key={c.category_code}
                      className="rounded-lg border border-navy-100 bg-white p-3.5 min-w-0 space-y-2"
                    >
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <div className="min-w-0">
                          <p className="font-semibold text-navy-900 [overflow-wrap:anywhere]">
                            {c.category_name}
                          </p>
                          <p className="font-mono text-[10px] text-navy-500">{c.category_code}</p>
                        </div>
                        <div className="flex items-center gap-1.5 shrink-0">
                          <span className="font-mono text-sm font-bold text-navy-900">
                            {fmtNum(c.risk_score, 1)}/100
                          </span>
                          <Badge tone={getRiskTone(c.risk_level)}>
                            {getRiskLabel(c.risk_level)}
                          </Badge>
                        </div>
                      </div>
                      <div className="flex flex-wrap gap-x-3 gap-y-1 text-[11px] text-navy-700">
                        <span>
                          {t('prediction.recentPerWeekLabel')}:{' '}
                          <strong>{fmtNum(c.recent_velocity_per_week, 2)}</strong>
                        </span>
                        <span>
                          {t('prediction.prevPerWeekLabel')}:{' '}
                          <strong>{fmtNum(c.previous_velocity_per_week, 2)}</strong>
                        </span>
                        <span>
                          {t('prediction.velocityChangeLabel')}:{' '}
                          <strong>
                            {c.velocity_change_pct !== null
                              ? fmtSignedPct(c.velocity_change_pct)
                              : t('prediction.notAvailable')}
                          </strong>
                        </span>
                        <span>
                          {t('prediction.unresolvedLabel')}: <strong>{c.unresolved_issues}</strong>
                        </span>
                        <span>
                          {t('prediction.safetyRatioLabel')}:{' '}
                          <strong>
                            {c.safety_hazard_ratio !== null
                              ? fmtRatioPct(c.safety_hazard_ratio)
                              : t('prediction.notAvailable')}
                          </strong>
                        </span>
                      </div>
                      <FactorBreakdown
                        factors={c.factors}
                        toggleLabel={t('prediction.factorsToggle', { count: c.factors.length })}
                        factorColumn={t('prediction.factorColumn')}
                        rawColumn={t('prediction.rawColumn')}
                        weightColumn={t('prediction.weightColumn')}
                        contributionColumn={t('prediction.contributionColumn')}
                      />
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>

          {/* Asset Watchlist (Zero Coordinates) */}
          <Card>
            <CardHeader>
              <h3 className="text-sm font-semibold text-navy-900 flex items-center gap-2">
                <Cpu className="w-4 h-4 text-navy-700 shrink-0" aria-hidden="true" />
                {t('prediction.assetsTitle')} ({overview.asset_watchlist.length})
              </h3>
              <p className="text-xs text-navy-500 mt-0.5">{t('prediction.assetsSubtitle')}</p>
            </CardHeader>
            <CardContent className="text-xs">
              {overview.asset_watchlist.length === 0 ? (
                <p className="text-navy-500 text-center py-6">{t('prediction.assetsEmpty')}</p>
              ) : (
                <div className="space-y-3">
                  {overview.asset_watchlist.map((a) => (
                    <div
                      key={a.asset_id}
                      className="rounded-lg border border-navy-100 bg-navy-50/30 p-3.5 min-w-0 space-y-2"
                    >
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <div className="min-w-0">
                          <div className="flex flex-wrap items-center gap-1.5">
                            <p className="font-semibold text-navy-900 [overflow-wrap:anywhere]">
                              {a.name_en}
                            </p>
                            {a.is_simulated && (
                              <Badge tone="saffron">{t('prediction.simulatedBadge')}</Badge>
                            )}
                          </div>
                          <p className="text-[11px] text-navy-600 [overflow-wrap:anywhere]">
                            <span className="font-mono">{a.asset_code}</span> · {a.asset_type} ·{' '}
                            {a.region_name}
                          </p>
                        </div>
                        <div className="flex items-center gap-1.5 shrink-0">
                          <span className="font-mono text-sm font-bold text-navy-900">
                            {t('prediction.watchScoreLabel')}: {fmtNum(a.watch_score, 1)}/100
                          </span>
                          <Badge tone={getRiskTone(a.risk_level)}>
                            {getRiskLabel(a.risk_level)}
                          </Badge>
                        </div>
                      </div>
                      <div className="flex flex-wrap gap-x-3 gap-y-1 text-[11px] text-navy-700">
                        <span>
                          {t('prediction.conditionLabel')}:{' '}
                          <strong>{a.condition_status.replace(/_/g, ' ')}</strong>
                        </span>
                        <span>
                          {t('prediction.recurringLabel')}: <strong>{a.recurring_issue_count}</strong>
                        </span>
                        <span>
                          {t('prediction.unresolvedLabel')}:{' '}
                          <strong>{a.unresolved_issue_count}</strong>
                        </span>
                        <span>
                          {t('prediction.disputedLabel')}:{' '}
                          <strong>{a.disputed_or_reopened_count}</strong>
                        </span>
                      </div>
                      <FactorBreakdown
                        factors={a.factors}
                        toggleLabel={t('prediction.factorsToggle', { count: a.factors.length })}
                        factorColumn={t('prediction.factorColumn')}
                        rawColumn={t('prediction.rawColumn')}
                        weightColumn={t('prediction.weightColumn')}
                        contributionColumn={t('prediction.contributionColumn')}
                      />
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>

          {/* Preventive Priorities (Read-Only, Zero Mutation Buttons) */}
          <Card>
            <CardHeader>
              <h3 className="text-sm font-semibold text-navy-900">
                {t('prediction.prioritiesTitle')} ({overview.preventive_priorities.length})
              </h3>
              <p className="text-xs text-navy-500 mt-0.5">{t('prediction.prioritiesSubtitle')}</p>
            </CardHeader>
            <CardContent className="text-xs">
              {overview.preventive_priorities.length === 0 ? (
                <p className="text-navy-500 text-center py-6">{t('prediction.prioritiesEmpty')}</p>
              ) : (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  {overview.preventive_priorities.map((p) => (
                    <div
                      key={p.priority_id}
                      className="rounded-lg border border-saffron-200 bg-saffron-50/35 p-3.5 min-w-0 space-y-2"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <Badge tone={getPriorityTone(p.priority_level)}>
                            {getPriorityLabel(p.priority_level)}
                          </Badge>
                          <Badge tone="navy">
                            {getRecommendationLabel(p.recommendation_category)}
                          </Badge>
                        </div>
                        {p.related_risk_score !== null && (
                          <span className="font-mono text-[11px] text-navy-700">
                            {t('prediction.relatedScoreLabel', {
                              score: fmtNum(p.related_risk_score, 1),
                            })}
                          </span>
                        )}
                      </div>
                      <p className="font-semibold text-navy-900 [overflow-wrap:anywhere]">{p.title}</p>
                      <p className="text-[11px] font-medium text-navy-600 [overflow-wrap:anywhere]">
                        {p.reference_label}
                      </p>
                      <p className="text-navy-700 [overflow-wrap:anywhere]">{p.explanation}</p>
                      {p.supporting_indicators.length > 0 && (
                        <div className="flex flex-wrap gap-1.5">
                          {p.supporting_indicators.map((ind) => (
                            <span
                              key={ind}
                              className="rounded border border-navy-200 bg-white px-2 py-0.5 text-[10px] text-navy-700"
                            >
                              {ind}
                            </span>
                          ))}
                        </div>
                      )}
                      <p className="text-civicteal-800 font-medium [overflow-wrap:anywhere]">
                        {t('prediction.suggestedActionLabel')}: {p.suggested_action}
                      </p>
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>

          {/* Opt-In Bilingual AI Narrative Summary (NEVER auto-called) */}
          <Card className="border-navy-200">
            <CardHeader>
              <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-3">
                <div className="space-y-0.5 min-w-0">
                  <h3 className="text-sm font-semibold text-navy-900 flex items-center gap-2">
                    <Sparkles className="w-4 h-4 text-saffron-600 shrink-0" aria-hidden="true" />
                    {t('prediction.narrativeTitle')}
                  </h3>
                  <p className="text-xs text-navy-500 [overflow-wrap:anywhere]">
                    {t('prediction.narrativeSubtitle')}
                  </p>
                </div>
                <Button
                  variant="primary"
                  size="sm"
                  onClick={() => void handleGenerateNarrative()}
                  disabled={narrativeLoading}
                  className="shrink-0"
                >
                  {narrativeLoading ? (
                    <>
                      <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />
                      {t('prediction.generatingSummaryButton')}
                    </>
                  ) : (
                    <>
                      <Sparkles className="w-3.5 h-3.5" aria-hidden="true" />
                      {narrative
                        ? t('prediction.regenerateSummaryButton')
                        : t('prediction.generateSummaryButton')}
                    </>
                  )}
                </Button>
              </div>
            </CardHeader>
            <CardContent className="space-y-3 text-xs">
              {narrativeLoading && (
                <div role="status" className="flex items-center gap-2 text-navy-600 py-2">
                  <Loader2 className="w-4 h-4 animate-spin text-saffron-500" aria-hidden="true" />
                  <span>{t('prediction.generatingSummaryButton')}</span>
                </div>
              )}

              {narrativeError && !narrativeLoading && (
                <ErrorBanner
                  title={t('prediction.narrativeErrorTitle')}
                  message={narrativeError.message}
                />
              )}

              {!narrative && !narrativeLoading && !narrativeError && (
                <p className="text-navy-500 [overflow-wrap:anywhere]">
                  {t('prediction.narrativeIdleHint')}
                </p>
              )}

              {narrative && !narrativeLoading && (
                <div className="space-y-3 min-w-0">
                  {isNarrativeStale && (
                    <div
                      role="status"
                      className="rounded-lg border border-saffron-200 bg-saffron-50 px-3 py-2 text-[11px] text-saffron-900"
                    >
                      {t('prediction.narrativeStaleNotice')}
                    </div>
                  )}

                  <div className="flex flex-wrap items-center gap-2">
                    <Badge tone={narrative.source_mode === 'llm' ? 'teal' : 'saffron'}>
                      {narrative.source_mode === 'llm'
                        ? t('prediction.modeLlmBadge')
                        : t('prediction.modeFallbackBadge')}
                    </Badge>
                    <Badge tone="blue">{t('prediction.advisoryBadge')}</Badge>
                    {narrative.model && (
                      <span className="font-mono text-[10px] text-navy-600">
                        {t('prediction.modelLabel', { model: narrative.model })}
                      </span>
                    )}
                    {narrative.fallback_reason && (
                      <span className="font-mono text-[10px] text-saffron-800 [overflow-wrap:anywhere]">
                        {t('prediction.fallbackReasonLabel', { reason: narrative.fallback_reason })}
                      </span>
                    )}
                  </div>

                  <p className="text-navy-900 leading-relaxed [overflow-wrap:anywhere]">
                    {narrative.summary}
                  </p>

                  {narrative.key_observations.length > 0 && (
                    <div>
                      <p className="font-semibold text-navy-900 mb-1">
                        {t('prediction.observationsHeading')}
                      </p>
                      <ul className="list-disc pl-5 space-y-1 text-navy-700">
                        {narrative.key_observations.map((obs, idx) => (
                          <li key={idx} className="[overflow-wrap:anywhere]">
                            {obs}
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {narrative.recommended_focus.length > 0 && (
                    <div>
                      <p className="font-semibold text-navy-900 mb-1">
                        {t('prediction.recommendedFocusHeading')}
                      </p>
                      <ul className="list-disc pl-5 space-y-1 text-civicteal-900">
                        {narrative.recommended_focus.map((item, idx) => (
                          <li key={idx} className="[overflow-wrap:anywhere]">
                            {item}
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
              )}
            </CardContent>
          </Card>

          {/* Distinct Disclaimers & Notices */}
          <div className="rounded-xl border border-navy-100 bg-navy-50/60 px-4 py-3 text-[11px] text-navy-600 space-y-1">
            <p className="font-semibold text-navy-800">{t('prediction.noticesHeading')}</p>
            <p className="[overflow-wrap:anywhere]">{overview.is_simulated_data_notice}</p>
            <p className="[overflow-wrap:anywhere]">{overview.correlation_notice}</p>
            <p className="[overflow-wrap:anywhere]">{overview.disclaimer}</p>
          </div>
        </div>
      )}
    </section>
  );
};
