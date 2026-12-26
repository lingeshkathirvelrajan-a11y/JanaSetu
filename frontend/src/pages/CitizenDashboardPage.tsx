import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  Bot,
  ChevronLeft,
  ChevronRight,
  FilePlus2,
  FileText,
  Info,
  RefreshCw,
} from 'lucide-react';
import { DashboardLayout } from '../layouts/DashboardLayout';
import { openCivicAssistant } from '../components/CivicAssistantWidget';
import { Card, CardContent, CardHeader } from '../components/Card';
import { Badge } from '../components/Badge';
import { Button } from '../components/Button';
import { ErrorBanner, LoadingState } from '../components/FeedbackStates';
import { useAuth } from '../features/auth/AuthContext';
import { useNotifications } from '../features/notifications/NotificationContext';
import { useLanguage } from '../contexts/LanguageContext';
import { apiRequest } from '../services/api';
import { listMyIssues } from '../services/issueService';
import type { CitizenIssueResponse } from '../types/issue';
import {
  formatShortDate,
  getPriorityDisplay,
  getStatusDisplay,
  OPEN_ISSUE_STATUSES,
  RESOLVED_ISSUE_STATUSES,
} from '../utils/issueDisplay';

interface CitizenOverviewResponse {
  message: string;
  portal: string;
  my_issues_count: number;
  unread_notifications: number;
  next_milestone: string;
  permissions: string[];
}

interface StatusSummaryCounts {
  open: number;
  resolved: number;
  isPartial: boolean;
}

const PAGE_SIZE = 10;
const SUMMARY_LIMIT = 100;

function computeStatusCounts(
  items: CitizenIssueResponse[],
  total: number
): StatusSummaryCounts {
  let open = 0;
  let resolved = 0;
  for (const item of items) {
    if (OPEN_ISSUE_STATUSES.has(item.status)) open += 1;
    if (RESOLVED_ISSUE_STATUSES.has(item.status)) resolved += 1;
  }
  return { open, resolved, isPartial: total > items.length };
}

