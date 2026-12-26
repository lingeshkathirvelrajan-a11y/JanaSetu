import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { AlertOctagon, ArrowRight, RefreshCw, ShieldAlert } from 'lucide-react';
import { DashboardLayout } from '../../layouts/DashboardLayout';
import { GovPortalNav } from '../../components/GovPortalNav';
import { Card, CardContent, CardHeader } from '../../components/Card';
import { Badge } from '../../components/Badge';
import { Button } from '../../components/Button';
import { ErrorBanner, LoadingState } from '../../components/FeedbackStates';
import { useAuth } from '../../features/auth/AuthContext';
import { listGovDisputes } from '../../services/govService';
import type { DisputeStatus, GovDispute } from '../../types/gov';
import { isPlatformAdminOnly } from '../../types/issueStatus';
import { DISPUTE_REASON_OPTIONS } from '../../types/issue';
import { formatDateTime } from '../../utils/issueDisplay';

const PAGE_SIZE = 20;
const REASON_LABELS: Record<string, string> = Object.fromEntries(
  DISPUTE_REASON_OPTIONS.map((opt) => [opt.value, opt.label])
);

function disputeBadge(status: DisputeStatus): {
  label: string;
  tone: 'saffron' | 'navy' | 'teal' | 'slate';
} {
  if (status === 'open') return { label: 'Open', tone: 'saffron' };
  if (status === 'under_review') return { label: 'Under Review', tone: 'navy' };
  if (status === 'upheld_reopened') return { label: 'Upheld — Reopened', tone: 'teal' };
  return { label: 'Dismissed', tone: 'slate' };
}

export const GovDisputesPage: React.FC = () => {
  const { user } = useAuth();
  const isRedactedRole = isPlatformAdminOnly(user?.role_codes ?? []);

  const [statusFilter, setStatusFilter] = useState<DisputeStatus | ''>('');
  const [offset, setOffset] = useState(0);
  const [items, setItems] = useState<GovDispute[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(!isRedactedRole);
  const [error, setError] = useState<string | null>(null);

  const loadDisputes = useCallback(async () => {
    if (isRedactedRole) return;
    setLoading(true);
    setError(null);
    try {
      const res = await listGovDisputes({
        status: statusFilter,
        limit: PAGE_SIZE,
        offset,
      });
      setItems(res.items);
      setTotal(res.total);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Unable to load citizen disputes.');
    } finally {
      setLoading(false);
    }
  }, [isRedactedRole, offset, statusFilter]);

  useEffect(() => {
    void loadDisputes();
  }, [loadDisputes]);

  return (
    <DashboardLayout
      title="Citizen Disputes Queue"
      subtitle="Review and resolve citizen disputes strictly within your authorized department and jurisdiction."
      portalLabel="Gov Ops (Simulated)"
      portalTone="saffron"
    >
      <GovPortalNav />

      {isRedactedRole ? (
        <Card className="border-amber-200 bg-amber-50/40">
          <CardContent className="flex items-start gap-2.5 text-sm text-navy-800">
            <ShieldAlert className="w-5 h-5 text-amber-700 shrink-0 mt-0.5" aria-hidden="true" />
            <div>
              <p className="font-semibold text-navy-900">Restricted for Platform Admin</p>
              <p className="text-xs text-navy-700 mt-1">
                Technical platform administration accounts cannot view or decide individual citizen
                disputes. Use an operational supervisor or regional administrator role.
              </p>
            </div>
          </CardContent>
        </Card>
      ) : (
        <Card>
          <CardHeader className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-sm font-semibold text-navy-900 flex items-center gap-2">
              <AlertOctagon className="w-4 h-4 text-saffron-600" aria-hidden="true" />
              Disputes ({total})
            </h2>
            <div className="flex flex-wrap items-center gap-2">
              <select
                aria-label="Filter disputes by status"
                value={statusFilter}
                onChange={(e) => {
                  setStatusFilter(e.target.value as DisputeStatus | '');
                  setOffset(0);
                }}
                className="rounded-lg border border-navy-200 bg-white px-2.5 py-1.5 text-xs"
              >
                <option value="">All Statuses</option>
                <option value="open">Open</option>
                <option value="under_review">Under Review</option>
                <option value="upheld_reopened">Upheld — Reopened</option>
                <option value="dismissed">Dismissed</option>
              </select>
              <Button variant="outline" size="sm" onClick={() => void loadDisputes()}>
                <RefreshCw className="w-3.5 h-3.5" aria-hidden="true" />
                Refresh
              </Button>
            </div>
          </CardHeader>
          <CardContent className="space-y-4">
            {loading && <LoadingState label="Loading scoped disputes..." />}
            {!loading && error && <ErrorBanner title="Failed to load disputes" message={error} />}
            {!loading && !error && items.length === 0 && (
              <p className="text-sm text-navy-500 text-center py-8">
                No disputes match the current filter within your scope.
              </p>
            )}
            {!loading && !error && items.length > 0 && (
              <div className="space-y-3">
                {items.map((d) => {
                  const meta = disputeBadge(d.status);
                  return (
                    <div
                      key={d.id}
                      className="rounded-lg border border-navy-100 p-4 flex flex-wrap items-start justify-between gap-3"
                    >
                      <div className="space-y-1.5 min-w-0 flex-1">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span className="font-mono text-xs font-semibold px-2 py-0.5 rounded bg-navy-50 text-navy-800 border border-navy-200">
                            {d.issue_reference_code}
                          </span>
                          <Badge tone={meta.tone}>{meta.label}</Badge>
                          <Badge tone="slate">{REASON_LABELS[d.reason_code] || d.reason_code}</Badge>
                        </div>
                        <p className="text-sm font-semibold text-navy-900">{d.issue_title}</p>
                        <p className="text-xs text-navy-700 line-clamp-2">{d.description}</p>
                        <p className="text-[11px] text-navy-500">
                          Raised {formatDateTime(d.created_at)}
                          {d.reviewer_name ? ` • Reviewed by ${d.reviewer_name}` : ''}
                        </p>
                      </div>
                      <Link to={`/gov/issues/${d.issue_id}`}>
                        <Button variant="outline" size="sm">
                          Manage Issue
                          <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
                        </Button>
                      </Link>
                    </div>
                  );
                })}
              </div>
            )}

            {!loading && !error && total > PAGE_SIZE && (
              <div className="flex items-center justify-between pt-3 border-t border-navy-100 text-xs">
                <span className="text-navy-500">
                  Showing {offset + 1}–{Math.min(offset + PAGE_SIZE, total)} of {total}
                </span>
                <div className="flex gap-2">
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={offset === 0}
                    onClick={() => setOffset((p) => Math.max(0, p - PAGE_SIZE))}
                  >
                    Previous
                  </Button>
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={offset + PAGE_SIZE >= total}
                    onClick={() => setOffset((p) => p + PAGE_SIZE)}
                  >
                    Next
                  </Button>
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      )}
    </DashboardLayout>
  );
};
