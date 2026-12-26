import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  BarChart3,
  ClipboardList,
  Info,
  RefreshCw,
  ShieldCheck,
} from 'lucide-react';
import { DashboardLayout } from '../layouts/DashboardLayout';
import { GovPortalNav } from '../components/GovPortalNav';
import { Card, CardContent, CardHeader } from '../components/Card';
import { Badge } from '../components/Badge';
import { Button } from '../components/Button';
import { ErrorBanner, LoadingState } from '../components/FeedbackStates';
import { useAuth } from '../features/auth/AuthContext';
import {
  fetchGovAnalyticsSummary,
  fetchGovOverview,
  listGovIssues,
} from '../services/govService';
import type {
  GovAnalyticsSummary,
  GovIssueSummary,
  GovOverviewResponse,
} from '../types/gov';
import {
  formatShortDate,
  getPriorityDisplay,
  getStatusDisplay,
} from '../utils/issueDisplay';

export const GovDashboardPage: React.FC = () => {
  const { user } = useAuth();
  const canViewAnalytics = Boolean(user?.permissions.includes('analytics:view_scoped'));

  const [overview, setOverview] = useState<GovOverviewResponse | null>(null);
  const [recentIssues, setRecentIssues] = useState<GovIssueSummary[]>([]);
  const [analytics, setAnalytics] = useState<GovAnalyticsSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [ovRes, listRes, anRes] = await Promise.all([
        fetchGovOverview(),
        listGovIssues({ limit: 5, offset: 0 }),
        canViewAnalytics ? fetchGovAnalyticsSummary() : Promise.resolve(null),
      ]);
      setOverview(ovRes);
      setRecentIssues(listRes.items);
      setAnalytics(anRes);
    } catch (err: unknown) {
      setError(
        err instanceof Error ? err.message : 'Unable to load government dashboard data.'
      );
    } finally {
      setLoading(false);
    }
  }, [canViewAnalytics]);

  useEffect(() => {
    void loadDashboard();
  }, [loadDashboard]);

  const highAndCriticalCount = analytics
    ? (analytics.by_priority.high ?? 0) + (analytics.by_priority.critical ?? 0)
    : null;

  return (
    <DashboardLayout
      title="Government Operations Portal"
      subtitle="Simulated department workspace for reviewing scoped civic reports, assigning staff, and verifying resolution evidence."
      portalLabel="Gov Ops (Simulated)"
      portalTone="saffron"
    >
      <GovPortalNav />

      {loading && <LoadingState label="Loading department operations workspace..." />}

      {!loading && error && (
        <div className="space-y-3">
          <ErrorBanner title="Unable to load dashboard" message={error} />
          <Button variant="outline" size="sm" onClick={() => void loadDashboard()}>
            Try Again
          </Button>
        </div>
      )}

      {!loading && !error && overview && (
        <div className="space-y-6">
          {/* Scope & Actions bar */}
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-2 text-xs text-navy-600">
              <Badge tone="teal">
                <ShieldCheck className="w-3.5 h-3.5" aria-hidden="true" />
                Scope: {overview.department_scopes.join(', ') || 'No active scope'}
              </Badge>
              {overview.is_platform_admin_redacted && (
                <Badge tone="saffron">Redacted Technical Governance View</Badge>
              )}
            </div>
            <div className="flex flex-wrap gap-2">
              <Button variant="outline" size="sm" onClick={() => void loadDashboard()}>
                <RefreshCw className="w-3.5 h-3.5" aria-hidden="true" />
                Refresh
              </Button>
              <Link to="/gov/queue">
                <Button variant="primary" size="sm">
                  <ClipboardList className="w-3.5 h-3.5" aria-hidden="true" />
                  Open Issue Queue
                </Button>
              </Link>
            </div>
          </div>

          {overview.is_platform_admin_redacted && (
            <Card className="border-blue-200 bg-blue-50/50">
              <CardContent className="flex items-start gap-2.5 text-xs text-navy-700">
                <Info className="w-4 h-4 text-blue-700 mt-0.5 shrink-0" aria-hidden="true" />
                <p>
                  You are viewing the <strong>Platform Admin</strong> technical governance view.
                  Individual citizen addresses, descriptions, exact coordinates, and private
                  evidence photos are redacted by the backend.
                </p>
              </CardContent>
            </Card>
          )}

          {/* KPI cards */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <Card>
              <CardContent>
                <p className="text-xs text-navy-500 font-medium">Open Issues in Scope</p>
                <p className="text-3xl font-bold text-navy-900 mt-1">
                  {overview.open_queue_count}
                </p>
                <p className="text-[11px] text-navy-500 mt-1">Active workflow queue</p>
              </CardContent>
            </Card>
            <Card>
              <CardContent>
                <p className="text-xs text-navy-500 font-medium">Pending Verification</p>
                <p className="text-3xl font-bold text-saffron-700 mt-1">
                  {overview.pending_verification_count}
                </p>
                <p className="text-[11px] text-navy-500 mt-1">Awaiting supervisor review</p>
              </CardContent>
            </Card>
            <Card>
              <CardContent>
                <p className="text-xs text-navy-500 font-medium">Unassigned / Manual Triage</p>
                <p className="text-3xl font-bold text-navy-900 mt-1">
                  {analytics ? analytics.unassigned_manual_triage_count : '—'}
                </p>
                <p className="text-[11px] text-navy-500 mt-1">
                  {analytics ? 'No department assigned' : 'Requires supervisor/admin analytics'}
                </p>
              </CardContent>
            </Card>
            <Card>
              <CardContent>
                <p className="text-xs text-navy-500 font-medium">High &amp; Critical Priority</p>
                <p className="text-3xl font-bold text-red-700 mt-1">
                  {highAndCriticalCount !== null ? highAndCriticalCount : '—'}
                </p>
                <p className="text-[11px] text-navy-500 mt-1">
                  {analytics ? 'Across all scoped issues' : 'Requires supervisor/admin analytics'}
                </p>
              </CardContent>
            </Card>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            {/* Recent Scoped Issues */}
            <Card className="lg:col-span-2">
              <CardHeader className="flex items-center justify-between gap-2">
                <h2 className="text-sm font-semibold text-navy-900">
                  Priority Issues in Scope
                </h2>
                <Link
                  to="/gov/queue"
                  className="inline-flex items-center gap-1 text-xs font-semibold text-civicteal-700 hover:underline"
                >
                  View all
                  <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
                </Link>
              </CardHeader>
              <CardContent className="p-0">
                {recentIssues.length === 0 ? (
                  <p className="px-5 py-10 text-center text-sm text-navy-500">
                    No civic issues are currently in your authorized scope.
                  </p>
                ) : (
                  <ul className="divide-y divide-navy-100">
                    {recentIssues.map((issue) => {
                      const st = getStatusDisplay(issue.status);
                      const pr = getPriorityDisplay(issue.priority_level);
                      return (
                        <li
                          key={issue.id}
                          className="px-5 py-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-2 hover:bg-navy-50/40"
                        >
                          <div className="min-w-0">
                            <div className="flex flex-wrap items-center gap-2">
                              <span className="font-mono text-xs font-medium text-navy-600">
                                {issue.reference_code}
                              </span>
                              <span className="text-xs text-navy-400">
                                {formatShortDate(issue.submitted_at)}
                              </span>
                            </div>
                            <p className="text-sm font-semibold text-navy-900 truncate mt-0.5">
                              {issue.title}
                            </p>
                            <p className="text-xs text-navy-500">
                              {issue.category_name} • {issue.region_name}
                              {issue.department_name ? ` • ${issue.department_name}` : ' • Manual Triage'}
                            </p>
                          </div>
                          <div className="flex flex-wrap items-center gap-2 shrink-0">
                            <Badge tone={st.tone}>{st.label}</Badge>
                            <Badge tone={pr.tone}>
                              {pr.label} ({Math.round(issue.priority_score)})
                            </Badge>
                            <Link
                              to={`/gov/issues/${issue.id}`}
                              className="text-xs font-semibold text-civicteal-700 hover:underline ml-1"
                            >
                              Open
                            </Link>
                          </div>
                        </li>
                      );
                    })}
                  </ul>
                )}
              </CardContent>
            </Card>

            {/* Status Summary */}
            <Card>
              <CardHeader className="flex items-center justify-between gap-2">
                <h2 className="text-sm font-semibold text-navy-900 flex items-center gap-2">
                  <BarChart3 className="w-4 h-4 text-civicteal-600" aria-hidden="true" />
                  Counts by Status
                </h2>
                {canViewAnalytics && (
                  <Link
                    to="/gov/analytics"
                    className="text-xs font-semibold text-civicteal-700 hover:underline"
                  >
                    Analytics
                  </Link>
                )}
              </CardHeader>
              <CardContent>
                {!analytics ? (
                  <p className="text-xs text-navy-500">
                    Detailed status and workload analytics require supervisor or administrator
                    permissions.
                  </p>
                ) : Object.keys(analytics.by_status).length === 0 ? (
                  <p className="text-xs text-navy-500">No issues recorded in scope yet.</p>
                ) : (
                  <div className="space-y-2.5">
                    {Object.entries(analytics.by_status)
                      .sort((a, b) => b[1] - a[1])
                      .map(([status, count]) => {
                        const meta = getStatusDisplay(status);
                        const pct =
                          analytics.total_issues > 0
                            ? Math.round((count / analytics.total_issues) * 100)
                            : 0;
                        return (
                          <div key={status} className="space-y-1">
                            <div className="flex items-center justify-between text-xs">
                              <Badge tone={meta.tone}>{meta.label}</Badge>
                              <span className="font-mono font-semibold text-navy-900">
                                {count} ({pct}%)
                              </span>
                            </div>
                            <div className="h-1.5 w-full rounded-full bg-navy-100 overflow-hidden">
                              <div
                                className="h-full bg-civicteal-600 rounded-full"
                                style={{ width: `${pct}%` }}
                              />
                            </div>
                          </div>
                        );
                      })}
                    <p className="text-[11px] text-navy-500 pt-2 border-t border-navy-100">
                      {analytics.disclaimer}
                    </p>
                  </div>
                )}
              </CardContent>
            </Card>
          </div>
        </div>
      )}
    </DashboardLayout>
  );
};
