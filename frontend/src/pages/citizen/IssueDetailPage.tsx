import React, { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowLeft,
  Building2,
  Calendar,
  History,
  Image as ImageIcon,
  MapPin,
  MessageSquare,
  ShieldAlert,
  Tag,
} from 'lucide-react';
import { DashboardLayout } from '../../layouts/DashboardLayout';
import { Card, CardContent, CardHeader } from '../../components/Card';
import { Badge } from '../../components/Badge';
import { Button } from '../../components/Button';
import { ErrorBanner, LoadingState } from '../../components/FeedbackStates';
import { IssueTimeline } from '../../components/IssueTimeline';
import { PrivateEvidenceSection } from '../../components/PrivateEvidenceSection';
import { IssueMessagesSection } from '../../components/IssueMessagesSection';
import { CitizenFeedbackDisputeSection } from '../../components/CitizenFeedbackDisputeSection';
import { ApiClientError } from '../../services/api';
import { useLanguage } from '../../contexts/LanguageContext';
import {
  getIssueTimeline,
  getMyIssueById,
  listIssueAttachments,
  listIssueMessages,
} from '../../services/issueService';
import type {
  CitizenAttachmentSummary,
  CitizenIssueResponse,
  IssueMessage,
  TimelineEntry,
} from '../../types/issue';
import {
  formatDateTime,
  getAssetClassLabel,
  getLocationSourceLabel,
  getPriorityDisplay,
  getStatusDisplay,
} from '../../utils/issueDisplay';

function formatPoints(value: number | undefined): string {
  if (typeof value !== 'number' || Number.isNaN(value)) return '0';
  return Number.isInteger(value) ? String(value) : value.toFixed(1);
}

