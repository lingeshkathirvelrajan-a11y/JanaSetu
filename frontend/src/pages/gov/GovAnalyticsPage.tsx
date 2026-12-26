import React, { useCallback, useEffect, useState } from 'react';
import { BarChart3, Info, RefreshCw, Users } from 'lucide-react';
import { DashboardLayout } from '../../layouts/DashboardLayout';
import { GovPortalNav } from '../../components/GovPortalNav';
import { Card, CardContent, CardHeader } from '../../components/Card';
import { Badge } from '../../components/Badge';
import { Button } from '../../components/Button';
import { ErrorBanner, LoadingState } from '../../components/FeedbackStates';
import { fetchGovAnalyticsSummary } from '../../services/govService';
import type { GovAnalyticsSummary } from '../../types/gov';
import { getPriorityDisplay, getStatusDisplay } from '../../utils/issueDisplay';

export const GovAnalyticsPage: React.FC = () => {
  const [data, setData] = useState<GovAnalyticsSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadAnalytics = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchGovAnalyticsSummary();
      setData(res);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Unable to load scoped analytics.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadAnalytics();
  }, [loadAnalytics]);

  return (
    <DashboardLayout
      title="Scoped Operations Analytics"
      subtitle="Aggregated civic issue metrics filtered strictly to your authorized department or regional jurisdiction."
      portalLabel="Gov Ops (Simulated)"
      portalTone="saffron"
    >
      <GovPortalNav />

      {loading && <LoadingState label="Loading scoped analytics..." />}
      {!loading && error && (
        <div className="space-y-3">
          <ErrorBanner title="Analytics unavailable" message={error} />
          <Button variant="outline" size="sm" onClick={() => void loadAnalytics()}>
            Try Again
          </Button>
        </div>
      )}

      {!loading && !error && data && (
        <div className="space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="text-xs text-navy-600">{data.disclaimer}</p>
            <Button variant="outline" size="sm" onClick={() => void loadAnalytics()}>
              <RefreshCw className="w-3.5 h-3.5" aria-hidden="true" />
              Refresh
            </Button>
          </div>

          {data.is_platform_admin_redacted && (
            <Card className="border-blue-200 bg-blue-50/50">
              <CardContent className="flex items-start gap-2.5 text-xs text-navy-700">
                <Info className="w-4 h-4 text-blue-700 mt-0.5 shrink-0" aria-hidden="true" />
                <p>
                  Platform Admin analytics contain aggregate totals only. Individual operator
                  workloads and citizen records are hidden.
                </p>
              </CardContent>
            </Card>
          )}

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <Card>
              <CardContent>
                <p className="text-xs text-navy-500 font-medium">Total Scoped Issues</p>
                <p className="text-3xl font-bold text-navy-900 mt-1">{data.total_issues}</p>
              </CardContent>
            </Card>
            <Card>
              <CardContent>
                <p className="text-xs text-navy-500 font-medium">Unassigned / Manual Triage</p>
                <p className="text-3xl font-bold text-saffron-700 mt-1">
                  {data.unassigned_manual_triage_count}
                </p>
              </CardContent>
            </Card>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <Card>
              <CardHeader>
                <h2 className="text-sm font-semibold text-navy-900 flex items-center gap-2">
                  <BarChart3 className="w-4 h-4 text-civicteal-600" aria-hidden="true" />
                  Issues by Status
                </h2>
              </CardHeader>
              <CardContent className="space-y-3">
                {Object.keys(data.by_status).length === 0 ? (
                  <p className="text-xs text-navy-500">No issues in scope.</p>
                ) : (
                  Object.entries(data.by_status)
                    .sort((a, b) => b[1] - a[1])
                    .map(([status, count]) => {
                      const meta = getStatusDisplay(status);
                      const pct = data.total_issues > 0 ? (count / data.total_issues) * 100 : 0;
                      return (
                        <div key={status} className="space-y-1">
                          <div className="flex justify-between text-xs">
                            <Badge tone={meta.tone}>{meta.label}</Badge>
                            <span className="font-mono font-semibold text-navy-900">{count}</span>
                          </div>
                          <div className="h-2 bg-navy-100 rounded-full overflow-hidden">
                            <div
                              className="h-full bg-navy-700 rounded-full"
                              style={{ width: `${Math.round(pct)}%` }}
                            />
                          </div>
                        </div>
                      );
                    })
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <h2 className="text-sm font-semibold text-navy-900">Issues by Priority</h2>
              </CardHeader>
              <CardContent className="space-y-3">
                {Object.keys(data.by_priority).length === 0 ? (
                  <p className="text-xs text-navy-500">No issues in scope.</p>
                ) : (
                  ['critical', 'high', 'medium', 'low'].map((level) => {
                    const count = data.by_priority[level] ?? 0;
                    const meta = getPriorityDisplay(level);
                    const pct = data.total_issues > 0 ? (count / data.total_issues) * 100 : 0;
                    return (
                      <div key={level} className="space-y-1">
                        <div className="flex justify-between text-xs">
                          <Badge tone={meta.tone}>{meta.label}</Badge>
                          <span className="font-mono font-semibold text-navy-900">{count}</span>
                        </div>
                        <div className="h-2 bg-navy-100 rounded-full overflow-hidden">
                          <div
                            className="h-full bg-saffron-500 rounded-full"
                            style={{ width: `${Math.round(pct)}%` }}
                          />
                        </div>
                      </div>
                    );
                  })
                )}
              </CardContent>
            </Card>
          </div>

          <Card>
            <CardHeader>
              <h2 className="text-sm font-semibold text-navy-900">Issues by Category</h2>
            </CardHeader>
            <CardContent>
              {data.by_category.length === 0 ? (
                <p className="text-xs text-navy-500">No category data yet.</p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-sm text-left">
                    <thead className="bg-navy-50 text-xs uppercase text-navy-600">
                      <tr>
                        <th className="px-4 py-2.5">Category</th>
                        <th className="px-4 py-2.5 text-right">Issues</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-navy-100">
                      {data.by_category.map((c) => (
                        <tr key={c.category_id}>
                          <td className="px-4 py-2.5 font-medium text-navy-900">
                            {c.category_name}
                          </td>
                          <td className="px-4 py-2.5 text-right font-mono font-semibold text-navy-900">
                            {c.count}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </CardContent>
          </Card>

          {!data.is_platform_admin_redacted && (
            <Card>
              <CardHeader>
                <h2 className="text-sm font-semibold text-navy-900 flex items-center gap-2">
                  <Users className="w-4 h-4 text-civicteal-600" aria-hidden="true" />
                  Open Operator Workload
                </h2>
              </CardHeader>
              <CardContent>
                {data.operator_workload.length === 0 ? (
                  <p className="text-xs text-navy-500">
                    No open issues are currently assigned to individual operators.
                  </p>
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full text-sm text-left">
                      <thead className="bg-navy-50 text-xs uppercase text-navy-600">
                        <tr>
                          <th className="px-4 py-2.5">Operator</th>
                          <th className="px-4 py-2.5 text-right">Open Issues</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-navy-100">
                        {data.operator_workload.map((row) => (
                          <tr key={row.operator_id}>
                            <td className="px-4 py-2.5 font-medium text-navy-900">
                              {row.operator_name}
                            </td>
                            <td className="px-4 py-2.5 text-right font-mono font-semibold text-navy-900">
                              {row.open_issues_count}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </CardContent>
            </Card>
          )}
        </div>
      )}
    </DashboardLayout>
  );
};
