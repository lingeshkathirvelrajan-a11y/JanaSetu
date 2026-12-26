import React, { useCallback, useEffect, useState } from 'react';
import { AlertOctagon, CheckCircle2, Info, Loader2, Star } from 'lucide-react';
import { Badge } from './Badge';
import { Button } from './Button';
import { Card, CardContent, CardHeader } from './Card';
import { ErrorBanner, LoadingState } from './FeedbackStates';
import {
  createIssueDispute,
  listMyIssueDisputes,
  listMyIssueFeedback,
  submitIssueFeedback,
} from '../services/issueService';
import {
  DISPUTE_REASON_OPTIONS,
  type CitizenDispute,
  type CitizenFeedback,
  type DisputeReasonCode,
} from '../types/issue';
import { formatDateTime } from '../utils/issueDisplay';

interface CitizenFeedbackDisputeSectionProps {
  issueId: string;
  issueStatus: string;
  onIssueUpdated: () => Promise<void>;
}

const REASON_LABELS: Record<string, string> = Object.fromEntries(
  DISPUTE_REASON_OPTIONS.map((opt) => [opt.value, opt.label])
);

function getDisputeStatusMeta(status: string): {
  label: string;
  tone: 'saffron' | 'navy' | 'teal' | 'slate';
} {
  if (status === 'open') return { label: 'Open', tone: 'saffron' };
  if (status === 'under_review') return { label: 'Under Review', tone: 'navy' };
  if (status === 'upheld_reopened') return { label: 'Upheld — Reopened', tone: 'teal' };
  if (status === 'dismissed') return { label: 'Dismissed', tone: 'slate' };
  return { label: status.replace(/_/g, ' '), tone: 'slate' };
}

