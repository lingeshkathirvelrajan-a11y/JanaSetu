import { apiRequest } from './api';
import type {
  AttachmentSignedUrlResponse,
  CitizenAttachmentListResponse,
} from '../types/issue';
import type {
  DisputeReviewPayload,
  DisputeReviewResponse,
  DisputeStatus,
  EvidenceSignedUrlResponse,
  GovAnalyticsSummary,
  GovAssignPayload,
  GovAssignResponse,
  GovDepartmentOption,
  GovDisputeListResponse,
  GovIssueDetail,
  GovIssueDisputeListResponse,
  GovIssueListResponse,
  GovIssueQueryParams,
  GovMessage,
  GovMessageCreatePayload,
  GovMessageListResponse,
  GovOperatorOption,
  GovOverviewResponse,
  GovPriorityOverridePayload,
  GovPriorityOverrideResponse,
  GovRelationListResponse,
  GovRelationReviewPayload,
  GovRelationReviewResponse,
  GovStatusUpdatePayload,
  GovStatusUpdateResponse,
  GovTimelineResponse,
  ResolutionEvidence,
  ResolutionEvidenceListResponse,
  VerificationDecisionResponse,
  VerificationHistoryResponse,
  VerificationSubmitPayload,
} from '../types/gov';

export async function fetchGovOverview(): Promise<GovOverviewResponse> {
  return apiRequest<GovOverviewResponse>('/gov/overview');
}

export async function listGovIssues(
  params: GovIssueQueryParams = {}
): Promise<GovIssueListResponse> {
  const qs = new URLSearchParams();
  if (params.status) qs.set('status', params.status);
  if (params.priority) qs.set('priority', params.priority);
  if (params.category_id) qs.set('category_id', params.category_id);
  if (params.region_id) qs.set('region_id', params.region_id);
  if (params.department_id) qs.set('department_id', params.department_id);
  if (params.assigned_to_me) qs.set('assigned_to_me', 'true');
  if (params.unassigned) qs.set('unassigned', 'true');
  if (params.search && params.search.trim()) qs.set('search', params.search.trim());
  qs.set('limit', String(Math.max(1, Math.min(100, params.limit ?? 20))));
  qs.set('offset', String(Math.max(0, params.offset ?? 0)));

  return apiRequest<GovIssueListResponse>(`/gov/issues?${qs.toString()}`);
}

export async function getGovIssueById(issueId: string): Promise<GovIssueDetail> {
  return apiRequest<GovIssueDetail>(`/gov/issues/${encodeURIComponent(issueId)}`);
}

export async function getGovIssueTimeline(issueId: string): Promise<GovTimelineResponse> {
  return apiRequest<GovTimelineResponse>(`/gov/issues/${encodeURIComponent(issueId)}/timeline`);
}

export async function listGovIssueAttachments(
  issueId: string
): Promise<CitizenAttachmentListResponse> {
  return apiRequest<CitizenAttachmentListResponse>(
    `/gov/issues/${encodeURIComponent(issueId)}/attachments`
  );
}

export async function getGovAttachmentSignedUrl(
  issueId: string,
  attachmentId: string
): Promise<AttachmentSignedUrlResponse> {
  return apiRequest<AttachmentSignedUrlResponse>(
    `/gov/issues/${encodeURIComponent(issueId)}/attachments/${encodeURIComponent(attachmentId)}/signed-url`
  );
}

export async function updateGovIssueStatus(
  issueId: string,
  payload: GovStatusUpdatePayload
): Promise<GovStatusUpdateResponse> {
  return apiRequest<GovStatusUpdateResponse>(
    `/gov/issues/${encodeURIComponent(issueId)}/status`,
    {
      method: 'POST',
      body: JSON.stringify(payload),
    }
  );
}

export async function listGovDepartments(): Promise<GovDepartmentOption[]> {
  return apiRequest<GovDepartmentOption[]>('/gov/departments');
}

export async function listGovOperators(departmentId?: string): Promise<GovOperatorOption[]> {
  const qs = departmentId ? `?department_id=${encodeURIComponent(departmentId)}` : '';
  return apiRequest<GovOperatorOption[]>(`/gov/staff/operators${qs}`);
}

