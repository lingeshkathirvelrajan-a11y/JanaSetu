import { apiRequest } from './api';
import type {
  AssetIntelligenceListResponse,
  AuditLogListResponse,
  AuditLogQueryParams,
  HotspotSummaryResponse,
  IntelligenceSummaryResponse,
  JurisdictionRuleListResponse,
  RecurringIntelligenceResponse,
} from '../types/admin';

export async function fetchAdminAuditLogs(
  params?: AuditLogQueryParams
): Promise<AuditLogListResponse> {
  const query = new URLSearchParams();
  if (typeof params?.page === 'number') query.set('page', String(params.page));
  if (typeof params?.page_size === 'number') query.set('page_size', String(params.page_size));
  if (params?.action?.trim()) query.set('action', params.action.trim());
  if (params?.entity_type?.trim()) query.set('entity_type', params.entity_type.trim());
  if (params?.entity_id?.trim()) query.set('entity_id', params.entity_id.trim());
  if (params?.date_from?.trim()) query.set('date_from', params.date_from.trim());
  if (params?.date_to?.trim()) query.set('date_to', params.date_to.trim());
  const qs = query.toString();
  return apiRequest<AuditLogListResponse>(`/admin/audit-logs${qs ? `?${qs}` : ''}`);
}

export async function fetchAdminJurisdictions(params?: {
  page?: number;
  page_size?: number;
  is_active?: boolean | null;
}): Promise<JurisdictionRuleListResponse> {
  const query = new URLSearchParams();
  if (typeof params?.page === 'number') query.set('page', String(params.page));
  if (typeof params?.page_size === 'number') query.set('page_size', String(params.page_size));
  if (typeof params?.is_active === 'boolean') query.set('is_active', String(params.is_active));
  const qs = query.toString();
  return apiRequest<JurisdictionRuleListResponse>(`/admin/jurisdictions${qs ? `?${qs}` : ''}`);
}

export async function fetchIntelligenceSummary(): Promise<IntelligenceSummaryResponse> {
  return apiRequest<IntelligenceSummaryResponse>('/gov/intelligence/summary');
}

export async function fetchRecurringIntelligence(
  windowDays = 60,
  minIssues = 2
): Promise<RecurringIntelligenceResponse> {
  const query = new URLSearchParams({
    window_days: String(windowDays),
    min_issues: String(minIssues),
  });
  return apiRequest<RecurringIntelligenceResponse>(
    `/gov/intelligence/recurring?${query.toString()}`
  );
}

export async function fetchCivicHotspots(periodDays = 60): Promise<HotspotSummaryResponse> {
  const query = new URLSearchParams({ period_days: String(periodDays) });
  return apiRequest<HotspotSummaryResponse>(`/gov/intelligence/hotspots?${query.toString()}`);
}

export async function fetchAssetIntelligence(): Promise<AssetIntelligenceListResponse> {
  return apiRequest<AssetIntelligenceListResponse>('/gov/intelligence/assets');
}
