import { apiRequest } from './api';
import type {
  CommunityFeedbackSubmitPayload,
  CommunityFeedbackSubmitResponse,
  PublicDepartmentActivityListResponse,
  PublicIssueDetail,
  PublicIssueListResponse,
  PublicMapResponse,
  PublicStatsResponse,
} from '../types/public';

export async function fetchPublicStats(): Promise<PublicStatsResponse> {
  return apiRequest<PublicStatsResponse>('/public/stats', { skipAuth: true });
}

export async function fetchPublicMapPoints(params?: {
  category_code?: string;
  status?: string;
  region_code?: string;
  limit?: number;
}): Promise<PublicMapResponse> {
  const query = new URLSearchParams();
  if (params?.category_code) query.set('category_code', params.category_code);
  if (params?.status) query.set('status', params.status);
  if (params?.region_code) query.set('region_code', params.region_code);
  if (typeof params?.limit === 'number') query.set('limit', String(params.limit));
  const qs = query.toString();
  return apiRequest<PublicMapResponse>(`/public/map${qs ? `?${qs}` : ''}`, { skipAuth: true });
}

export async function fetchPublicIssues(params?: {
  category_code?: string;
  status?: string;
  region_code?: string;
  department_code?: string;
  limit?: number;
  offset?: number;
}): Promise<PublicIssueListResponse> {
  const query = new URLSearchParams();
  if (params?.category_code) query.set('category_code', params.category_code);
  if (params?.status) query.set('status', params.status);
  if (params?.region_code) query.set('region_code', params.region_code);
  if (params?.department_code) query.set('department_code', params.department_code);
  if (typeof params?.limit === 'number') query.set('limit', String(params.limit));
  if (typeof params?.offset === 'number') query.set('offset', String(params.offset));
  const qs = query.toString();
  return apiRequest<PublicIssueListResponse>(`/public/issues${qs ? `?${qs}` : ''}`, {
    skipAuth: true,
  });
}

export async function fetchPublicIssueDetail(issueId: string): Promise<PublicIssueDetail> {
  return apiRequest<PublicIssueDetail>(`/public/issues/${encodeURIComponent(issueId)}`, {
    skipAuth: true,
  });
}

export async function fetchPublicDepartmentSummary(): Promise<PublicDepartmentActivityListResponse> {
  return apiRequest<PublicDepartmentActivityListResponse>('/public/departments/summary', {
    skipAuth: true,
  });
}

/**
 * Authenticated citizen action ONLY — never sends user_id or feedback_type.
 * Backend enforces `citizen` role, non-reporter independence, and duplicate checks.
 */
export async function submitCommunityFeedback(
  issueId: string,
  payload: CommunityFeedbackSubmitPayload
): Promise<CommunityFeedbackSubmitResponse> {
  return apiRequest<CommunityFeedbackSubmitResponse>(
    `/issues/${encodeURIComponent(issueId)}/community-feedback`,
    {
      method: 'POST',
      body: JSON.stringify(payload),
    }
  );
}