export async function assignGovIssue(
  issueId: string,
  payload: GovAssignPayload
): Promise<GovAssignResponse> {
  return apiRequest<GovAssignResponse>(`/gov/issues/${encodeURIComponent(issueId)}/assign`, {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function listGovIssueRelations(issueId: string): Promise<GovRelationListResponse> {
  return apiRequest<GovRelationListResponse>(
    `/gov/issues/${encodeURIComponent(issueId)}/relations`
  );
}

export async function reviewGovIssueRelation(
  issueId: string,
  relationId: string,
  payload: GovRelationReviewPayload
): Promise<GovRelationReviewResponse> {
  return apiRequest<GovRelationReviewResponse>(
    `/gov/issues/${encodeURIComponent(issueId)}/relations/${encodeURIComponent(relationId)}/review`,
    {
      method: 'POST',
      body: JSON.stringify(payload),
    }
  );
}

export async function overrideGovIssuePriority(
  issueId: string,
  payload: GovPriorityOverridePayload
): Promise<GovPriorityOverrideResponse> {
  return apiRequest<GovPriorityOverrideResponse>(
    `/gov/issues/${encodeURIComponent(issueId)}/priority-override`,
    {
      method: 'POST',
      body: JSON.stringify(payload),
    }
  );
}

export async function listGovIssueMessages(issueId: string): Promise<GovMessageListResponse> {
  return apiRequest<GovMessageListResponse>(`/gov/issues/${encodeURIComponent(issueId)}/messages`);
}

export async function sendGovIssueMessage(
  issueId: string,
  payload: GovMessageCreatePayload
): Promise<GovMessage> {
  return apiRequest<GovMessage>(`/gov/issues/${encodeURIComponent(issueId)}/messages`, {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function fetchGovAnalyticsSummary(): Promise<GovAnalyticsSummary> {
  return apiRequest<GovAnalyticsSummary>('/gov/analytics/summary');
}

// ---------------------------------------------------------------------------
// Day 9 Task 5: Resolution Evidence & Independent Verification
// ---------------------------------------------------------------------------

export async function submitResolutionEvidence(
  issueId: string,
  file: File,
  workSummary: string,
  capturedAtDeclared?: string
): Promise<ResolutionEvidence> {
  const formData = new FormData();
  formData.append('file', file);
  formData.append('work_summary', workSummary.trim());
  if (capturedAtDeclared && capturedAtDeclared.trim()) {
    formData.append('captured_at_declared', capturedAtDeclared.trim());
  }

  return apiRequest<ResolutionEvidence>(
    `/gov/issues/${encodeURIComponent(issueId)}/evidence`,
    {
      method: 'POST',
      body: formData,
    }
  );
}

export async function listResolutionEvidence(
  issueId: string
): Promise<ResolutionEvidenceListResponse> {
  return apiRequest<ResolutionEvidenceListResponse>(
    `/gov/issues/${encodeURIComponent(issueId)}/evidence`
  );
}

export async function getResolutionEvidenceSignedUrl(
  issueId: string,
  evidenceId: string
): Promise<EvidenceSignedUrlResponse> {
  return apiRequest<EvidenceSignedUrlResponse>(
    `/gov/issues/${encodeURIComponent(issueId)}/evidence/${encodeURIComponent(evidenceId)}/signed-url`
  );
}

export async function submitVerificationDecision(
  issueId: string,
  payload: VerificationSubmitPayload
): Promise<VerificationDecisionResponse> {
  return apiRequest<VerificationDecisionResponse>(
    `/gov/issues/${encodeURIComponent(issueId)}/verify`,
    {
      method: 'POST',
      body: JSON.stringify(payload),
    }
  );
}

export async function listVerificationHistory(
  issueId: string
): Promise<VerificationHistoryResponse> {
  return apiRequest<VerificationHistoryResponse>(
    `/gov/issues/${encodeURIComponent(issueId)}/verifications`
  );
}

// ---------------------------------------------------------------------------
// Day 10 Task 3: Government Dispute Queue & Review
// ---------------------------------------------------------------------------

export async function listGovDisputes(params?: {
  status?: DisputeStatus | '';
  limit?: number;
  offset?: number;
}): Promise<GovDisputeListResponse> {
  const query = new URLSearchParams();
  if (params?.status) query.set('status', params.status);
  if (typeof params?.limit === 'number') query.set('limit', String(params.limit));
  if (typeof params?.offset === 'number') query.set('offset', String(params.offset));
  const qs = query.toString();
  return apiRequest<GovDisputeListResponse>(`/gov/disputes${qs ? `?${qs}` : ''}`);
}

export async function listGovIssueDisputes(
  issueId: string
): Promise<GovIssueDisputeListResponse> {
  return apiRequest<GovIssueDisputeListResponse>(
    `/gov/issues/${encodeURIComponent(issueId)}/disputes`
  );
}

export async function reviewGovDispute(
  issueId: string,
  disputeId: string,
  payload: DisputeReviewPayload
): Promise<DisputeReviewResponse> {
  return apiRequest<DisputeReviewResponse>(
    `/gov/issues/${encodeURIComponent(issueId)}/disputes/${encodeURIComponent(disputeId)}/review`,
    {
      method: 'POST',
      body: JSON.stringify(payload),
    }
  );
}