export const CitizenFeedbackDisputeSection: React.FC<CitizenFeedbackDisputeSectionProps> = ({
  issueId,
  issueStatus,
  onIssueUpdated,
}) => {
  // Feedback state
  const [feedbackItems, setFeedbackItems] = useState<CitizenFeedback[]>([]);
  const [fbLoading, setFbLoading] = useState(true);
  const [fbError, setFbError] = useState<string | null>(null);
  const [rating, setRating] = useState<number | null>(null);
  const [isSatisfied, setIsSatisfied] = useState<boolean | null>(null);
  const [comment, setComment] = useState('');
  const [confirmClosure, setConfirmClosure] = useState(false);
  const [fbSaving, setFbSaving] = useState(false);
  const [fbSubmitErr, setFbSubmitErr] = useState<string | null>(null);
  const [fbSubmitOk, setFbSubmitOk] = useState<string | null>(null);

  // Dispute state
  const [disputes, setDisputes] = useState<CitizenDispute[]>([]);
  const [dispLoading, setDispLoading] = useState(true);
  const [dispError, setDispError] = useState<string | null>(null);
  const [reasonCode, setReasonCode] = useState<DisputeReasonCode>('not_fixed');
  const [description, setDescription] = useState('');
  const [dispSaving, setDispSaving] = useState(false);
  const [dispSubmitErr, setDispSubmitErr] = useState<string | null>(null);
  const [dispSubmitOk, setDispSubmitOk] = useState<string | null>(null);

  const loadFeedback = useCallback(async () => {
    setFbLoading(true);
    setFbError(null);
    try {
      const res = await listMyIssueFeedback(issueId);
      setFeedbackItems(res.items);
    } catch (err: unknown) {
      setFbError(err instanceof Error ? err.message : 'Unable to load your feedback.');
    } finally {
      setFbLoading(false);
    }
  }, [issueId]);

  const loadDisputes = useCallback(async () => {
    setDispLoading(true);
    setDispError(null);
    try {
      const res = await listMyIssueDisputes(issueId);
      setDisputes(res.items);
    } catch (err: unknown) {
      setDispError(err instanceof Error ? err.message : 'Unable to load dispute history.');
    } finally {
      setDispLoading(false);
    }
  }, [issueId]);

  useEffect(() => {
    void loadFeedback();
    void loadDisputes();
  }, [loadFeedback, loadDisputes]);

  const reporterFeedback = feedbackItems.find((fb) => fb.feedback_type === 'reporter') ?? null;
  const feedbackEligible = issueStatus === 'resolved' || issueStatus === 'closed';
  const hasActiveDispute = disputes.some((d) => d.status === 'open' || d.status === 'under_review');
  const disputeEligible =
    (issueStatus === 'pending_verification' || issueStatus === 'resolved') && !hasActiveDispute;

  const handleFeedbackSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (fbSaving) return;
    if (rating === null && isSatisfied === null) {
      setFbSubmitErr('Please choose a rating (1–5) or indicate whether you are satisfied.');
      return;
    }
    if (confirmClosure && isSatisfied === false) {
      setFbSubmitErr('Cannot confirm closure while dissatisfied. Please raise a dispute instead.');
      return;
    }

    setFbSaving(true);
    setFbSubmitErr(null);
    setFbSubmitOk(null);
    try {
      const res = await submitIssueFeedback(issueId, {
        rating,
        is_satisfied: isSatisfied,
        comment: comment.trim() || null,
        confirm_closure: issueStatus === 'resolved' && confirmClosure,
      });
      setComment('');
      setConfirmClosure(false);
      setFbSubmitOk(
        res.status_changed
          ? `Feedback recorded and issue closed (${res.new_issue_status}).`
          : 'Thank you — your feedback has been recorded.'
      );
      await loadFeedback();
      if (res.status_changed) {
        await onIssueUpdated();
      }
    } catch (err: unknown) {
      setFbSubmitErr(err instanceof Error ? err.message : 'Unable to submit feedback.');
    } finally {
      setFbSaving(false);
    }
  };

  const handleDisputeSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (dispSaving) return;
    const cleanDesc = description.trim();
    if (cleanDesc.length < 10) {
      setDispSubmitErr('Please provide at least 10 characters explaining the dispute.');
      return;
    }
    const ok = window.confirm(
      'Raise a dispute on this issue? Its status will move to "Disputed" for supervisor review.'
    );
    if (!ok) return;

    setDispSaving(true);
    setDispSubmitErr(null);
    setDispSubmitOk(null);
    try {
      const res = await createIssueDispute(issueId, {
        reason_code: reasonCode,
        description: cleanDesc,
      });
      setDescription('');
      setDispSubmitOk(
        `Dispute submitted. Issue moved from ${res.previous_issue_status} to ${res.new_issue_status} for independent review.`
      );
      await Promise.all([loadDisputes(), onIssueUpdated()]);
    } catch (err: unknown) {
      setDispSubmitErr(err instanceof Error ? err.message : 'Unable to submit dispute.');
    } finally {
      setDispSaving(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* 1. Reporter Feedback */}
      <Card>
        <CardHeader>
          <h2 className="text-sm font-semibold text-navy-900 flex items-center gap-2">
            <Star className="w-4 h-4 text-saffron-600" aria-hidden="true" />
            Resolution Feedback
          </h2>
        </CardHeader>
        <CardContent className="space-y-4 text-xs">
          {fbLoading && <LoadingState label="Loading your feedback..." />}
          {!fbLoading && fbError && <ErrorBanner title="Could not load feedback" message={fbError} />}

          {!fbLoading && !fbError && reporterFeedback && (
            <div className="rounded-lg border border-civicteal-200 bg-civicteal-50/40 p-3.5 space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge tone="teal">Reporter Feedback Submitted</Badge>
                  {reporterFeedback.rating !== null && (
                    <Badge tone="saffron">Rating: {reporterFeedback.rating} / 5</Badge>
                  )}
                  {reporterFeedback.is_satisfied !== null && (
                    <Badge tone={reporterFeedback.is_satisfied ? 'teal' : 'red'}>
                      {reporterFeedback.is_satisfied ? 'Satisfied' : 'Not Satisfied'}
                    </Badge>
                  )}
                </div>
                <span className="text-navy-500">{formatDateTime(reporterFeedback.created_at)}</span>
              </div>
              {reporterFeedback.comment && (
                <p className="text-sm text-navy-800 whitespace-pre-line">{reporterFeedback.comment}</p>
              )}
            </div>
          )}

          {!fbLoading && !fbError && !reporterFeedback && feedbackEligible && (
            <form onSubmit={handleFeedbackSubmit} className="space-y-3">
              <div>
                <p className="font-medium text-navy-800 mb-1.5">Quality rating (1–5)</p>
                <div className="flex flex-wrap gap-1.5">
                  {[1, 2, 3, 4, 5].map((num) => (
                    <button
                      key={num}
                      type="button"
                      onClick={() => setRating((curr) => (curr === num ? null : num))}
                      className={`px-3 py-1.5 rounded-lg border text-xs font-semibold transition-colors ${
                        rating === num
                          ? 'bg-navy-900 text-white border-navy-900'
                          : 'bg-white text-navy-700 border-navy-200 hover:bg-navy-50'
                      }`}
                    >
                      {num} ★
                    </button>
                  ))}
                </div>
              </div>

              <div>
                <p className="font-medium text-navy-800 mb-1.5">Are you satisfied with the resolution?</p>
                <div className="flex flex-wrap gap-2">
                  {(
                    [
                      [true, 'Yes, satisfied'],
                      [false, 'No, not satisfied'],
                    ] as Array<[boolean, string]>
                  ).map(([val, label]) => (
                    <button
                      key={label}
                      type="button"
                      onClick={() => {
                        setIsSatisfied((curr) => (curr === val ? null : val));
                        if (val === false) setConfirmClosure(false);
                      }}
                      className={`px-3 py-1.5 rounded-lg border text-xs font-medium ${
                        isSatisfied === val
                          ? 'bg-navy-900 text-white border-navy-900'
                          : 'bg-white text-navy-700 border-navy-200 hover:bg-navy-50'
                      }`}
                    >
                      {label}
                    </button>
                  ))}
                </div>
              </div>

              <div>
                <label htmlFor="cit-fb-comment" className="block font-medium text-navy-800 mb-1">
                  Optional comment ({comment.length}/2000)
                </label>
                <textarea
                  id="cit-fb-comment"
                  rows={2}
                  maxLength={2000}
                  disabled={fbSaving}
                  value={comment}
                  onChange={(e) => setComment(e.target.value)}
                  placeholder="Share factual feedback about the completed work..."
                  className="w-full rounded-lg border border-navy-200 px-3 py-2 text-xs bg-white"
                />
              </div>

              {issueStatus === 'resolved' && isSatisfied !== false && (
                <label className="flex items-start gap-2 cursor-pointer text-navy-700">
                  <input
                    type="checkbox"
                    checked={confirmClosure}
                    onChange={(e) => setConfirmClosure(e.target.checked)}
                    className="mt-0.5"
                  />
                  <span>Confirm satisfaction and mark this issue as Closed.</span>
                </label>
              )}

              {fbSubmitErr && <ErrorBanner title="Feedback failed" message={fbSubmitErr} />}
              {fbSubmitOk && (
                <p className="text-xs font-medium text-civicteal-800 bg-civicteal-50 border border-civicteal-200 rounded px-3 py-2 flex items-center gap-1.5">
                  <CheckCircle2 className="w-4 h-4 shrink-0" aria-hidden="true" />
                  {fbSubmitOk}
                </p>
              )}

              <div className="flex justify-end">
                <Button type="submit" size="sm" disabled={fbSaving}>
                  {fbSaving ? (
                    <>
                      <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />
                      Submitting...
                    </>
                  ) : (
                    'Submit Feedback'
                  )}
                </Button>
              </div>
            </form>
          )}

          {!fbLoading && !fbError && !reporterFeedback && !feedbackEligible && (
            <p className="text-navy-500 flex items-start gap-1.5">
              <Info className="w-3.5 h-3.5 mt-0.5 shrink-0" aria-hidden="true" />
              Resolution feedback opens once this report reaches Resolved or Closed status.
            </p>
          )}
        </CardContent>
      </Card>

      {/* 2. Citizen Disputes & History */}
      <Card>
        <CardHeader>
          <h2 className="text-sm font-semibold text-navy-900 flex items-center gap-2">
            <AlertOctagon className="w-4 h-4 text-saffron-600" aria-hidden="true" />
            Disputes &amp; Review History ({disputes.length})
          </h2>
        </CardHeader>
        <CardContent className="space-y-4 text-xs">
          {dispLoading && <LoadingState label="Loading dispute history..." />}
          {!dispLoading && dispError && <ErrorBanner title="Could not load disputes" message={dispError} />}

          {!dispLoading && !dispError && disputes.length > 0 && (
            <ol className="space-y-3">
              {disputes.map((d) => {
                const meta = getDisputeStatusMeta(d.status);
                return (
                  <li
                    key={d.id}
                    className="rounded-lg border border-navy-100 bg-navy-50/40 p-3.5 space-y-2"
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
                      <div className="rounded border border-navy-200 bg-white px-3 py-2 text-xs text-navy-700">
                        <span className="font-semibold text-navy-900">Official review note: </span>
                        {d.resolution_note}
                        {d.resolved_at && (
                          <span className="block text-[11px] text-navy-500 mt-0.5">
                            Decided {formatDateTime(d.resolved_at)}
                          </span>
                        )}
                      </div>
                    )}
                  </li>
                );
              })}
            </ol>
          )}

          {!dispLoading && !dispError && disputes.length === 0 && (
            <p className="text-navy-500">No disputes have been raised for this issue.</p>
          )}

          {!dispLoading && !dispError && disputeEligible && (
            <form
              onSubmit={handleDisputeSubmit}
              className="rounded-lg border border-amber-200 bg-amber-50/40 p-4 space-y-3"
            >
              <p className="font-semibold text-navy-900">Raise a Dispute</p>
              <p className="text-[11px] text-navy-600">
                Raising a dispute requests independent supervisor review. It does not automatically
                reverse verification records or establish misconduct.
              </p>

              <div>
                <label htmlFor="cit-disp-reason" className="block font-medium text-navy-800 mb-1">
                  Reason *
                </label>
                <select
                  id="cit-disp-reason"
                  value={reasonCode}
                  disabled={dispSaving}
                  onChange={(e) => setReasonCode(e.target.value as DisputeReasonCode)}
                  className="w-full rounded-lg border border-navy-200 px-2.5 py-2 text-xs bg-white"
                >
                  {DISPUTE_REASON_OPTIONS.map((opt) => (
                    <option key={opt.value} value={opt.value}>
                      {opt.label}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label htmlFor="cit-disp-desc" className="block font-medium text-navy-800 mb-1">
                  Explanation * ({description.length}/2000, min 10 chars)
                </label>
                <textarea
                  id="cit-disp-desc"
                  rows={3}
                  maxLength={2000}
                  disabled={dispSaving}
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder="Describe clearly what remains incomplete or inaccurate..."
                  className="w-full rounded-lg border border-navy-200 px-3 py-2 text-xs bg-white"
                />
              </div>

              {dispSubmitErr && <ErrorBanner title="Dispute submission failed" message={dispSubmitErr} />}
              {dispSubmitOk && (
                <p className="text-xs font-medium text-civicteal-800 bg-civicteal-50 border border-civicteal-200 rounded px-3 py-2">
                  {dispSubmitOk}
                </p>
              )}

              <div className="flex justify-end">
                <Button type="submit" size="sm" variant="outline" disabled={dispSaving}>
                  {dispSaving ? (
                    <>
                      <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />
                      Submitting Dispute...
                    </>
                  ) : (
                    'Submit Dispute'
                  )}
                </Button>
              </div>
            </form>
          )}
        </CardContent>
      </Card>
    </div>
  );
};
