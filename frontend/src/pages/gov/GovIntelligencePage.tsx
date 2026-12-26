import React, { useCallback, useEffect, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  Activity,
  Building2,
  Cpu,
  Flame,
  Info,
  RefreshCw,
  Repeat,
  Wrench,
} from 'lucide-react';
import { DashboardLayout } from '../../layouts/DashboardLayout';
import { GovPortalNav } from '../../components/GovPortalNav';
import { CivicPredictionSection } from '../../components/CivicPredictionSection';
import { Card, CardContent, CardHeader } from '../../components/Card';
import { Badge } from '../../components/Badge';
import { Button } from '../../components/Button';
import { ErrorBanner, LoadingState } from '../../components/FeedbackStates';
import {
  fetchAssetIntelligence,
  fetchCivicHotspots,
  fetchIntelligenceSummary,
  fetchRecurringIntelligence,
} from '../../services/adminService';
import type {
  AssetIntelligenceListResponse,
  HotspotSummaryResponse,
  IntelligenceSummaryResponse,
  RecurringIntelligenceResponse,
} from '../../types/admin';
import { getStatusDisplay } from '../../utils/issueDisplay';

function fmtHours(val: number | null | undefined): string {
  if (typeof val !== 'number' || Number.isNaN(val)) return 'Not available';
  return `${val.toFixed(1)} h`;
}

function fmtRate(val: number | null | undefined): string {
  if (typeof val !== 'number' || Number.isNaN(val)) return 'Not available';
  return `${(val * 100).toFixed(1)}%`;
}

