import React, { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowLeft,
  Building2,
  GitCompare,
  History,
  Image as ImageIcon,
  Info,
  Loader2,
  Lock,
  MapPin,
  MessageSquare,
  Send,
  ShieldAlert,
  SlidersHorizontal,
  UserCheck,
} from 'lucide-react';
import { DashboardLayout } from '../../layouts/DashboardLayout';
import { GovPortalNav } from '../../components/GovPortalNav';
import { Card, CardContent, CardHeader } from '../../components/Card';
import { Badge } from '../../components/Badge';
import { Button } from '../../components/Button';
import { ErrorBanner, LoadingState } from '../../components/FeedbackStates';
import { IssueTimeline } from '../../components/IssueTimeline';
import { PrivateEvidenceSection } from '../../components/PrivateEvidenceSection';
import { ResolutionEvidenceSection } from '../../components/ResolutionEvidenceSection';
import { GovDisputesSection } from '../../components/GovDisputesSection';
import { useAuth } from '../../features/auth/AuthContext';
import { ApiClientError } from '../../services/api';
import {
  assignGovIssue,
  getGovAttachmentSignedUrl,
  getGovIssueById,
  getGovIssueTimeline,
  listGovDepartments,
  listGovIssueAttachments,
  listGovIssueMessages,
  listGovIssueRelations,
  listGovOperators,
  overrideGovIssuePriority,
  reviewGovIssueRelation,
  sendGovIssueMessage,
  updateGovIssueStatus,
} from '../../services/govService';
import type { CitizenAttachmentSummary } from '../../types/issue';
import type {
  GovDepartmentOption,
  GovIssueDetail,
  GovMessage,
  GovOperatorOption,
  GovRelation,
  GovTimelineEntry,
  IssueStatus,
} from '../../types/gov';
import {
  getPermittedNextStatuses,
  isOperatorOnly,
  isPlatformAdminOnly,
  isSupervisorOrAdmin,
  statusRequiresNote,
} from '../../types/issueStatus';
import {
  formatDateTime,
  getAssetClassLabel,
  getLocationSourceLabel,
  getPriorityDisplay,
  getStatusDisplay,
} from '../../utils/issueDisplay';

function fmtPts(val: number | undefined): string {
  if (typeof val !== 'number' || Number.isNaN(val)) return '0';
  return Number.isInteger(val) ? String(val) : val.toFixed(1);
}