export const CitizenDashboardPage: React.FC = () => {
  const { user } = useAuth();
  const { unreadCount, unreadLoaded, refreshUnreadCount } = useNotifications();
  const { t } = useLanguage();
  const canViewOwnIssues = Boolean(user?.permissions.includes('issue:view_own'));
  const canCreateIssue = Boolean(user?.permissions.includes('issue:create'));

  const [overview, setOverview] = useState<CitizenOverviewResponse | null>(null);
  const [overviewLoading, setOverviewLoading] = useState(true);
  const [overviewError, setOverviewError] = useState<string | null>(null);

  const [issues, setIssues] = useState<CitizenIssueResponse[]>([]);
  const [totalIssues, setTotalIssues] = useState(0);
  const [offset, setOffset] = useState(0);
  const [issuesLoading, setIssuesLoading] = useState(false);
  const [issuesError, setIssuesError] = useState<string | null>(null);
  const [statusCounts, setStatusCounts] = useState<StatusSummaryCounts | null>(null);

  const loadOverview = useCallback(async () => {
    setOverviewLoading(true);
    try {
      const res = await apiRequest<CitizenOverviewResponse>('/citizen/overview');
      setOverview(res);
      setOverviewError(null);
    } catch (err: unknown) {
      setOverviewError(
        err instanceof Error ? err.message : 'Unable to load citizen overview.'
      );
    } finally {
      setOverviewLoading(false);
    }
  }, []);

  const loadIssuesPage = useCallback(
    async (nextOffset: number) => {
      if (!canViewOwnIssues) return;
      setIssuesLoading(true);
      try {
        const res = await listMyIssues(PAGE_SIZE, nextOffset);
        setIssues(res.items);
        setTotalIssues(res.total);
        setOffset(res.offset);
        setIssuesError(null);

        if (res.offset === 0 && res.total <= res.items.length) {
          setStatusCounts(computeStatusCounts(res.items, res.total));
        }
      } catch (err: unknown) {
        setIssuesError(
          err instanceof Error ? err.message : 'Unable to load your submitted reports.'
        );
      } finally {
        setIssuesLoading(false);
      }
    },
    [canViewOwnIssues]
  );

  const loadStatusSummary = useCallback(async () => {
    if (!canViewOwnIssues) return;
    try {
      const res = await listMyIssues(SUMMARY_LIMIT, 0);
      setStatusCounts(computeStatusCounts(res.items, res.total));
    } catch {
      // Non-fatal: paginated list handles its own visible error banner.
    }
  }, [canViewOwnIssues]);

  useEffect(() => {
    void loadOverview();
  }, [loadOverview]);

  useEffect(() => {
    if (canViewOwnIssues) {
      void loadIssuesPage(0);
      void loadStatusSummary();
    } else {
      setIssues([]);
      setTotalIssues(0);
      setOffset(0);
      setStatusCounts(null);
      setIssuesError(null);
    }
  }, [canViewOwnIssues, loadIssuesPage, loadStatusSummary]);

  const handleRefresh = () => {
    void loadOverview();
    void refreshUnreadCount();
    if (canViewOwnIssues) {
      void loadIssuesPage(offset);
      void loadStatusSummary();
    }
  };

  const hasPrev = offset > 0;
  const hasNext = offset + issues.length < totalIssues;
  const showingFrom = totalIssues === 0 ? 0 : offset + 1;
  const showingTo = offset + issues.length;

  return (
    <DashboardLayout
      title={t('citizen.dashboardTitle')}
      subtitle={t('citizen.dashboardSubtitle')}
      portalLabel={t('citizen.portalLabel')}
      portalTone="navy"
    >
      {overviewLoading && !overview && <LoadingState label="Loading citizen workspace..." />}
      {overviewError && (
        <div className="mb-5">
          <ErrorBanner title="Unable to load dashboard summary" message={overviewError} />
        </div>
      )}

      {overview && (
        <div className="space-y-6">
          {/* Action bar */}
          <div className="flex flex-wrap items-center justify-between gap-3">
            <p className="text-sm text-navy-600">
              {t('citizen.demoDatasetNotice')}
            </p>
            <div className="flex flex-wrap items-center gap-2.5">
              <Button variant="outline" size="sm" onClick={handleRefresh}>
                <RefreshCw className="w-3.5 h-3.5" aria-hidden="true" />
                {t('common.refresh')}
              </Button>
              <Button variant="outline" size="sm" onClick={openCivicAssistant}>
                <Bot className="w-3.5 h-3.5 text-civicteal-700" aria-hidden="true" />
                {t('assistant.askButtonLabel')}
              </Button>
              {canCreateIssue && (
                <Link to="/citizen/report">
                  <Button variant="accent" size="sm">
                    <FilePlus2 className="w-3.5 h-3.5" aria-hidden="true" />
                    {t('citizen.reportAnIssue')}
                  </Button>
                </Link>
              )}
            </div>
          </div>

          {/* KPI cards */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <Card>
              <CardContent>
                <p className="text-xs text-navy-500 font-medium">{t('citizen.totalReports')}</p>
                <p className="text-3xl font-bold text-navy-900 mt-1">
                  {overview.my_issues_count}
                </p>
                <p className="text-[11px] text-navy-500 mt-1">{t('citizen.totalReportsSub')}</p>
              </CardContent>
            </Card>
            <Card>
              <CardContent>
                <p className="text-xs text-navy-500 font-medium">{t('citizen.openReports')}</p>
                <p className="text-3xl font-bold text-navy-900 mt-1">
                  {canViewOwnIssues ? (statusCounts ? statusCounts.open : '…') : '—'}
                </p>
                <p className="text-[11px] text-navy-500 mt-1">
                  {!canViewOwnIssues
                    ? 'Requires citizen report access'
                    : statusCounts?.isPartial
                      ? 'From your 100 most recent reports'
                      : t('citizen.openReportsSub')}
                </p>
              </CardContent>
            </Card>
            <Card>
              <CardContent>
                <p className="text-xs text-navy-500 font-medium">{t('citizen.resolvedReports')}</p>
                <p className="text-3xl font-bold text-civicteal-700 mt-1">
                  {canViewOwnIssues ? (statusCounts ? statusCounts.resolved : '…') : '—'}
                </p>
                <p className="text-[11px] text-navy-500 mt-1">
                  {!canViewOwnIssues
                    ? 'Requires citizen report access'
                    : statusCounts?.isPartial
                      ? 'From your 100 most recent reports'
                      : t('citizen.resolvedReportsSub')}
                </p>
              </CardContent>
            </Card>
            <Link
              to="/notifications"
              className="block rounded-xl focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-navy-500 focus-visible:ring-offset-2"
              aria-label={`${t('citizen.unreadNotifications')}: ${unreadLoaded ? unreadCount : overview.unread_notifications}. ${t('citizen.viewNotifications')}.`}
            >
              <Card className="h-full hover:border-navy-300 hover:shadow-md transition-all">
                <CardContent>
                  <p className="text-xs text-navy-500 font-medium">{t('citizen.unreadNotifications')}</p>
                  <p className="text-3xl font-bold text-navy-900 mt-1">
                    {unreadLoaded ? unreadCount : overview.unread_notifications}
                  </p>
                  <p className="text-[11px] text-civicteal-700 font-medium mt-1 inline-flex items-center gap-1">
                    {t('citizen.viewNotifications')}
                    <ArrowRight className="w-3 h-3" aria-hidden="true" />
                  </p>
                </CardContent>
              </Card>
            </Link>
          </div>

          {/* RBAC guard notice for roles without issue:view_own (e.g., platform_admin) */}
          {!canViewOwnIssues && (
            <Card className="border-blue-200 bg-blue-50/50">
              <CardContent className="flex items-start gap-3">
                <Info className="w-5 h-5 text-blue-700 mt-0.5 shrink-0" aria-hidden="true" />
                <div className="text-sm text-navy-800 space-y-1">
                  <p className="font-semibold">Personal citizen reports are not available for this role</p>
                  <p className="text-navy-600">
                    Your current account does not hold the{' '}
                    <code className="px-1 py-0.5 bg-white border border-navy-200 rounded text-xs">
                      issue:view_own
                    </code>{' '}
                    permission. To submit and track personal civic issues, sign in with a Registered
                    Citizen account. Use the Admin or Government portals for oversight views.
                  </p>
                  <div className="flex flex-wrap gap-2 pt-2">
                    <Link to="/transparency">
                      <Button variant="outline" size="sm">
                        Public Transparency
                        <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
                      </Button>
                    </Link>
                  </div>
                </div>
              </CardContent>
            </Card>
          )}

          {/* My Reports */}
          {canViewOwnIssues && (
            <Card>
              <CardHeader className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                <div>
                  <h2 className="text-base font-semibold text-navy-900 flex items-center gap-2">
                    <FileText className="w-4 h-4 text-saffron-600" aria-hidden="true" />
                    {t('citizen.myRecentReports')}
                  </h2>
                  <p className="text-xs text-navy-500 mt-0.5">
                    {totalIssues > 0
                      ? `${showingFrom}–${showingTo} ${t('common.of')} ${totalIssues}`
                      : 'Reports you submit appear here with live status and priority'}
                  </p>
                </div>
                {totalIssues > 0 && (
                  <span className="text-xs text-navy-500">{t('citizen.newestFirst')}</span>
                )}
              </CardHeader>

              <CardContent className="p-0">
                {issuesLoading && <LoadingState label="Loading your civic reports..." />}

                {!issuesLoading && issuesError && (
                  <div className="p-5 space-y-3">
                    <ErrorBanner title="Could not load My Reports" message={issuesError} />
                    <Button variant="outline" size="sm" onClick={() => void loadIssuesPage(offset)}>
                      Try Again
                    </Button>
                  </div>
                )}

                {!issuesLoading && !issuesError && issues.length === 0 && (
                  <div className="px-6 py-12 text-center space-y-3">
                    <div className="mx-auto w-11 h-11 rounded-full bg-navy-50 text-navy-500 flex items-center justify-center">
                      <FileText className="w-5 h-5" aria-hidden="true" />
                    </div>
                    <div>
                      <p className="text-sm font-semibold text-navy-900">
                        {t('citizen.noReportsTitle')}
                      </p>
                      <p className="text-xs text-navy-500 mt-1 max-w-md mx-auto">
                        {t('citizen.noReportsDesc')}
                      </p>
                    </div>
                    {canCreateIssue && (
                      <div className="pt-1">
                        <Link to="/citizen/report">
                          <Button variant="accent" size="sm">
                            <FilePlus2 className="w-3.5 h-3.5" aria-hidden="true" />
                            {t('citizen.reportFirstIssue')}
                          </Button>
                        </Link>
                      </div>
                    )}
                  </div>
                )}

                {!issuesLoading && !issuesError && issues.length > 0 && (
                  <>
                    {/* Desktop table */}
                    <div className="hidden md:block overflow-x-auto">
                      <table className="w-full text-sm text-left border-collapse">
                        <thead className="bg-navy-50/70 text-xs uppercase tracking-wide text-navy-600 border-b border-navy-100">
                          <tr>
                            <th className="py-3 px-5 font-semibold">{t('citizen.reference')}</th>
                            <th className="py-3 px-5 font-semibold">{t('citizen.issueTitle')}</th>
                            <th className="py-3 px-5 font-semibold">{t('citizen.status')}</th>
                            <th className="py-3 px-5 font-semibold">{t('citizen.priority')}</th>
                            <th className="py-3 px-5 font-semibold">{t('citizen.submitted')}</th>
                            <th className="py-3 px-5 font-semibold text-right">{t('citizen.action')}</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-navy-100">
                          {issues.map((issue) => {
                            const statusMeta = getStatusDisplay(issue.status);
                            const priorityMeta = getPriorityDisplay(issue.priority_level);
                            const statusLabel = t(`issue.statusLabels.${issue.status}`);
                            return (
                              <tr key={issue.id} className="hover:bg-navy-50/40 transition-colors">
                                <td className="py-3.5 px-5 font-mono text-xs font-medium text-navy-700 whitespace-nowrap">
                                  {issue.reference_code}
                                </td>
                                <td className="py-3.5 px-5 max-w-sm">
                                  <p className="font-medium text-navy-900 truncate" title={issue.title}>
                                    {issue.title}
                                  </p>
                                  <p className="text-xs text-navy-500 mt-0.5 truncate">
                                    {issue.category_name} • {issue.region_name}
                                  </p>
                                </td>
                                <td className="py-3.5 px-5 whitespace-nowrap">
                                  <Badge tone={statusMeta.tone}>
                                    {statusLabel.startsWith('issue.statusLabels.') ? statusMeta.label : statusLabel}
                                  </Badge>
                                </td>
                                <td className="py-3.5 px-5 whitespace-nowrap">
                                  <Badge tone={priorityMeta.tone}>
                                    {priorityMeta.label} ({Math.round(issue.priority_score)})
                                  </Badge>
                                </td>
                                <td className="py-3.5 px-5 text-xs text-navy-600 whitespace-nowrap">
                                  {formatShortDate(issue.submitted_at)}
                                </td>
                                <td className="py-3.5 px-5 text-right whitespace-nowrap">
                                  <Link
                                    to={`/citizen/issues/${issue.id}`}
                                    className="inline-flex items-center gap-1 text-xs font-semibold text-civicteal-700 hover:text-civicteal-800 hover:underline"
                                  >
                                    {t('citizen.viewDetails')}
                                    <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
                                  </Link>
                                </td>
                              </tr>
                            );
                          })}
                        </tbody>
                      </table>
                    </div>

                    {/* Mobile cards */}
                    <div className="md:hidden divide-y divide-navy-100">
                      {issues.map((issue) => {
                        const statusMeta = getStatusDisplay(issue.status);
                        const priorityMeta = getPriorityDisplay(issue.priority_level);
                        const statusLabel = t(`issue.statusLabels.${issue.status}`);
                        return (
                          <div key={issue.id} className="p-4 space-y-2.5">
                            <div className="flex items-start justify-between gap-2">
                              <span className="font-mono text-xs font-medium text-navy-600">
                                {issue.reference_code}
                              </span>
                              <span className="text-xs text-navy-500">
                                {formatShortDate(issue.submitted_at)}
                              </span>
                            </div>
                            <p className="text-sm font-semibold text-navy-900 break-words">{issue.title}</p>
                            <p className="text-xs text-navy-500 break-words">
                              {issue.category_name} • {issue.region_name}
                            </p>
                            <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                              <div className="flex flex-wrap gap-1.5">
                                <Badge tone={statusMeta.tone}>
                                  {statusLabel.startsWith('issue.statusLabels.') ? statusMeta.label : statusLabel}
                                </Badge>
                                <Badge tone={priorityMeta.tone}>
                                  {priorityMeta.label} ({Math.round(issue.priority_score)})
                                </Badge>
                              </div>
                              <Link
                                to={`/citizen/issues/${issue.id}`}
                                className="inline-flex items-center gap-1 text-xs font-semibold text-civicteal-700 hover:underline"
                              >
                                {t('citizen.viewDetails')}
                                <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
                              </Link>
                            </div>
                          </div>
                        );
                      })}
                    </div>

                    {/* Pagination */}
                    {totalIssues > PAGE_SIZE && (
                      <div className="flex flex-wrap items-center justify-between gap-3 px-5 py-3.5 border-t border-navy-100 bg-navy-50/40">
                        <p className="text-xs text-navy-600">
                          {t('common.page')} {Math.floor(offset / PAGE_SIZE) + 1} {t('common.of')}{' '}
                          {Math.ceil(totalIssues / PAGE_SIZE)}
                        </p>
                        <div className="flex items-center gap-2">
                          <Button
                            variant="outline"
                            size="sm"
                            disabled={!hasPrev}
                            onClick={() => void loadIssuesPage(Math.max(0, offset - PAGE_SIZE))}
                          >
                            <ChevronLeft className="w-3.5 h-3.5" aria-hidden="true" />
                            {t('citizen.previous')}
                          </Button>
                          <Button
                            variant="outline"
                            size="sm"
                            disabled={!hasNext}
                            onClick={() => void loadIssuesPage(offset + PAGE_SIZE)}
                          >
                            {t('citizen.next')}
                            <ChevronRight className="w-3.5 h-3.5" aria-hidden="true" />
                          </Button>
                        </div>
                      </div>
                    )}
                  </>
                )}
              </CardContent>
            </Card>
          )}
        </div>
      )}
    </DashboardLayout>
  );
};