export const GovIntelligencePage: React.FC = () => {
  const [summary, setSummary] = useState<IntelligenceSummaryResponse | null>(null);
  const [recurring, setRecurring] = useState<RecurringIntelligenceResponse | null>(null);
  const [hotspots, setHotspots] = useState<HotspotSummaryResponse | null>(null);
  const [assets, setAssets] = useState<AssetIntelligenceListResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [sumRes, recRes, hotRes, assetRes] = await Promise.all([
        fetchIntelligenceSummary(),
        fetchRecurringIntelligence(60, 2),
        fetchCivicHotspots(60),
        fetchAssetIntelligence(),
      ]);
      setSummary(sumRes);
      setRecurring(recRes);
      setHotspots(hotRes);
      setAssets(assetRes);
    } catch (err: unknown) {
      setError(
        err instanceof Error ? err.message : 'Unable to load civic intelligence analytics.'
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const statusChartData = summary
    ? [
        { name: 'Open', count: summary.open_issues },
        { name: 'In Progress', count: summary.in_progress_issues },
        { name: 'Pending Verify', count: summary.pending_verification_issues },
        { name: 'Resolved', count: summary.resolved_issues },
        { name: 'Closed', count: summary.closed_issues },
      ]
    : [];

  return (
    <DashboardLayout
      title="Civic Intelligence Dashboard"
      subtitle="Deterministic performance metrics, recurring issue detection, observed hotspots, rule-based recommendations, and asset registry."
      portalLabel="Gov Ops (Simulated)"
      portalTone="saffron"
    >
      <GovPortalNav />

      <div className="mb-5 rounded-lg border border-saffron-200 bg-saffron-50/70 px-4 py-2.5 text-xs text-saffron-900 flex flex-wrap items-center justify-between gap-2">
        <span>
          <strong>Notice:</strong>{' '}
          {summary?.data_notice || 'Simulated demonstration data — Coimbatore, Tamil Nadu pilot.'}
        </span>
        <Button variant="outline" size="sm" onClick={() => void loadAll()}>
          <RefreshCw className="w-3.5 h-3.5" aria-hidden="true" />
          Refresh
        </Button>
      </div>

      {loading && <LoadingState label="Computing scoped civic intelligence..." />}
      {!loading && error && (
        <div className="space-y-3">
          <ErrorBanner title="Intelligence unavailable" message={error} />
          <Button variant="outline" size="sm" onClick={() => void loadAll()}>
            Try Again
          </Button>
        </div>
      )}

      {!loading && !error && summary && recurring && hotspots && assets && (
        <div className="space-y-6">
          {/* A. Intelligence KPI Overview */}
          <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-5 gap-3">
            {[
              { label: 'Total Issues', value: String(summary.total_issues), tone: 'text-navy-900' },
              { label: 'Open Queue', value: String(summary.open_issues), tone: 'text-saffron-700' },
              { label: 'In Progress', value: String(summary.in_progress_issues), tone: 'text-blue-800' },
              {
                label: 'Pending Verification',
                value: String(summary.pending_verification_issues),
                tone: 'text-amber-700',
              },
              { label: 'Resolved', value: String(summary.resolved_issues), tone: 'text-civicteal-700' },
              { label: 'Closed', value: String(summary.closed_issues), tone: 'text-slate-700' },
              {
                label: 'Avg Resolution Time',
                value: fmtHours(summary.avg_resolution_hours),
                tone: 'text-navy-900',
              },
              {
                label: 'Avg Backlog Age',
                value: fmtHours(summary.avg_backlog_age_hours),
                tone: 'text-navy-900',
              },
              {
                label: 'Dispute Rate',
                value: fmtRate(summary.dispute_rate),
                tone: 'text-saffron-700',
              },
              {
                label: 'Reopen Rate',
                value: fmtRate(summary.reopen_rate),
                tone: 'text-amber-700',
              },
            ].map((kpi) => (
              <Card key={kpi.label}>
                <CardContent className="space-y-1">
                  <p className="text-[11px] font-medium text-navy-500">{kpi.label}</p>
                  <p className={`text-xl font-bold ${kpi.tone}`}>{kpi.value}</p>
                </CardContent>
              </Card>
            ))}
          </div>

          <details className="rounded-xl border border-navy-100 bg-white px-4 py-3 text-xs text-navy-700">
            <summary className="cursor-pointer font-semibold text-navy-900 flex items-center gap-1.5">
              <Info className="w-4 h-4 text-civicteal-600" aria-hidden="true" />
              Metric Definitions &amp; Honest Positioning
            </summary>
            <dl className="mt-3 space-y-2 border-t border-navy-100 pt-3">
              {Object.entries(summary.metric_definitions).map(([k, desc]) => (
                <div key={k}>
                  <dt className="font-mono font-semibold text-navy-900">{k}</dt>
                  <dd className="text-navy-600">{desc}</dd>
                </div>
              ))}
              <p className="pt-2 text-[11px] text-navy-500">
                All calculations are deterministic SQL/Python aggregations over existing database
                records. No AI/ML prediction or geographic risk scoring (FR-INT-06, deferred) is
                used.
              </p>
            </dl>
          </details>

          {/* B. Recharts Visualizations */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <Card>
              <CardHeader>
                <h2 className="text-sm font-semibold text-navy-900 flex items-center gap-2">
                  <Activity className="w-4 h-4 text-navy-700" aria-hidden="true" />
                  Issue Status Distribution
                </h2>
              </CardHeader>
              <CardContent className="h-64" aria-label="Bar chart of issue status distribution">
                {summary.total_issues === 0 ? (
                  <p className="text-xs text-navy-500 py-20 text-center">No issues in scope yet.</p>
                ) : (
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={statusChartData}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                      <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Bar dataKey="count" name="Issues" fill="#1e3a5f" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <h2 className="text-sm font-semibold text-navy-900">
                  4-Week Rolling Issue Trend (UTC)
                </h2>
              </CardHeader>
              <CardContent className="h-64" aria-label="Line chart of 4-week rolling issue trend">
                {summary.total_issues === 0 ? (
                  <p className="text-xs text-navy-500 py-20 text-center">No trend data yet.</p>
                ) : (
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={summary.trend_buckets}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="label" tick={{ fontSize: 11 }} />
                      <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Line
                        type="monotone"
                        dataKey="issue_count"
                        name="Submitted Issues"
                        stroke="#0f766e"
                        strokeWidth={2.5}
                        dot={{ r: 4 }}
                      />
                    </LineChart>
                  </ResponsiveContainer>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <h2 className="text-sm font-semibold text-navy-900 flex items-center gap-2">
                  <Building2 className="w-4 h-4 text-saffron-600" aria-hidden="true" />
                  Department Performance Breakdown
                </h2>
              </CardHeader>
              <CardContent className="h-64" aria-label="Bar chart of department open vs resolved issues">
                {summary.department_breakdown.length === 0 ? (
                  <p className="text-xs text-navy-500 py-20 text-center">
                    No department activity in scope.
                  </p>
                ) : (
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={summary.department_breakdown}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="code" tick={{ fontSize: 10 }} />
                      <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Legend wrapperStyle={{ fontSize: 11 }} />
                      <Bar dataKey="open_issues" name="Open" fill="#d97706" radius={[4, 4, 0, 0]} />
                      <Bar
                        dataKey="resolved_or_closed_issues"
                        name="Resolved / Closed"
                        fill="#0f766e"
                        radius={[4, 4, 0, 0]}
                      />
                    </BarChart>
                  </ResponsiveContainer>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <h2 className="text-sm font-semibold text-navy-900">Regional Issue Distribution</h2>
              </CardHeader>
              <CardContent className="h-64" aria-label="Bar chart of regional issue distribution">
                {summary.region_breakdown.length === 0 ? (
                  <p className="text-xs text-navy-500 py-20 text-center">
                    No regional data in scope.
                  </p>
                ) : (
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={summary.region_breakdown}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="code" tick={{ fontSize: 10 }} />
                      <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Bar
                        dataKey="total_issues"
                        name="Total Issues"
                        fill="#334155"
                        radius={[4, 4, 0, 0]}
                      />
                    </BarChart>
                  </ResponsiveContainer>
                )}
              </CardContent>
            </Card>
          </div>

          {/* C. Recurring Issue Detection */}
          <Card>
            <CardHeader>
              <h2 className="text-sm font-semibold text-navy-900 flex items-center gap-2">
                <Repeat className="w-4 h-4 text-civicteal-600" aria-hidden="true" />
                Recurring Issue Detection ({recurring.total_clusters})
              </h2>
              <p className="text-xs text-navy-500 mt-0.5">
                Deterministic rule: &gt;= {recurring.threshold} distinct same-category issues within{' '}
                {recurring.analysis_window_days} days grouped by asset or rounded ~110 m public grid
                cell.
              </p>
            </CardHeader>
            <CardContent className="space-y-3 text-xs">
              {recurring.clusters.length === 0 ? (
                <p className="text-navy-500 text-center py-6">
                  No recurring issue clusters meet the threshold in the current {recurring.analysis_window_days}
                  -day window.
                </p>
              ) : (
                <div className="space-y-2.5">
                  {recurring.clusters.map((cl) => (
                    <div
                      key={cl.group_key}
                      className="rounded-lg border border-navy-100 bg-navy-50/40 p-3.5 space-y-1.5"
                    >
                      <div className="flex flex-wrap items-center gap-2">
                        <Badge tone={cl.grouping_type === 'asset' ? 'navy' : 'teal'}>
                          {cl.grouping_type === 'asset' ? 'Asset' : 'Rounded Grid (~110 m)'}
                        </Badge>
                        <Badge tone="saffron">{cl.distinct_issue_count} distinct issues</Badge>
                        <span className="font-semibold text-navy-900">{cl.category_name}</span>
                      </div>
                      <p className="font-medium text-navy-800">
                        {cl.asset_label ||
                          `${cl.region_name || 'Area'} — Grid (${cl.public_lat?.toFixed(3)}, ${cl.public_lng?.toFixed(3)})`}
                      </p>
                      <p className="text-navy-600">{cl.rule_explanation}</p>
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>

          {/* E. Preventive Maintenance Recommendations (Backend Rule-Based) */}
          <Card>
            <CardHeader>
              <h2 className="text-sm font-semibold text-navy-900 flex items-center gap-2">
                <Wrench className="w-4 h-4 text-saffron-600" aria-hidden="true" />
                Rule-Based Preventive Maintenance Recommendations (
                {recurring.recommendations.length})
              </h2>
              <p className="text-xs text-navy-500 mt-0.5">
                Generated strictly by transparent backend threshold rules — not AI or machine
                learning.
              </p>
            </CardHeader>
            <CardContent className="space-y-3 text-xs">
              {recurring.recommendations.length === 0 ? (
                <p className="text-navy-500 text-center py-6">
                  No rule-based preventive recommendations are currently triggered.
                </p>
              ) : (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  {recurring.recommendations.map((rec) => (
                    <div
                      key={rec.recommendation_id}
                      className="rounded-lg border border-saffron-200 bg-saffron-50/40 p-3.5 space-y-1.5"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <Badge tone="saffron">{rec.recommendation_type.replace(/_/g, ' ')}</Badge>
                        <span className="font-mono text-[11px] text-navy-600">
                          Count {rec.triggering_count} / Threshold {rec.threshold}
                        </span>
                      </div>
                      <p className="font-semibold text-navy-900">{rec.reference_label}</p>
                      <p className="text-navy-700">{rec.reason}</p>
                      <p className="text-civicteal-800 font-medium">
                        Suggested action: {rec.suggested_action}
                      </p>
                      <p className="text-[10px] text-navy-500">
                        Window: {rec.analysis_window_days} days • Rule-based backend output
                      </p>
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>

          {/* D. Civic Hotspots */}
          <Card>
            <CardHeader>
              <h2 className="text-sm font-semibold text-navy-900 flex items-center gap-2">
                <Flame className="w-4 h-4 text-red-600" aria-hidden="true" />
                Observed Civic Hotspots ({hotspots.total_groups})
              </h2>
              <p className="text-xs text-navy-500 mt-0.5">
                Observed issue counts over the last {hotspots.period_days} days —{' '}
                <strong>not</strong> predictive risk scores. Geographic risk scoring (FR-INT-06) is
                deferred post-Day 15.
              </p>
            </CardHeader>
            <CardContent className="text-xs">
              {hotspots.items.length === 0 ? (
                <p className="text-navy-500 text-center py-6">
                  No observed hotspot groups in the selected period.
                </p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left">
                    <thead className="bg-navy-50 text-navy-700 uppercase tracking-wider">
                      <tr>
                        <th className="px-4 py-2.5">Region</th>
                        <th className="px-4 py-2.5">Category</th>
                        <th className="px-4 py-2.5 text-right">Total</th>
                        <th className="px-4 py-2.5">Status Breakdown</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-navy-100">
                      {hotspots.items.map((h) => (
                        <tr key={`${h.region_code}-${h.category_code}`}>
                          <td className="px-4 py-2.5 font-medium text-navy-900">{h.region_name}</td>
                          <td className="px-4 py-2.5 text-navy-800">{h.category_name}</td>
                          <td className="px-4 py-2.5 text-right font-mono font-semibold text-navy-900">
                            {h.total_count}
                          </td>
                          <td className="px-4 py-2.5">
                            <div className="flex flex-wrap gap-1.5">
                              {Object.entries(h.status_counts).map(([st, cnt]) => (
                                <Badge key={st} tone={getStatusDisplay(st).tone}>
                                  {getStatusDisplay(st).label}: {cnt}
                                </Badge>
                              ))}
                            </div>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </CardContent>
          </Card>

          {/* F. Infrastructure Asset Registry */}
          <Card>
            <CardHeader>
              <h2 className="text-sm font-semibold text-navy-900 flex items-center gap-2">
                <Cpu className="w-4 h-4 text-navy-700" aria-hidden="true" />
                Simulated Infrastructure Asset Registry ({assets.total})
              </h2>
              <p className="text-xs text-navy-500 mt-0.5">
                Read-only asset metadata with public and {assets.analysis_window_days}-day recurring
                issue counts. Exact coordinates are omitted.
              </p>
            </CardHeader>
            <CardContent className="text-xs">
              {assets.items.length === 0 ? (
                <p className="text-navy-500 text-center py-6">
                  No infrastructure assets within your authorized scope.
                </p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left">
                    <thead className="bg-navy-50 text-navy-700 uppercase tracking-wider">
                      <tr>
                        <th className="px-4 py-2.5">Asset</th>
                        <th className="px-4 py-2.5">Class</th>
                        <th className="px-4 py-2.5">Region</th>
                        <th className="px-4 py-2.5">Department</th>
                        <th className="px-4 py-2.5">Condition</th>
                        <th className="px-4 py-2.5 text-right">Public Issues</th>
                        <th className="px-4 py-2.5 text-right">Recurring</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-navy-100">
                      {assets.items.map((a) => (
                        <tr key={a.id}>
                          <td className="px-4 py-2.5 font-medium text-navy-900">
                            {a.name_en}
                            <span className="block font-mono text-[10px] text-navy-500">
                              {a.asset_code}
                            </span>
                          </td>
                          <td className="px-4 py-2.5 font-mono text-navy-700">{a.asset_type}</td>
                          <td className="px-4 py-2.5 text-navy-700">{a.region_name}</td>
                          <td className="px-4 py-2.5 text-navy-700">
                            {a.department_name || 'Unassigned'}
                          </td>
                          <td className="px-4 py-2.5">
                            <Badge tone="slate">{a.condition_status.replace(/_/g, ' ')}</Badge>
                            {a.is_simulated && (
                              <Badge tone="saffron" className="ml-1">
                                Sim
                              </Badge>
                            )}
                          </td>
                          <td className="px-4 py-2.5 text-right font-mono font-semibold text-navy-900">
                            {a.public_issue_count}
                          </td>
                          <td className="px-4 py-2.5 text-right font-mono font-semibold text-saffron-700">
                            {a.recurring_issue_count}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      )}

      <CivicPredictionSection />
    </DashboardLayout>
  );
};
