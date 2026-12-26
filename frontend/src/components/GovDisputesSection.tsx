import React, { useCallback, useEffect, useState } from 'react';
import { AlertOctagon, Loader2 } from 'lucide-react';
import { Badge } from './Badge';
import { Button } from './Button';
import { Card, CardContent, CardHeader } from './Card';
import { ErrorBanner, LoadingState } from './FeedbackStates';
import { listGovIssueDisputes, reviewGovDispute } from '../services/govService';
import type { DisputeReviewDecision, GovDispute } from '../types/gov';
import { DISPUTE_REASON_OPTIONS } from '../types/issue';
import { formatDateTime } from '../utils/issueDisplay';

interface GovDisputesSectionProps {
  issueId: string;
  issueStatus: string;
  canReviewDisputes: boolean;
  onIssueUpdated: () => Promise<void>;
}

const REASON_LABELS: Record<string, string> = Object.fromEntries(
  DISPUTE_REASON_OPTIONS.map((opt) => [opt.value, opt.label])
);

function statusMeta(status: string): { label: string; tone: 'saffron' | 'navy' | 'teal' | 'slate' } {
  if (status === 'open') return { label: 'Open', tone: 'saffron' };
  if (status === 'under_review') return { label: 'Under Review', tone: 'navy' };
  if (status === 'upheld_reopened') return { label: 'Upheld — Reopened', tone: 'teal' };
  if (status === 'dismissed') return { label: 'Dismissed', tone: 'slate' };
  return { label: status.replace(/_/g, ' '), tone: 'slate' };
}

