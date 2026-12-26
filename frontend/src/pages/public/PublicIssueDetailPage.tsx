import React, { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowLeft,
  Building2,
  CheckCircle2,
  History,
  Info,
  Loader2,
  MapPin,
  ShieldAlert,
  Star,
} from 'lucide-react';
import { Badge } from '../../components/Badge';
import { Button } from '../../components/Button';
import { Card, CardContent, CardHeader } from '../../components/Card';
import { ErrorBanner, LoadingState } from '../../components/FeedbackStates';
import { TransparencyNav } from '../../components/TransparencyNav';
import { useAuth } from '../../features/auth/AuthContext';
import { ApiClientError } from '../../services/api';
import { fetchPublicIssueDetail, submitCommunityFeedback } from '../../services/publicService';
import type { PublicIssueDetail } from '../../types/public';
import { formatDateTime, getPriorityDisplay, getStatusDisplay } from '../../utils/issueDisplay';

export const PublicIssueDetailPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const { isAuthenticated, user } = useAuth();
  const isCitizen = Boolean(isAuthenticated && user?.role_codes.includes('citizen'));

  const [issue, setIssue] = useState<PublicIssueDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [notFound, setNotFound] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Community feedback form state (authenticated non-reporter citizens only)
  const [rating, setRating] = useState<number | null>(null);
  const [isSatisfied, setIsSatisfied] = useState<boolean | null>(null);
  const [comment, setComment] = useState('');
  const [saving, setSaving] = useState(false);
  const [fbError, setFbError] = useState<string | null>(null);
  const [fbSuccess, setFbSuccess] = useState<string | null>(null);

  const loadDetail = useCallback(async () => {
    if (!id) {
      setNotFound(true);
      setLoading(false);
      return;
    }
    setLoading(true);
    setNotFound(false);
    setError(null);
    try {
      const data = await fetchPublicIssueDetail(id);
      setIssue(data);
    } catch (err: unknown) {
      setIssue(null);
      if (err instanceof ApiClientError && (err.status === 404 || err.status === 422)) {
        setNotFound(true);
      } else {
        setError(err instanceof Error ? err.message : 'Unable to load public issue summary.');
      }
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    void loadDetail();
  }, [loadDetail]);

  const handleFeedbackSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!issue || saving) return;
    if (rating === null && isSatisfied === null) {
      setFbError('Choose a rating (1–5) or indicate whether you are satisfied.');
      return;
    }

    setSaving(true);
    setFbError(null);
    setFbSuccess(null);
    try {
      await submitCommunityFeedback(issue.id, {
        rating,
        is_satisfied: isSatisfied,
        comment: comment.trim() || null,
      });
      setRating(null);
      setIsSatisfied(null);
      setComment('');
      setFbSuccess('Thank you — your independent community feedback has been recorded.');
      await loadDetail();
    } catch (err: unknown) {
      if (err instanceof ApiClientError && err.code === 'FORBIDDEN_SELF_COMMUNITY_FEEDBACK') {
        setFbError(
          'You are the original reporter of this issue. Please use Reporter Feedback inside your Citizen Portal instead.'
        );
      } else if (err instanceof ApiClientError && err.code === 'DUPLICATE_COMMUNITY_FEEDBACK') {
        setFbError('You have already submitted community feedback for this issue.');
      } else {
        setFbError(err instanceof Error ? err.message : 'Unable to submit community feedback.');
      }
    } finally {
      setSaving(false);
    }
  };

  const statusMeta = issue ? getStatusDisplay(issue.status) : null;
  const prioMeta = issue ? getPriorityDisplay(issue.priority_level) : null;
  const feedbackEligible = issue ? issue.status === 'resolved' || issue.status === 'closed' : false;

  return (
    <div className="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
      <TransparencyNav />

      <div className="mb-4">
        <Link
          to="/transparency/issues"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-navy-600 hover:text-navy-900"
        >
          <ArrowLeft className="w-4 h-4" aria-hidden="true" />
          Back to Public Issues
        </Link>
      </div>

      {loading && <LoadingState label="Loading public issue summary..." />}

      {!loading && notFound && (
        <Card>
          <CardContent className="py-12 text-center space-y-2">
            <AlertTriangle className="w-6 h-6 text-amber-700 mx-auto" aria-hidden="true" />
            <h1 className="text-base font-semibold text-navy-900">Public issue not found</h1>
            <p className="text-sm text-navy-600">
              This issue does not exist or is not marked publicly visible.
            </p>
          </CardContent>
        </Card>
      )}

      {!loading && !notFound && error && (
        <ErrorBanner title="Unable to load issue" message={error} />
      )}

      {!loading && !notFound && !error && issue && statusMeta && prioMeta && (
        <div className="space-y-6">
          <div className="space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-mono text-xs font-semibold px-2.5 py-1 rounded bg-navy-50 text-navy-800 border border-navy-200">
                {issue.reference_code}
              </span>
              <Badge tone={statusMeta.tone}>{statusMeta.label}</Badge>
              <Badge tone={prioMeta.tone}>{prioMeta.label} Priority</Badge>
              {issue.safety_hazard_flag && (
                <Badge tone="red">
                  <ShieldAlert className="w-3.5 h-3.5" aria-hidden="true" />
                  Safety Hazard
                </Badge>
              )}
              {issue.verification_outcome && (
                <Badge tone={issue.verification_outcome === 'approved' ? 'teal' : 'saffron'}>
                  Verification: {issue.verification_outcome.replace(/_/g, ' ')}
                </Badge>
              )}
              {issue.is_demo_data && <Badge tone="saffron">Simulated Data</Badge>}
            </div>
            <h1 className="text-2xl font-bold text-navy-900">{issue.category_name}</h1>
            <p className="text-xs text-navy-500">{issue.data_notice}</p>
          </div>

          <Card>
            <CardHeader>
              <h2 className="text-sm font-semibold text-navy-900">Public Summary</h2>
            </CardHeader>
            <CardContent className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 text-sm">
              <div>
                <p className="text-xs text-navy-500 flex items-center gap-1">
                  <Building2 className="w-3.5 h-3.5" aria-hidden="true" />
                  Department
                </p>
                <p className="font-medium text-navy-900 mt-0.5">
                  {issue.department_name || 'Manual District Triage'}
                </p>
              </div>
              <div>
                <p className="text-xs text-navy-500">Region</p>
                <p className="font-medium text-navy-900 mt-0.5">{issue.region_name}</p>
              </div>
              <div>
                <p className="text-xs text-navy-500 flex items-center gap-1">
                  <MapPin className="w-3.5 h-3.5" aria-hidden="true" />
                  Approx. Grid (~110 m)
                </p>
                <p className="font-mono text-xs text-navy-900 mt-1">
                  {issue.public_lat.toFixed(3)}, {issue.public_lng.toFixed(3)}
                </p>
              </div>
              <div>
                <p className="text-xs text-navy-500">Submitted</p>
                <p className="font-medium text-navy-900 mt-0.5">
                  {formatDateTime(issue.submitted_at)}
                </p>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <h2 className="text-sm font-semibold text-navy-900 flex items-center gap-2">
                <History className="w-4 h-4 text-civicteal-600" aria-hidden="true" />
                Anonymised Status Timeline
              </h2>
            </CardHeader>
            <CardContent>
              {issue.public_timeline.length === 0 ? (
                <p className="text-xs text-navy-500">No status transitions recorded yet.</p>
              ) : (
                <ol className="space-y-2.5 text-xs">
                  {issue.public_timeline.map((entry, idx) => (
                    <li
                      key={`${entry.to_status}-${entry.created_at}-${idx}`}
                      className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-navy-100 bg-navy-50/40 px-3 py-2"
                    >
                      <span className="font-medium text-navy-900">
                        {entry.from_status
                          ? `${getStatusDisplay(entry.from_status).label} → ${
                              getStatusDisplay(entry.to_status).label
                            }`
                          : getStatusDisplay(entry.to_status).label}
                      </span>
                      <span className="text-navy-500">{formatDateTime(entry.created_at)}</span>
                    </li>
                  ))}
                </ol>
              )}
              <p className="text-[11px] text-navy-500 mt-3 flex items-start gap-1.5">
                <Info className="w-3.5 h-3.5 mt-0.5 shrink-0" aria-hidden="true" />
                Staff identities, internal operational notes, private addresses, and private evidence
                images are omitted from public transparency records.
              </p>
            </CardContent>
          </Card>

          {/* Aggregate Community Feedback + Optional Submission for Other Citizens */}
          <Card>
            <CardHeader>
              <h2 className="text-sm font-semibold text-navy-900 flex items-center gap-2">
                <Star className="w-4 h-4 text-saffron-600" aria-hidden="true" />
                Independent Community Feedback Summary
              </h2>
            </CardHeader>
            <CardContent className="space-y-4 text-xs">
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                <div className="rounded-lg bg-navy-50 p-3">
                  <p className="text-lg font-bold text-navy-900">
                    {issue.community_feedback.total_count}
                  </p>
                  <p className="text-navy-600">Total Responses</p>
                </div>
                <div className="rounded-lg bg-saffron-50 p-3">
                  <p className="text-lg font-bold text-saffron-700">
                    {issue.community_feedback.average_rating !== null
                      ? `${issue.community_feedback.average_rating.toFixed(1)} / 5`
                      : '—'}
                  </p>
                  <p className="text-navy-600">Average Rating</p>
                </div>
                <div className="rounded-lg bg-civicteal-50 p-3">
                  <p className="text-lg font-bold text-civicteal-700">
                    {issue.community_feedback.satisfied_count}
                  </p>
                  <p className="text-navy-600">Satisfied</p>
                </div>
                <div className="rounded-lg bg-red-50 p-3">
                  <p className="text-lg font-bold text-red-700">
                    {issue.community_feedback.dissatisfied_count}
                  </p>
                  <p className="text-navy-600">Not Satisfied</p>
                </div>
              </div>

              <p className="text-[11px] text-navy-500">
                Individual community comments and author identities are not exposed on public pages.
                Community feedback never alters official issue status or verification decisions.
              </p>

              {feedbackEligible && isCitizen && (
                <form
                  onSubmit={handleFeedbackSubmit}
                  className="rounded-lg border border-civicteal-100 bg-civicteal-50/30 p-4 space-y-3"
                >
                  <p className="font-semibold text-navy-900">
                    Share Independent Community Feedback
                  </p>
                  <div>
                    <p className="font-medium text-navy-700 mb-1.5">Quality rating (1–5)</p>
                    <div className="flex flex-wrap gap-1.5">
                      {[1, 2, 3, 4, 5].map((num) => (
                        <button
                          key={num}
                          type="button"
                          onClick={() => setRating((curr) => (curr === num ? null : num))}
                          className={`px-3 py-1.5 rounded-lg border font-semibold ${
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
                    <p className="font-medium text-navy-700 mb-1.5">Are you satisfied?</p>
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
                          onClick={() => setIsSatisfied((curr) => (curr === val ? null : val))}
                          className={`px-3 py-1.5 rounded-lg border font-medium ${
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
                    <label htmlFor="comm-fb-comment" className="block font-medium text-navy-700 mb-1">
                      Optional comment ({comment.length}/2000)
                    </label>
                    <textarea
                      id="comm-fb-comment"
                      rows={2}
                      maxLength={2000}
                      disabled={saving}
                      value={comment}
                      onChange={(e) => setComment(e.target.value)}
                      placeholder="Optional independent observation (not displayed publicly)..."
                      className="w-full rounded-lg border border-navy-200 bg-white px-3 py-2 text-xs"
                    />
                  </div>
                  {fbError && <ErrorBanner title="Feedback not recorded" message={fbError} />}
                  {fbSuccess && (
                    <p className="text-xs font-medium text-civicteal-800 bg-civicteal-50 border border-civicteal-200 rounded px-3 py-2 flex items-center gap-1.5">
                      <CheckCircle2 className="w-4 h-4 shrink-0" aria-hidden="true" />
                      {fbSuccess}
                    </p>
                  )}
                  <div className="flex justify-end">
                    <Button type="submit" size="sm" disabled={saving}>
                      {saving ? (
                        <>
                          <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />
                          Submitting...
                        </>
                      ) : (
                        'Submit Community Feedback'
                      )}
                    </Button>
                  </div>
                </form>
              )}

              {feedbackEligible && !isAuthenticated && (
                <p className="text-xs text-navy-600">
                  <Link to="/login" className="text-civicteal-700 font-semibold hover:underline">
                    Sign in as a registered citizen
                  </Link>{' '}
                  to submit independent community feedback on this resolved issue.
                </p>
              )}
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
};