export const GovIssueDetailPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const { user } = useAuth();
  const roleCodes = user?.role_codes ?? [];
  const permissions = user?.permissions ?? [];

  const isRedactedRole = isPlatformAdminOnly(roleCodes);
  const canAssign = permissions.includes('issue:assign') && !isRedactedRole;
  const canOverridePriority = canAssign && isSupervisorOrAdmin(roleCodes);
  const canReviewRelations = canAssign && isSupervisorOrAdmin(roleCodes);
  const canUseInternalNotes = permissions.includes('notes:view_internal') && !isRedactedRole;
  const canSendOfficialMessage =
    permissions.includes('issue:update_status') && !isRedactedRole;
  const canVerifyEvidence =
    permissions.includes('verification:approve') &&
    isSupervisorOrAdmin(roleCodes) &&
    !isRedactedRole;
  const canReviewDisputes =
    permissions.includes('issue:reopen') &&
    isSupervisorOrAdmin(roleCodes) &&
    !isRedactedRole;

  // Core issue state
  const [issue, setIssue] = useState<GovIssueDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [notFound, setNotFound] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Timeline
  const [timeline, setTimeline] = useState<GovTimelineEntry[]>([]);
  const [timelineLoading, setTimelineLoading] = useState(false);
  const [timelineError, setTimelineError] = useState<string | null>(null);

  // Evidence (never requested for platform_admin)
  const [attachments, setAttachments] = useState<CitizenAttachmentSummary[]>([]);
  const [attachmentsLoading, setAttachmentsLoading] = useState(false);
  const [attachmentsError, setAttachmentsError] = useState<string | null>(null);

  // Relations
  const [relations, setRelations] = useState<GovRelation[]>([]);
  const [relationsLoading, setRelationsLoading] = useState(false);
  const [relationsError, setRelationsError] = useState<string | null>(null);
  const [reviewReasons, setReviewReasons] = useState<Record<string, string>>({});
  const [reviewBusyId, setReviewBusyId] = useState<string | null>(null);
  const [reviewFeedback, setReviewFeedback] = useState<string | null>(null);
  const [reviewErr, setReviewErr] = useState<string | null>(null);

  // Messages
  const [messages, setMessages] = useState<GovMessage[]>([]);
  const [messagesLoading, setMessagesLoading] = useState(false);
  const [messagesError, setMessagesError] = useState<string | null>(null);
  const [msgDraft, setMsgDraft] = useState('');
  const [msgIsInternal, setMsgIsInternal] = useState(false);
  const [msgSending, setMsgSending] = useState(false);
  const [msgError, setMsgError] = useState<string | null>(null);
  const [msgSuccess, setMsgSuccess] = useState<string | null>(null);

  // Status update form
  const [nextStatus, setNextStatus] = useState<IssueStatus | ''>('');
  const [statusPublicNote, setStatusPublicNote] = useState('');
  const [statusInternalNote, setStatusInternalNote] = useState('');
  const [statusSaving, setStatusSaving] = useState(false);
  const [statusError, setStatusError] = useState<string | null>(null);
  const [statusSuccess, setStatusSuccess] = useState<string | null>(null);

  // Assignment form
  const [departments, setDepartments] = useState<GovDepartmentOption[]>([]);
  const [operators, setOperators] = useState<GovOperatorOption[]>([]);
  const [assignDeptId, setAssignDeptId] = useState('');
  const [assignOpId, setAssignOpId] = useState('');
  const [assignReason, setAssignReason] = useState('');
  const [assignSaving, setAssignSaving] = useState(false);
  const [assignError, setAssignError] = useState<string | null>(null);
  const [assignSuccess, setAssignSuccess] = useState<string | null>(null);

  // Priority override form
  const [overrideScore, setOverrideScore] = useState('');
  const [overrideReason, setOverrideReason] = useState('');
  const [overrideSaving, setOverrideSaving] = useState(false);
  const [overrideError, setOverrideError] = useState<string | null>(null);
  const [overrideSuccess, setOverrideSuccess] = useState<string | null>(null);

  const loadTimeline = useCallback(async (issueId: string) => {
    setTimelineLoading(true);
    setTimelineError(null);
    try {
      const res = await getGovIssueTimeline(issueId);
      setTimeline(res.items);
    } catch (err: unknown) {
      setTimelineError(err instanceof Error ? err.message : 'Unable to load status timeline.');
    } finally {
      setTimelineLoading(false);
    }
  }, []);

  const loadAttachments = useCallback(
    async (issueId: string) => {
      if (isRedactedRole) return;
      setAttachmentsLoading(true);
      setAttachmentsError(null);
      try {
        const res = await listGovIssueAttachments(issueId);
        setAttachments(res.items);
      } catch (err: unknown) {
        setAttachmentsError(
          err instanceof Error ? err.message : 'Unable to load private evidence.'
        );
      } finally {
        setAttachmentsLoading(false);
      }
    },
    [isRedactedRole]
  );

  const loadRelations = useCallback(
    async (issueId: string) => {
      if (isRedactedRole) return;
      setRelationsLoading(true);
      setRelationsError(null);
      try {
        const res = await listGovIssueRelations(issueId);
        setRelations(res.items);
      } catch (err: unknown) {
        setRelationsError(
          err instanceof Error ? err.message : 'Unable to load duplicate relations.'
        );
      } finally {
        setRelationsLoading(false);
      }
    },
    [isRedactedRole]
  );

  const loadMessages = useCallback(
    async (issueId: string) => {
      if (isRedactedRole) return;
      setMessagesLoading(true);
      setMessagesError(null);
      try {
        const res = await listGovIssueMessages(issueId);
        setMessages(res.items);
      } catch (err: unknown) {
        setMessagesError(err instanceof Error ? err.message : 'Unable to load messages.');
      } finally {
        setMessagesLoading(false);
      }
    },
    [isRedactedRole]
  );

  const loadIssue = useCallback(async () => {
    if (!id) {
      setNotFound(true);
      setLoading(false);
      return;
    }
    setLoading(true);
    setNotFound(false);
    setError(null);
    try {
      const data = await getGovIssueById(id);
      setIssue(data);
      setAssignDeptId(data.department_id ?? '');
      setAssignOpId(data.assigned_operator_id ?? '');
      setOverrideScore(String(Math.round(data.priority_score)));

      void loadTimeline(data.id);
      if (!data.is_redacted && !isRedactedRole) {
        void loadAttachments(data.id);
        void loadRelations(data.id);
        void loadMessages(data.id);
      }
    } catch (err: unknown) {
      setIssue(null);
      if (err instanceof ApiClientError && (err.status === 404 || err.status === 422)) {
        setNotFound(true);
      } else {
        setError(err instanceof Error ? err.message : 'Unable to load issue details.');
      }
    } finally {
      setLoading(false);
    }
  }, [id, isRedactedRole, loadAttachments, loadMessages, loadRelations, loadTimeline]);

  useEffect(() => {
    void loadIssue();
  }, [loadIssue]);

  useEffect(() => {
    if (!canAssign) return;
    void listGovDepartments().then(setDepartments).catch(() => {});
  }, [canAssign]);

  useEffect(() => {
    if (!canAssign || !assignDeptId) {
      setOperators([]);
      return;
    }
    void listGovOperators(assignDeptId)
      .then(setOperators)
      .catch(() => setOperators([]));
  }, [canAssign, assignDeptId]);

  const permittedNext = issue
    ? getPermittedNextStatuses(
        issue.status,
        roleCodes,
        permissions,
        Boolean(user && issue.assigned_operator_id === user.id)
      )
    : [];

  const handleStatusSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!issue || !nextStatus) return;

    const needsNote = statusRequiresNote(issue.status, nextStatus);
    if (needsNote && !statusPublicNote.trim() && !statusInternalNote.trim()) {
      setStatusError('A public or internal note is required for this status change.');
      return;
    }

    const ok = window.confirm(
      `Confirm status change from "${getStatusDisplay(issue.status).label}" to "${getStatusDisplay(nextStatus).label}"?`
    );
    if (!ok) return;

    setStatusSaving(true);
    setStatusError(null);
    setStatusSuccess(null);
    try {
      await updateGovIssueStatus(issue.id, {
        to_status: nextStatus,
        public_note: statusPublicNote.trim() || null,
        internal_note: canUseInternalNotes ? statusInternalNote.trim() || null : null,
      });
      setNextStatus('');
      setStatusPublicNote('');
      setStatusInternalNote('');
      setStatusSuccess('Issue status updated and recorded in history.');
      await loadIssue();
    } catch (err: unknown) {
      setStatusError(
        err instanceof Error ? err.message : 'Status update failed. Please check requirements.'
      );
    } finally {
      setStatusSaving(false);
    }
  };

  const handleAssignSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!issue) return;
    if (assignReason.trim().length < 5) {
      setAssignError('Please enter an assignment reason (at least 5 characters).');
      return;
    }
    setAssignSaving(true);
    setAssignError(null);
    setAssignSuccess(null);
    try {
      await assignGovIssue(issue.id, {
        to_department_id: assignDeptId || null,
        to_operator_id: assignOpId || null,
        reason: assignReason.trim(),
      });
      setAssignReason('');
      setAssignSuccess('Assignment saved and logged in audit history.');
      await loadIssue();
    } catch (err: unknown) {
      setAssignError(err instanceof Error ? err.message : 'Assignment failed.');
    } finally {
      setAssignSaving(false);
    }
  };

  const handleReviewRelation = async (rel: GovRelation, decision: 'confirmed' | 'dismissed') => {
    if (!issue) return;
    const reason = (reviewReasons[rel.id] ?? '').trim();
    if (reason.length < 5) {
      setReviewErr('Please enter a review reason (at least 5 characters) before reviewing.');
      return;
    }
    setReviewBusyId(rel.id);
    setReviewErr(null);
    setReviewFeedback(null);
    try {
      const res = await reviewGovIssueRelation(issue.id, rel.id, { decision, reason });
      setReviewFeedback(
        res.priority_recalculated
          ? `Relation ${decision}. Canonical priority recalculated to ${fmtPts(res.canonical_priority_score ?? undefined)} (${res.canonical_priority_level}).`
          : `Relation marked ${decision}.`
      );
      await loadIssue();
    } catch (err: unknown) {
      setReviewErr(err instanceof Error ? err.message : 'Unable to review relation.');
    } finally {
      setReviewBusyId(null);
    }
  };

  const handleOverrideSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!issue) return;
    const parsed = Number(overrideScore);
    if (Number.isNaN(parsed) || parsed < 0 || parsed > 100) {
      setOverrideError('Enter a valid priority score between 0 and 100.');
      return;
    }
    if (overrideReason.trim().length < 5) {
      setOverrideError('Please enter a mandatory reason (at least 5 characters).');
      return;
    }
    setOverrideSaving(true);
    setOverrideError(null);
    setOverrideSuccess(null);
    try {
      const res = await overrideGovIssuePriority(issue.id, {
        priority_score: parsed,
        reason: overrideReason.trim(),
      });
      setOverrideReason('');
      setOverrideSuccess(
        `Priority overridden to ${fmtPts(res.new_score)} (${res.new_level}). Original calculated score preserved.`
      );
      await loadIssue();
    } catch (err: unknown) {
      setOverrideError(err instanceof Error ? err.message : 'Priority override failed.');
    } finally {
      setOverrideSaving(false);
    }
  };

  const handleMessageSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!issue || msgSending) return;
    const trimmed = msgDraft.trim();
    if (!trimmed) {
      setMsgError('Enter a message before sending.');
      return;
    }
    setMsgSending(true);
    setMsgError(null);
    setMsgSuccess(null);
    try {
      await sendGovIssueMessage(issue.id, {
        message_text: trimmed,
        is_internal: canUseInternalNotes ? msgIsInternal : false,
      });
      setMsgDraft('');
      setMsgSuccess(
        msgIsInternal
          ? 'Internal staff note saved (hidden from citizens).'
          : 'Public official reply sent.'
      );
      await loadMessages(issue.id);
    } catch (err: unknown) {
      setMsgError(err instanceof Error ? err.message : 'Failed to send message.');
    } finally {
      setMsgSending(false);
    }
  };

  const statusMeta = issue ? getStatusDisplay(issue.status) : null;
  const priorityMeta = issue ? getPriorityDisplay(issue.priority_level) : null;
  const bd = issue?.priority_breakdown ?? {};
  const overrideMeta = bd.manual_override;
  const isOverridden = Boolean(overrideMeta?.overridden);
  const calcSource = bd.original_calculated ?? bd;

  return (
    <DashboardLayout
      title={issue ? issue.title : 'Manage Civic Issue'}
      subtitle={
        issue
          ? `Reference ${issue.reference_code} • Submitted ${formatDateTime(issue.submitted_at)}`
          : 'Review issue details, status transitions, assignments, and official communications.'
      }
      portalLabel="Gov Ops (Simulated)"
      portalTone="saffron"
    >
      <GovPortalNav />

      <div className="mb-4">
        <Link
          to="/gov/queue"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-navy-600 hover:text-navy-900"
        >
          <ArrowLeft className="w-4 h-4" aria-hidden="true" />
          Back to Issue Queue
        </Link>
      </div>

      {loading && <LoadingState label="Loading issue workspace..." />}

      {!loading && notFound && (
        <Card>
          <CardContent className="py-12 text-center space-y-3">
            <AlertTriangle className="w-6 h-6 text-amber-700 mx-auto" aria-hidden="true" />
            <p className="text-base font-semibold text-navy-900">Issue not found</p>
            <p className="text-sm text-navy-600">
              This issue does not exist or lies outside your authorized scope.
            </p>
          </CardContent>
        </Card>
      )}

      {!loading && !notFound && error && (
        <div className="space-y-3">
          <ErrorBanner title="Unable to load issue" message={error} />
          <Button variant="outline" size="sm" onClick={() => void loadIssue()}>
            Try Again
          </Button>
        </div>
      )}

      {!loading && !notFound && !error && issue && statusMeta && priorityMeta && (
        <div className="space-y-6">
          {/* Header summary strip */}
          <Card>
            <CardContent className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-mono text-xs font-semibold px-2.5 py-1 rounded bg-navy-50 text-navy-800 border border-navy-200">
                  {issue.reference_code}
                </span>
                <Badge tone={statusMeta.tone}>{statusMeta.label}</Badge>
                <Badge tone={priorityMeta.tone}>
                  {priorityMeta.label} ({fmtPts(issue.priority_score)} / 100)
                </Badge>
                <Badge tone={isOverridden ? 'saffron' : 'slate'}>
                  {isOverridden ? 'Manual Override Active' : 'Calculated Priority'}
                </Badge>
                {issue.safety_hazard_flag && (
                  <Badge tone="red">
                    <ShieldAlert className="w-3.5 h-3.5" aria-hidden="true" />
                    Safety Hazard
                  </Badge>
                )}
                {issue.is_redacted && <Badge tone="saffron">Redacted View</Badge>}
              </div>
              <span className="text-xs text-navy-500">
                Updated {formatDateTime(issue.updated_at)}
              </span>
            </CardContent>
          </Card>

          {issue.is_redacted && (
            <Card className="border-blue-200 bg-blue-50/50">
              <CardContent className="flex items-start gap-2.5 text-xs text-navy-700">
                <Info className="w-4 h-4 text-blue-700 mt-0.5 shrink-0" aria-hidden="true" />
                <p>
                  Platform Admin technical governance view: citizen description, exact coordinates,
                  address, operator assignment, messages, duplicate links, and private evidence
                  controls are restricted by backend policy.
                </p>
              </CardContent>
            </Card>
          )}

          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            {/* Main operational column */}
            <div className="lg:col-span-2 space-y-6">
              {/* A. Issue Summary */}
              <Card>
                <CardHeader>
                  <h2 className="text-sm font-semibold text-navy-900">Issue Summary</h2>
                </CardHeader>
                <CardContent className="space-y-4 text-sm">
                  <p className="text-navy-800 whitespace-pre-line leading-relaxed">
                    {issue.description}
                  </p>
                  <dl className="grid grid-cols-1 sm:grid-cols-3 gap-3 pt-3 border-t border-navy-100">
                    <div>
                      <dt className="text-xs text-navy-500">Category</dt>
                      <dd className="font-medium text-navy-900 mt-0.5">{issue.category_name}</dd>
                    </div>
                    <div>
                      <dt className="text-xs text-navy-500">Region</dt>
                      <dd className="font-medium text-navy-900 mt-0.5">{issue.region_name}</dd>
                    </div>
                    <div>
                      <dt className="text-xs text-navy-500">Asset Class Hint</dt>
                      <dd className="font-medium text-navy-900 mt-0.5">
                        {getAssetClassLabel(issue.asset_class_hint)}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-xs text-navy-500 flex items-center gap-1">
                        <Building2 className="w-3.5 h-3.5" aria-hidden="true" />
                        Department
                      </dt>
                      <dd className="font-medium text-navy-900 mt-0.5">
                        {issue.department_name || 'Manual District Triage'}
                      </dd>
                    </div>
                    {!issue.is_redacted && (
                      <div>
                        <dt className="text-xs text-navy-500">Assigned Operator</dt>
                        <dd className="font-medium text-navy-900 mt-0.5">
                          {issue.assigned_operator_name || 'Unassigned'}
                        </dd>
                      </div>
                    )}
                  </dl>
                  {issue.routing_explanation && (
                    <div className="rounded-lg bg-navy-50/70 border border-navy-100 px-3 py-2 text-xs text-navy-700">
                      <span className="font-semibold text-navy-900">Routing note: </span>
                      {issue.routing_explanation}
                    </div>
                  )}
                </CardContent>
              </Card>

              {/* Location (respects backend redaction) */}
              <Card>
                <CardHeader>
                  <h2 className="text-sm font-semibold text-navy-900 flex items-center gap-2">
                    <MapPin className="w-4 h-4 text-saffron-600" aria-hidden="true" />
                    Location Details
                  </h2>
                </CardHeader>
                <CardContent className="space-y-3 text-sm">
                  {issue.is_redacted ? (
                    <p className="text-xs text-navy-600">
                      Rounded public grid (~110 m):{' '}
                      <span className="font-mono font-semibold text-navy-900">
                        {issue.location.public_lat.toFixed(3)}, {issue.location.public_lng.toFixed(3)}
                      </span>{' '}
                      (exact address and coordinates redacted)
                    </p>
                  ) : (
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                      <div>
                        <p className="text-xs text-navy-500">Address</p>
                        <p className="font-medium text-navy-900 mt-0.5">
                          {issue.location.address_text || 'Not provided'}
                        </p>
                      </div>
                      <div>
                        <p className="text-xs text-navy-500">Landmark</p>
                        <p className="font-medium text-navy-900 mt-0.5">
                          {issue.location.landmark_text || 'Not provided'}
                        </p>
                      </div>
                      <div>
                        <p className="text-xs text-navy-500">Exact Coordinates</p>
                        <p className="font-mono text-xs text-navy-900 mt-0.5">
                          {issue.location.latitude !== null && issue.location.longitude !== null
                            ? `${issue.location.latitude.toFixed(6)}, ${issue.location.longitude.toFixed(6)}`
                            : 'Redacted'}
                        </p>
                      </div>
                      <div>
                        <p className="text-xs text-navy-500">Location Source</p>
                        <p className="font-medium text-navy-900 mt-0.5">
                          {getLocationSourceLabel(issue.location.location_source)}
                        </p>
                      </div>
                    </div>
                  )}
                </CardContent>
              </Card>

              {/* D. Duplicate Review */}
              {!issue.is_redacted && (
                <Card>
                  <CardHeader>
                    <h2 className="text-sm font-semibold text-navy-900 flex items-center gap-2">
                      <GitCompare className="w-4 h-4 text-civicteal-600" aria-hidden="true" />
                      Duplicate &amp; Related Issues ({relations.length})
                    </h2>
                  </CardHeader>
                  <CardContent className="space-y-4">
                    {relationsLoading && <LoadingState label="Loading related issues..." />}
                    {!relationsLoading && relationsError && (
                      <ErrorBanner title="Could not load relations" message={relationsError} />
                    )}
                    {reviewErr && <ErrorBanner title="Review failed" message={reviewErr} />}
                    {reviewFeedback && (
                      <p className="text-xs font-medium text-civicteal-800 bg-civicteal-50 border border-civicteal-100 rounded-lg px-3 py-2">
                        {reviewFeedback}
                      </p>
                    )}
                    {!relationsLoading && !relationsError && relations.length === 0 && (
                      <p className="text-xs text-navy-500">
                        No duplicate or related issue links recorded within your scope.
                      </p>
                    )}
                    {!relationsLoading && !relationsError && relations.length > 0 && (
                      <ul className="space-y-3">
                        {relations.map((rel) => {
                          const relTone =
                            rel.status === 'confirmed'
                              ? 'teal'
                              : rel.status === 'dismissed'
                                ? 'slate'
                                : 'saffron';
                          return (
                            <li
                              key={rel.id}
                              className="rounded-lg border border-navy-100 p-3.5 space-y-2 text-xs"
                            >
                              <div className="flex flex-wrap items-center justify-between gap-2">
                                <div className="flex flex-wrap items-center gap-1.5">
                                  <Badge tone={relTone}>{rel.status}</Badge>
                                  <Badge tone="navy">{rel.relation_type}</Badge>
                                  <span className="font-mono text-navy-600">
                                    {rel.counterparty_reference_code}
                                  </span>
                                </div>
                                <span className="text-navy-500">
                                  {rel.distance_meters !== null ? `${rel.distance_meters} m` : ''}
                                  {rel.similarity_score !== null
                                    ? ` • sim ${Math.round(rel.similarity_score * 100)}%`
                                    : ''}
                                </span>
                              </div>
                              <p className="text-sm font-medium text-navy-900">
                                {rel.counterparty_title}
                              </p>
                              <div className="flex items-center justify-between text-[11px] text-navy-500">
                                <span>
                                  Direction: {rel.direction} • Counterparty status:{' '}
                                  {rel.counterparty_status}
                                </span>
                                <Link
                                  to={`/gov/issues/${rel.counterparty_issue_id}`}
                                  className="text-civicteal-700 font-semibold hover:underline"
                                >
                                  Inspect
                                </Link>
                              </div>

                              {canReviewRelations && rel.status === 'suggested' && (
                                <div className="pt-2 border-t border-navy-100 space-y-2">
                                  <input
                                    type="text"
                                    value={reviewReasons[rel.id] ?? ''}
                                    onChange={(e) =>
                                      setReviewReasons((prev) => ({
                                        ...prev,
                                        [rel.id]: e.target.value,
                                      }))
                                    }
                                    placeholder="Mandatory review reason (min 5 chars)..."
                                    className="w-full rounded border border-navy-200 px-2.5 py-1.5 text-xs"
                                  />
                                  <div className="flex gap-2">
                                    <Button
                                      size="sm"
                                      variant="primary"
                                      disabled={reviewBusyId === rel.id}
                                      onClick={() => void handleReviewRelation(rel, 'confirmed')}
                                    >
                                      Confirm
                                    </Button>
                                    <Button
                                      size="sm"
                                      variant="outline"
                                      disabled={reviewBusyId === rel.id}
                                      onClick={() => void handleReviewRelation(rel, 'dismissed')}
                                    >
                                      Dismiss
                                    </Button>
                                  </div>
                                </div>
                              )}
                            </li>
                          );
                        })}
                      </ul>
                    )}
                  </CardContent>
                </Card>
              )}

              {/* F. Timeline */}
              <Card>
                <CardHeader>
                  <h2 className="text-sm font-semibold text-navy-900 flex items-center gap-2">
                    <History className="w-4 h-4 text-civicteal-600" aria-hidden="true" />
                    Status Timeline
                  </h2>
                </CardHeader>
                <CardContent>
                  <IssueTimeline
                    items={timeline}
                    loading={timelineLoading}
                    error={timelineError}
                    onRetry={() => void loadTimeline(issue.id)}
                  />
                </CardContent>
              </Card>

              {/* F. Private Evidence (never rendered for platform_admin) */}
              {!issue.is_redacted && (
                <Card>
                  <CardHeader>
                    <h2 className="text-sm font-semibold text-navy-900 flex items-center gap-2">
                      <ImageIcon className="w-4 h-4 text-saffron-600" aria-hidden="true" />
                      Private Evidence Photos ({attachments.length})
                    </h2>
                  </CardHeader>
                  <CardContent>
                    <PrivateEvidenceSection
                      issueId={issue.id}
                      items={attachments}
                      loading={attachmentsLoading}
                      error={attachmentsError}
                      onRetry={() => void loadAttachments(issue.id)}
                      fetchSignedUrl={getGovAttachmentSignedUrl}
                    />
                  </CardContent>
                </Card>
              )}

              {/* Day 9: Resolution Evidence, CV Advisory & Independent Verification */}
              {!issue.is_redacted && (
                <ResolutionEvidenceSection
                  issueId={issue.id}
                  issueStatus={issue.status}
                  currentUserId={user?.id ?? null}
                  beforeAttachments={attachments}
                  canSubmitEvidence={
                    permissions.includes('evidence:submit') &&
                    !isRedactedRole &&
                    (!isOperatorOnly(roleCodes) ||
                      issue.assigned_operator_id === user?.id)
                  }
                  canVerify={canVerifyEvidence}
                  onIssueUpdated={loadIssue}
                />
              )}

              {/* Day 10: Citizen Disputes & Scoped Review */}
              {!issue.is_redacted && (
                <GovDisputesSection
                  issueId={issue.id}
                  issueStatus={issue.status}
                  canReviewDisputes={canReviewDisputes}
                  onIssueUpdated={loadIssue}
                />
              )}

              {/* G. Official Communication */}
              {!issue.is_redacted && (
                <Card>
                  <CardHeader>
                    <h2 className="text-sm font-semibold text-navy-900 flex items-center gap-2">
                      <MessageSquare className="w-4 h-4 text-civicteal-600" aria-hidden="true" />
                      Official Communication &amp; Internal Notes ({messages.length})
                    </h2>
                  </CardHeader>
                  <CardContent className="space-y-5">
                    {messagesLoading && <LoadingState label="Loading messages..." />}
                    {!messagesLoading && messagesError && (
                      <ErrorBanner title="Could not load messages" message={messagesError} />
                    )}
                    {!messagesLoading && !messagesError && messages.length === 0 && (
                      <p className="text-xs text-navy-500 text-center py-4">
                        No messages recorded on this issue yet.
                      </p>
                    )}
                    {!messagesLoading && !messagesError && messages.length > 0 && (
                      <ul className="space-y-3">
                        {messages.map((msg) => (
                          <li
                            key={msg.id}
                            className={`rounded-lg border px-4 py-3 text-sm ${
                              msg.is_internal
                                ? 'bg-amber-50 border-amber-200'
                                : msg.is_own_message
                                  ? 'bg-civicteal-50/50 border-civicteal-100'
                                  : 'bg-navy-50/60 border-navy-100'
                            }`}
                          >
                            <div className="flex flex-wrap items-center justify-between gap-2 mb-1">
                              <div className="flex items-center gap-1.5">
                                <Badge tone={msg.is_internal ? 'saffron' : msg.is_own_message ? 'teal' : 'navy'}>
                                  {msg.is_internal && <Lock className="w-3 h-3" aria-hidden="true" />}
                                  {msg.sender_role_label}
                                </Badge>
                                {msg.is_internal && (
                                  <Badge tone="saffron">Internal Only — Hidden from Citizen</Badge>
                                )}
                              </div>
                              <span className="text-xs text-navy-500">
                                {formatDateTime(msg.created_at)}
                              </span>
                            </div>
                            <p className="text-navy-800 whitespace-pre-line">{msg.message_text}</p>
                          </li>
                        ))}
                      </ul>
                    )}

                    {canSendOfficialMessage && (
                      <form onSubmit={handleMessageSubmit} className="pt-4 border-t border-navy-100 space-y-3">
                        {canUseInternalNotes && (
                          <div className="flex flex-wrap gap-3 text-xs">
                            <label className="inline-flex items-center gap-1.5 cursor-pointer font-medium text-navy-800">
                              <input
                                type="radio"
                                name="msg-visibility"
                                checked={!msgIsInternal}
                                onChange={() => setMsgIsInternal(false)}
                              />
                              Public Official Reply (visible to citizen)
                            </label>
                            <label className="inline-flex items-center gap-1.5 cursor-pointer font-medium text-amber-900">
                              <input
                                type="radio"
                                name="msg-visibility"
                                checked={msgIsInternal}
                                onChange={() => setMsgIsInternal(true)}
                              />
                              Internal Staff Note (hidden from citizen)
                            </label>
                          </div>
                        )}
                        <textarea
                          rows={3}
                          maxLength={5000}
                          value={msgDraft}
                          disabled={msgSending}
                          onChange={(e) => {
                            setMsgDraft(e.target.value);
                            setMsgError(null);
                            setMsgSuccess(null);
                          }}
                          placeholder={
                            msgIsInternal
                              ? 'Write an internal coordination note for department staff...'
                              : 'Write a clear public update for the citizen...'
                          }
                          className="w-full rounded-lg border border-navy-200 px-3 py-2 text-sm text-navy-900"
                        />
                        {msgError && <ErrorBanner title="Message not sent" message={msgError} />}
                        {msgSuccess && (
                          <p className="text-xs font-medium text-civicteal-800 bg-civicteal-50 border border-civicteal-100 rounded-lg px-3 py-2">
                            {msgSuccess}
                          </p>
                        )}
                        <div className="flex justify-end">
                          <Button type="submit" size="sm" disabled={msgSending || !msgDraft.trim()}>
                            {msgSending ? (
                              <>
                                <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />
                                Sending...
                              </>
                            ) : (
                              <>
                                <Send className="w-3.5 h-3.5" aria-hidden="true" />
                                {msgIsInternal ? 'Save Internal Note' : 'Send Public Reply'}
                              </>
                            )}
                          </Button>
                        </div>
                      </form>
                    )}
                  </CardContent>
                </Card>
              )}
            </div>

            {/* Right action sidebar */}
            <div className="space-y-6">
              {/* B. Status Management */}
              {!issue.is_redacted && (
                <Card>
                  <CardHeader>
                    <h2 className="text-sm font-semibold text-navy-900">Status Management</h2>
                  </CardHeader>
                  <CardContent className="space-y-3 text-xs">
                    {permittedNext.length === 0 ? (
                      <p className="text-navy-500">
                        No status transitions are available for your role at the current stage (
                        {statusMeta.label}).
                      </p>
                    ) : (
                      <form onSubmit={handleStatusSubmit} className="space-y-3">
                        <select
                          aria-label="Select next status"
                          value={nextStatus}
                          onChange={(e) => {
                            setNextStatus(e.target.value as IssueStatus | '');
                            setStatusError(null);
                            setStatusSuccess(null);
                          }}
                          className="w-full rounded-lg border border-navy-200 px-2.5 py-2 text-xs bg-white"
                        >
                          <option value="">Choose next status...</option>
                          {permittedNext.map((st) => (
                            <option key={st} value={st}>
                              {getStatusDisplay(st).label}
                            </option>
                          ))}
                        </select>

                        <textarea
                          rows={2}
                          value={statusPublicNote}
                          onChange={(e) => setStatusPublicNote(e.target.value)}
                          placeholder="Public note (visible to citizen)"
                          className="w-full rounded-lg border border-navy-200 px-2.5 py-1.5 text-xs"
                        />

                        {canUseInternalNotes && (
                          <textarea
                            rows={2}
                            value={statusInternalNote}
                            onChange={(e) => setStatusInternalNote(e.target.value)}
                            placeholder="Optional internal note (staff only)"
                            className="w-full rounded-lg border border-amber-200 bg-amber-50/40 px-2.5 py-1.5 text-xs"
                          />
                        )}

                        {statusError && <ErrorBanner title="Transition rejected" message={statusError} />}
                        {statusSuccess && (
                          <p className="text-xs text-civicteal-800 bg-civicteal-50 border border-civicteal-100 rounded px-2.5 py-1.5">
                            {statusSuccess}
                          </p>
                        )}
                        <Button
                          type="submit"
                          size="sm"
                          className="w-full"
                          disabled={statusSaving || !nextStatus}
                        >
                          {statusSaving ? 'Updating...' : 'Update Status'}
                        </Button>
                      </form>
                    )}
                  </CardContent>
                </Card>
              )}

              {/* C. Assignment & Reassignment */}
              {canAssign && (
                <Card>
                  <CardHeader>
                    <h2 className="text-sm font-semibold text-navy-900 flex items-center gap-2">
                      <UserCheck className="w-4 h-4 text-civicteal-600" aria-hidden="true" />
                      Assignment &amp; Reassignment
                    </h2>
                  </CardHeader>
                  <CardContent>
                    <form onSubmit={handleAssignSubmit} className="space-y-3 text-xs">
                      <div>
                        <label className="block text-navy-600 mb-1">Department</label>
                        <select
                          value={assignDeptId}
                          onChange={(e) => {
                            setAssignDeptId(e.target.value);
                            setAssignOpId('');
                          }}
                          className="w-full rounded-lg border border-navy-200 px-2.5 py-2 text-xs bg-white"
                        >
                          <option value="">Select department...</option>
                          {departments.map((d) => (
                            <option key={d.id} value={d.id}>
                              {d.name_en}
                            </option>
                          ))}
                        </select>
                      </div>
                      <div>
                        <label className="block text-navy-600 mb-1">Operator (optional)</label>
                        <select
                          value={assignOpId}
                          onChange={(e) => setAssignOpId(e.target.value)}
                          className="w-full rounded-lg border border-navy-200 px-2.5 py-2 text-xs bg-white"
                        >
                          <option value="">Unassigned operator</option>
                          {operators.map((op) => (
                            <option key={op.user_id} value={op.user_id}>
                              {op.full_name} ({op.role_code})
                            </option>
                          ))}
                        </select>
                      </div>
                      <div>
                        <label className="block text-navy-600 mb-1">Reason (required)</label>
                        <textarea
                          rows={2}
                          value={assignReason}
                          onChange={(e) => setAssignReason(e.target.value)}
                          placeholder="Reason for assignment or reassignment..."
                          className="w-full rounded-lg border border-navy-200 px-2.5 py-1.5 text-xs"
                        />
                      </div>
                      {assignError && <ErrorBanner title="Assignment failed" message={assignError} />}
                      {assignSuccess && (
                        <p className="text-xs text-civicteal-800 bg-civicteal-50 border border-civicteal-100 rounded px-2.5 py-1.5">
                          {assignSuccess}
                        </p>
                      )}
                      <Button type="submit" size="sm" variant="primary" className="w-full" disabled={assignSaving}>
                        {assignSaving ? 'Saving...' : 'Save Assignment'}
                      </Button>
                    </form>
                  </CardContent>
                </Card>
              )}

              {/* E. Priority Breakdown & Override */}
              <Card>
                <CardHeader className="flex items-center justify-between gap-2">
                  <h2 className="text-sm font-semibold text-navy-900 flex items-center gap-1.5">
                    <SlidersHorizontal className="w-4 h-4 text-saffron-600" aria-hidden="true" />
                    Priority Score
                  </h2>
                  <Badge tone={isOverridden ? 'saffron' : 'slate'}>
                    {isOverridden ? 'Overridden' : 'Auto'}
                  </Badge>
                </CardHeader>
                <CardContent className="space-y-3 text-xs">
                  <div className="flex justify-between items-baseline">
                    <span className="text-navy-500">Active score</span>
                    <span className="text-2xl font-bold text-navy-900">
                      {fmtPts(issue.priority_score)}
                      <span className="text-xs text-navy-500"> / 100</span>
                    </span>
                  </div>

                  <dl className="space-y-1.5 pt-2 border-t border-navy-100">
                    <div className="flex justify-between">
                      <dt className="text-navy-600">Calculated base</dt>
                      <dd className="font-mono">{fmtPts(calcSource.total_score)}</dd>
                    </div>
                    <div className="flex justify-between">
                      <dt className="text-navy-600">Severity points</dt>
                      <dd className="font-mono">+{fmtPts(calcSource.severity_points)}</dd>
                    </div>
                    <div className="flex justify-between">
                      <dt className="text-navy-600">Safety hazard</dt>
                      <dd className="font-mono">+{fmtPts(calcSource.safety_hazard_points)}</dd>
                    </div>
                    <div className="flex justify-between">
                      <dt className="text-navy-600">Confirmed duplicates</dt>
                      <dd className="font-mono">+{fmtPts(calcSource.duplicate_points)}</dd>
                    </div>
                    <div className="flex justify-between">
                      <dt className="text-navy-600">Age bonus</dt>
                      <dd className="font-mono">+{fmtPts(calcSource.age_points)}</dd>
                    </div>
                  </dl>

                  {isOverridden && overrideMeta && (
                    <div className="rounded bg-amber-50 border border-amber-200 px-2.5 py-2 text-[11px] text-amber-900 space-y-0.5">
                      <p className="font-semibold">
                        Manual override active (#{overrideMeta.override_count ?? 1})
                      </p>
                      <p>Reason: {overrideMeta.reason}</p>
                    </div>
                  )}

                  {canOverridePriority && (
                    <form onSubmit={handleOverrideSubmit} className="pt-3 border-t border-navy-100 space-y-2.5">
                      <div>
                        <label className="block text-navy-600 mb-1">Override Score (0–100)</label>
                        <input
                          type="number"
                          min={0}
                          max={100}
                          step="0.5"
                          value={overrideScore}
                          onChange={(e) => setOverrideScore(e.target.value)}
                          className="w-full rounded-lg border border-navy-200 px-2.5 py-1.5 text-xs"
                        />
                      </div>
                      <div>
                        <label className="block text-navy-600 mb-1">Reason (required)</label>
                        <textarea
                          rows={2}
                          value={overrideReason}
                          onChange={(e) => setOverrideReason(e.target.value)}
                          placeholder="Why is manual override required?"
                          className="w-full rounded-lg border border-navy-200 px-2.5 py-1.5 text-xs"
                        />
                      </div>
                      {overrideError && <ErrorBanner title="Override rejected" message={overrideError} />}
                      {overrideSuccess && (
                        <p className="text-xs text-civicteal-800 bg-civicteal-50 border border-civicteal-100 rounded px-2.5 py-1.5">
                          {overrideSuccess}
                        </p>
                      )}
                      <Button type="submit" size="sm" variant="outline" className="w-full" disabled={overrideSaving}>
                        {overrideSaving ? 'Applying...' : 'Apply Priority Override'}
                      </Button>
                    </form>
                  )}
                </CardContent>
              </Card>
            </div>
          </div>
        </div>
      )}
    </DashboardLayout>
  );
};