export const GovDisputesSection: React.FC<GovDisputesSectionProps> = ({
  issueId,
  issueStatus,
  canReviewDisputes,
  onIssueUpdated,
}) => {
  const [items, setItems] = useState<GovDispute[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [selectedDecision, setSelectedDecision] = useState<Record<string, DisputeReviewDecision>>({});
  const [notes, setNotes] = useState<Record<string, string>>({});
  const [busyId, setBusyId] = useState<string | null>(null);
  const [actionErr, setActionErr] = useState<string | null>(null);
  const [actionOk, setActionOk] = useState<string | null>(null);

  const loadDisputes = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await listGovIssueDisputes(issueId);
      setItems(res.items);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Unable to load disputes.');
    } finally {
      setLoading(false);
    }
  }, [issueId]);

  useEffect(() => {
    void loadDisputes();
  }, [loadDisputes]);

  const handleReview = async (dispute: GovDispute) => {
    if (busyId) return;
    const allowed: DisputeReviewDecision[] =
      dispute.status === 'open'
        ? ['under_review', 'upheld_reopened', 'dismissed']
        : ['upheld_reopened', 'dismissed'];
    const decision = selectedDecision[dispute.id] ?? allowed[0];
    const resolutionNote = (notes[dispute.id] ?? '').trim();
    if (resolutionNote.length < 5) {
      setActionErr('Resolution note must be at least 5 characters.');
      return;
    }

    const effect =
      decision === 'upheld_reopened'
        ? 'reopen this issue (preserving prior evidence & verification)'
        : decision === 'dismissed'
          ? 'dismiss the dispute and close this issue'
          : 'mark this dispute Under Review';
    if (!window.confirm(`Confirm decision "${statusMeta(decision).label}"? This will ${effect}.`)) {
      return;
    }

    setBusyId(dispute.id);
    setActionErr(null);
    setActionOk(null);
    try {
      const res = await reviewGovDispute(issueId, dispute.id, {
        decision,
        resolution_note: resolutionNote,
      });
      setNotes((prev) => ({ ...prev, [dispute.id]: '' }));
      setActionOk(
        `Dispute updated to "${statusMeta(res.dispute.status).label}". Issue status: ${res.new_issue_status}.`
      );
      await Promise.all([loadDisputes(), onIssueUpdated()]);
    } catch (err: unknown) {
      setActionErr(err instanceof Error ? err.message : 'Dispute review failed.');
    } finally {
      setBusyId(null);
    }
  };

  return (
    <Card>
      <CardHeader>
        <h2 className="text-sm font-semibold text-navy-900 flex items-center gap-2">
          <AlertOctagon className="w-4 h-4 text-saffron-600" aria-hidden="true" />
          Citizen Disputes &amp; Review ({items.length})
        </h2>
      </CardHeader>
      <CardContent className="space-y-4 text-xs">
        {loading && <LoadingState label="Loading dispute records..." />}
        {!loading && error && <ErrorBanner title="Could not load disputes" message={error} />}
        {actionErr && <ErrorBanner title="Review failed" message={actionErr} />}
        {actionOk && (
          <p className="text-xs font-medium text-civicteal-800 bg-civicteal-50 border border-civicteal-200 rounded px-3 py-2">
            {actionOk}
          </p>
        )}

        {!loading && !error && items.length === 0 && (
          <p className="text-navy-500">No citizen disputes recorded for this issue.</p>
        )}

        {!loading && !error && items.length > 0 && (
          <ol className="space-y-3">
            {items.map((d) => {
              const meta = statusMeta(d.status);
              const isActionable = d.status === 'open' || d.status === 'under_review';
              const options: Array<[DisputeReviewDecision, string]> =
                d.status === 'open'
                  ? [
                      ['under_review', 'Mark Under Review (stay Disputed)'],
                      ['upheld_reopened', 'Uphold & Reopen Issue'],
                      ['dismissed', 'Dismiss & Close Issue'],
                    ]
                  : [
                      ['upheld_reopened', 'Uphold & Reopen Issue'],
                      ['dismissed', 'Dismiss & Close Issue'],
                    ];
              const activeDecision = selectedDecision[d.id] ?? options[0][0];

              return (
                <li
                  key={d.id}
                  className="rounded-lg border border-navy-100 bg-navy-50/40 p-3.5 space-y-2.5"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <Badge tone={meta.tone}>{meta.label}</Badge>
                      <Badge tone="slate">{REASON_LABELS[d.reason_code] || d.reason_code}</Badge>
                    </div>
                    <span className="text-navy-500">{formatDateTime(d.created_at)}</span>
                  </div>
                  <p className="text-sm text-navy-800 whitespace-pre-line">{d.description}</p>
                  {d.resolution_note && (
                    <p className="text-xs text-navy-700 bg-white border border-navy-100 rounded px-2.5 py-2">
                      <span className="font-semibold text-navy-900">
                        Review note ({d.reviewer_name || 'Authorized Reviewer'}):{' '}
                      </span>
                      {d.resolution_note}
                    </p>
                  )}

                  {canReviewDisputes && isActionable && issueStatus === 'disputed' && (
                    <div className="pt-2 border-t border-navy-200 space-y-2">
                      <select
                        aria-label="Dispute review decision"
                        value={activeDecision}
                        disabled={busyId === d.id}
                        onChange={(e) =>
                          setSelectedDecision((prev) => ({
                            ...prev,
                            [d.id]: e.target.value as DisputeReviewDecision,
                          }))
                        }
                        className="w-full rounded border border-navy-200 bg-white px-2.5 py-1.5 text-xs"
                      >
                        {options.map(([val, label]) => (
                          <option key={val} value={val}>
                            {label}
                          </option>
                        ))}
                      </select>
                      <textarea
                        rows={2}
                        maxLength={2000}
                        disabled={busyId === d.id}
                        value={notes[d.id] ?? ''}
                        onChange={(e) => setNotes((prev) => ({ ...prev, [d.id]: e.target.value }))}
                        placeholder="Mandatory review note explaining decision (min 5 chars)..."
                        className="w-full rounded border border-navy-200 bg-white px-2.5 py-1.5 text-xs"
                      />
                      <div className="flex justify-end">
                        <Button
                          size="sm"
                          variant="primary"
                          disabled={busyId === d.id}
                          onClick={() => void handleReview(d)}
                        >
                          {busyId === d.id ? (
                            <>
                              <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />
                              Saving...
                            </>
                          ) : (
                            'Save Dispute Decision'
                          )}
                        </Button>
                      </div>
                    </div>
                  )}
                </li>
              );
            })}
          </ol>
        )}
      </CardContent>
    </Card>
  );
};
