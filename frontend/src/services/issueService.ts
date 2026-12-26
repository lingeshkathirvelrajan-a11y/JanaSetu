import { apiRequest } from './api';
import type {
  AttachmentSignedUrlResponse,
  CitizenAttachmentListResponse,
  CitizenDisputeListResponse,
  CitizenFeedbackListResponse,
  CitizenIssueListResponse,
  CitizenIssueResponse,
  DisputeCreatePayload,
  DisputeCreateResponse,
  FeedbackCreatePayload,
  FeedbackCreateResponse,
  IssueAttachmentResponse,
  IssueCreatePayload,
  IssueMessage,
  IssueMessageListResponse,
  IssueTimelineResponse,
} from '../types/issue';

/**
 * Create a civic issue via the existing authenticated API client.
 * Never constructs Authorization headers manually; apiRequest attaches the active token.
 */
export async function createCivicIssue(
  payload: IssueCreatePayload
): Promise<CitizenIssueResponse> {
  return apiRequest<CitizenIssueResponse>('/issues', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

/**
 * List civic issues submitted by the currently authenticated citizen.
 */
export async function listMyIssues(
  limit = 10,
  offset = 0
): Promise<CitizenIssueListResponse> {
  const safeLimit = Math.max(1, Math.min(100, Math.floor(limit)));
  const safeOffset = Math.max(0, Math.floor(offset));
  const query = new URLSearchParams({
    limit: String(safeLimit),
    offset: String(safeOffset),
  });
  return apiRequest<CitizenIssueListResponse>(`/issues/my?${query.toString()}`);
}

/**
 * Retrieve a single civic issue owned by the currently authenticated citizen.
 * Returns HTTP 404 (ApiClientError) if not found or owned by another user.
 */
export async function getMyIssueById(issueId: string): Promise<CitizenIssueResponse> {
  return apiRequest<CitizenIssueResponse>(`/issues/${encodeURIComponent(issueId)}`);
}

/**
 * Upload a private evidence image AFTER the parent issue has been created.
 */
export async function uploadIssueAttachment(
  issueId: string,
  file: File
): Promise<IssueAttachmentResponse> {
  const formData = new FormData();
  formData.append('file', file);

  return apiRequest<IssueAttachmentResponse>(`/issues/${encodeURIComponent(issueId)}/attachments`, {
    method: 'POST',
    body: formData,
  });
}

export async function getIssueTimeline(issueId: string): Promise<IssueTimelineResponse> {
  return apiRequest<IssueTimelineResponse>(`/issues/${encodeURIComponent(issueId)}/timeline`);
}

export async function listIssueAttachments(
  issueId: string
): Promise<CitizenAttachmentListResponse> {
  return apiRequest<CitizenAttachmentListResponse>(
    `/issues/${encodeURIComponent(issueId)}/attachments`
  );
}

/**
 * Request a short-lived signed download URL ONLY when the user chooses to view the photo.
 */
export async function getAttachmentSignedUrl(
  issueId: string,
  attachmentId: string
): Promise<AttachmentSignedUrlResponse> {
  return apiRequest<AttachmentSignedUrlResponse>(
    `/issues/${encodeURIComponent(issueId)}/attachments/${encodeURIComponent(attachmentId)}/signed-url`
  );
}

export async function listIssueMessages(issueId: string): Promise<IssueMessageListResponse> {
  return apiRequest<IssueMessageListResponse>(`/issues/${encodeURIComponent(issueId)}/messages`);
}

export async function sendIssueMessage(
  issueId: string,
  messageText: string
): Promise<IssueMessage> {
  return apiRequest<IssueMessage>(`/issues/${encodeURIComponent(issueId)}/messages`, {
    method: 'POST',
    body: JSON.stringify({ message_text: messageText }),
  });
}

// ---------------------------------------------------------------------------
// Day 10 Task 3: Citizen Reporter Feedback & Disputes
// ---------------------------------------------------------------------------

export async function submitIssueFeedback(
  issueId: string,
  payload: FeedbackCreatePayload
): Promise<FeedbackCreateResponse> {
  return apiRequest<FeedbackCreateResponse>(
    `/issues/${encodeURIComponent(issueId)}/feedback`,
    {
      method: 'POST',
      body: JSON.stringify(payload),
    }
  );
}

export async function listMyIssueFeedback(
  issueId: string
): Promise<CitizenFeedbackListResponse> {
  return apiRequest<CitizenFeedbackListResponse>(
    `/issues/${encodeURIComponent(issueId)}/feedback`
  );
}

export async function createIssueDispute(
  issueId: string,
  payload: DisputeCreatePayload
): Promise<DisputeCreateResponse> {
  return apiRequest<DisputeCreateResponse>(
    `/issues/${encodeURIComponent(issueId)}/disputes`,
    {
      method: 'POST',
      body: JSON.stringify(payload),
    }
  );
}

export async function listMyIssueDisputes(
  issueId: string
): Promise<CitizenDisputeListResponse> {
  return apiRequest<CitizenDisputeListResponse>(
    `/issues/${encodeURIComponent(issueId)}/disputes`
  );
}