export const IssueDetailPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const { t } = useLanguage();
  const [issue, setIssue] = useState<CitizenIssueResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [notFound, setNotFound] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [timeline, setTimeline] = useState<TimelineEntry[]>([]);
  const [timelineLoading, setTimelineLoading] = useState(false);
  const [timelineError, setTimelineError] = useState<string | null>(null);

  const [attachments, setAttachments] = useState<CitizenAttachmentSummary[]>([]);
  const [attachmentsLoading, setAttachmentsLoading] = useState(false);
  const [attachmentsError, setAttachmentsError] = useState<string | null>(null);

  const [messages, setMessages] = useState<IssueMessage[]>([]);
  const [messagesLoading, setMessagesLoading] = useState(false);
  const [messagesError, setMessagesError] = useState<string | null>(null);

  const loadTimeline = useCallback(async (issueId: string) => {
    setTimelineLoading(true);
    setTimelineError(null);
    try {
      const res = await getIssueTimeline(issueId);
      setTimeline(res.items);
    } catch (err: unknown) {
      setTimelineError(err instanceof Error ? err.message : 'Unable to load status timeline.');
    } finally {
      setTimelineLoading(false);
    }
  }, []);

  const loadAttachments = useCallback(async (issueId: string) => {
    setAttachmentsLoading(true);
    setAttachmentsError(null);
    try {
      const res = await listIssueAttachments(issueId);
      setAttachments(res.items);
    } catch (err: unknown) {
      setAttachmentsError(
        err instanceof Error ? err.message : 'Unable to load evidence attachments.'
      );
    } finally {
      setAttachmentsLoading(false);
    }
  }, []);

  const loadMessages = useCallback(async (issueId: string) => {
    setMessagesLoading(true);
    setMessagesError(null);
    try {
      const res = await listIssueMessages(issueId);
      setMessages(res.items);
    } catch (err: unknown) {
      setMessagesError(err instanceof Error ? err.message : 'Unable to load public messages.');
    } finally {
      setMessagesLoading(false);
    }
  }, []);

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
      const data = await getMyIssueById(id);
      setIssue(data);
      void loadTimeline(data.id);
      void loadAttachments(data.id);
      void loadMessages(data.id);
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
  }, [id, loadAttachments, loadMessages, loadTimeline]);

  useEffect(() => {
    void loadIssue();
  }, [loadIssue]);

  const statusMeta = issue ? getStatusDisplay(issue.status) : null;
  const priorityMeta = issue ? getPriorityDisplay(issue.priority_level) : null;
  const bd = issue?.priority_breakdown ?? {};

  return (
    <DashboardLayout
      title={issue ? issue.title : 'Issue Details'}
      subtitle={
        issue
          ? `Reference ${issue.reference_code} • Submitted ${formatDateTime(issue.submitted_at)}`
          : 'Inspect your submitted civic issue details, routing explanation, and priority score.'
      }
      portalLabel={t('citizen.portalLabel')}
      portalTone="navy"
    >
      <div className="mb-5">
        <Link
          to="/citizen"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-navy-600 hover:text-navy-900"
        >
          <ArrowLeft className="w-4 h-4" aria-hidden="true" />
          {t('issue.backToDashboard')}
        </Link>
      </div>

      {loading && <LoadingState label="Loading report details..." />}

      {!loading && notFound && (
        <Card>
          <CardContent className="py-12 text-center space-y-3">
            <div className="mx-auto w-11 h-11 rounded-full bg-amber-50 text-amber-700 flex items-center justify-center">
              <AlertTriangle className="w-5 h-5" aria-hidden="true" />
            </div>
            <div>
              <h2 className="text-base font-semibold text-navy-900">Report not found</h2>
              <p className="text-sm text-navy-600 mt-1 max-w-md mx-auto">
                This report could not be found, or you do not have permission to view it.
              </p>
            </div>
            <div className="pt-2">
              <Link to="/citizen">
                <Button variant="outline" size="sm">
                  Return to My Reports
                </Button>
              </Link>
            </div>
          </CardContent>
        </Card>
      )}

      {!loading && !notFound && error && (
        <div className="space-y-3">
          <ErrorBanner title="Unable to load issue details" message={error} />
          <Button variant="outline" size="sm" onClick={() => void loadIssue()}>
            {t('common.retry')}
          </Button>
        </div>
      )}

      {!loading && !notFound && !error && issue && statusMeta && priorityMeta && (
        <div className="space-y-6">
          {/* Status & Summary Header Strip */}
          <Card>
            <CardContent className="flex flex-wrap items-center justify-between gap-4">
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-mono text-xs font-semibold px-2.5 py-1 rounded bg-navy-50 text-navy-800 border border-navy-200">
                  {issue.reference_code}
                </span>
                <Badge tone={statusMeta.tone}>
                  {(() => {
                    const key = `issue.statusLabels.${issue.status}`;
                    const translated = t(key);
                    return translated === key ? statusMeta.label : translated;
                  })()}
                </Badge>
                <Badge tone={priorityMeta.tone}>
                  {priorityMeta.label} Priority ({formatPoints(issue.priority_score)} / 100)
                </Badge>
                {issue.safety_hazard_flag && (
                  <Badge tone="red">
                    <ShieldAlert className="w-3.5 h-3.5" aria-hidden="true" />
                    Safety Hazard
                  </Badge>
                )}
                {issue.is_demo_data && <Badge tone="saffron">Simulated Data</Badge>}
              </div>

              <div className="flex items-center gap-1.5 text-xs text-navy-500">
                <Calendar className="w-3.5 h-3.5" aria-hidden="true" />
                <span>Submitted {formatDateTime(issue.submitted_at)}</span>
              </div>
            </CardContent>
          </Card>

          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            {/* Main column */}
            <div className="lg:col-span-2 space-y-6">
              <Card>
                <CardHeader>
                  <h2 className="text-sm font-semibold text-navy-900">Report Description</h2>
                </CardHeader>
                <CardContent className="space-y-4">
                  <p className="text-sm text-navy-800 whitespace-pre-line leading-relaxed">
                    {issue.description}
                  </p>
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 pt-3 border-t border-navy-100 text-sm">
                    <div>
                      <p className="text-xs text-navy-500 flex items-center gap-1">
                        <Tag className="w-3.5 h-3.5" aria-hidden="true" />
                        {t('issue.category')}
                      </p>
                      <p className="font-medium text-navy-900 mt-0.5">{issue.category_name}</p>
                    </div>
                    <div>
                      <p className="text-xs text-navy-500">Region / Ward</p>
                      <p className="font-medium text-navy-900 mt-0.5">{issue.region_name}</p>
                    </div>
                    <div>
                      <p className="text-xs text-navy-500">Asset Class Hint</p>
                      <p className="font-medium text-navy-900 mt-0.5">
                        {getAssetClassLabel(issue.asset_class_hint)}
                      </p>
                    </div>
                  </div>
                </CardContent>
              </Card>

              {/* Routing information */}
              <Card>
                <CardHeader>
                  <h2 className="text-sm font-semibold text-navy-900 flex items-center gap-2">
                    <Building2 className="w-4 h-4 text-civicteal-600" aria-hidden="true" />
                    Department Routing
                  </h2>
                </CardHeader>
                <CardContent className="space-y-2.5 text-sm">
                  <div>
                    <p className="text-xs text-navy-500">Assigned Department</p>
                    {issue.department_name ? (
                      <p className="font-semibold text-navy-900 mt-0.5">{issue.department_name}</p>
                    ) : (
                      <p className="font-medium text-saffron-700 mt-0.5">
                        Pending assignment — queued for manual district triage
                      </p>
                    )}
                  </div>
                  {issue.routing_explanation && (
                    <div className="rounded-lg bg-navy-50/70 border border-navy-100 px-3.5 py-2.5 text-xs text-navy-700">
                      <span className="font-semibold text-navy-900">Routing note: </span>
                      {issue.routing_explanation}
                    </div>
                  )}
                </CardContent>
              </Card>

              {/* Chronological Status Timeline */}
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

              {/* Private Evidence Section */}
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
                  />
                </CardContent>
              </Card>

              {/* Two-way Public Communication */}
              <Card>
                <CardHeader>
                  <h2 className="text-sm font-semibold text-navy-900 flex items-center gap-2">
                    <MessageSquare className="w-4 h-4 text-civicteal-600" aria-hidden="true" />
                    Public Communication ({messages.length})
                  </h2>
                </CardHeader>
                <CardContent>
                  <IssueMessagesSection
                    issueId={issue.id}
                    items={messages}
                    loading={messagesLoading}
                    error={messagesError}
                    onRetry={() => void loadMessages(issue.id)}
                    onMessageSent={() => loadMessages(issue.id)}
                  />
                </CardContent>
              </Card>

              {/* Day 10: Resolution Feedback & Disputes */}
              <CitizenFeedbackDisputeSection
                issueId={issue.id}
                issueStatus={issue.status}
                onIssueUpdated={loadIssue}
              />

              {/* Location details */}
              <Card>
                <CardHeader>
                  <h2 className="text-sm font-semibold text-navy-900 flex items-center gap-2">
                    <MapPin className="w-4 h-4 text-saffron-600" aria-hidden="true" />
                    Location Details
                  </h2>
                </CardHeader>
                <CardContent className="space-y-4 text-sm">
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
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
                      <p className="text-xs text-navy-500">Ward Label</p>
                      <p className="font-medium text-navy-900 mt-0.5">
                        {issue.location.ward_label || issue.region_name}
                      </p>
                    </div>
                    <div>
                      <p className="text-xs text-navy-500">Location Source</p>
                      <p className="font-medium text-navy-900 mt-0.5">
                        {getLocationSourceLabel(issue.location.location_source)}
                      </p>
                    </div>
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-3 border-t border-navy-100">
                    <div className="rounded-lg bg-navy-50/70 border border-navy-100 px-3 py-2">
                      <p className="text-[11px] font-medium text-navy-500">
                        Exact Coordinates (Visible only to you & authorised staff)
                      </p>
                      <p className="font-mono text-xs text-navy-900 mt-0.5">
                        {issue.location.latitude.toFixed(6)}, {issue.location.longitude.toFixed(6)}
                      </p>
                    </div>
                    <div className="rounded-lg bg-civicteal-50/60 border border-civicteal-100 px-3 py-2">
                      <p className="text-[11px] font-medium text-civicteal-800">
                        Public Map Grid Coordinates (~110 m rounded)
                      </p>
                      <p className="font-mono text-xs text-civicteal-900 mt-0.5">
                        {issue.location.public_lat.toFixed(3)}, {issue.location.public_lng.toFixed(3)}
                      </p>
                    </div>
                  </div>
                </CardContent>
              </Card>
            </div>

            {/* Sidebar column */}
            <div className="space-y-6">
              <Card>
                <CardHeader className="flex items-center justify-between gap-2">
                  <h2 className="text-sm font-semibold text-navy-900">Priority Breakdown</h2>
                  {bd.formula_version && (
                    <Badge tone="slate">Formula {String(bd.formula_version)}</Badge>
                  )}
                </CardHeader>
                <CardContent className="space-y-3 text-sm">
                  <div className="flex items-baseline justify-between">
                    <span className="text-xs text-navy-500">Score</span>
                    <span className="text-2xl font-bold text-navy-900">
                      {formatPoints(issue.priority_score)}
                      <span className="text-xs font-medium text-navy-500"> / 100</span>
                    </span>
                  </div>

                  <dl className="space-y-2 pt-2 border-t border-navy-100 text-xs">
                    <div className="flex justify-between gap-2">
                      <dt className="text-navy-600">
                        Category severity
                        {typeof bd.base_severity === 'number' ? ` (level ${bd.base_severity})` : ''}
                      </dt>
                      <dd className="font-mono font-medium text-navy-900">
                        +{formatPoints(bd.severity_points)}
                      </dd>
                    </div>
                    <div className="flex justify-between gap-2">
                      <dt className="text-navy-600">Safety hazard bonus</dt>
                      <dd className="font-mono font-medium text-navy-900">
                        +{formatPoints(bd.safety_hazard_points)}
                      </dd>
                    </div>
                    <div className="flex justify-between gap-2">
                      <dt className="text-navy-600">
                        Confirmed duplicates
                        {typeof bd.linked_duplicate_count === 'number'
                          ? ` (${bd.linked_duplicate_count})`
                          : ''}
                      </dt>
                      <dd className="font-mono font-medium text-navy-900">
                        +{formatPoints(bd.duplicate_points)}
                      </dd>
                    </div>
                    <div className="flex justify-between gap-2">
                      <dt className="text-navy-600">
                        Report age
                        {typeof bd.age_days === 'number' ? ` (${formatPoints(bd.age_days)} d)` : ''}
                      </dt>
                      <dd className="font-mono font-medium text-navy-900">
                        +{formatPoints(bd.age_points)}
                      </dd>
                    </div>
                    {typeof bd.raw_total === 'number' && bd.raw_total > issue.priority_score && (
                      <div className="flex justify-between gap-2 text-navy-500 pt-1 border-t border-dashed border-navy-100">
                        <dt>Unclamped total</dt>
                        <dd className="font-mono">{formatPoints(bd.raw_total)}</dd>
                      </div>
                    )}
                    <div className="flex justify-between gap-2 pt-2 border-t border-navy-200 font-semibold text-navy-900">
                      <dt>Final score</dt>
                      <dd className="font-mono">{formatPoints(issue.priority_score)} / 100</dd>
                    </div>
                  </dl>
                  <p className="text-[11px] text-navy-500">
                    Only human-confirmed duplicates add duplicate points. Suggested matches never
                    raise priority automatically.
                  </p>
                </CardContent>
              </Card>
            </div>
          </div>
        </div>
      )}
    </DashboardLayout>
  );
};
