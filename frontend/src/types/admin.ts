/** Strict TypeScript DTOs matching backend `app/schemas/admin.py` & `app/schemas/intelligence.py`. */

export interface AuditLogEntry {
  id: string;
  actor_role: string | null;
  action: string;
  entity_type: string;
  entity_id: string | null;
  region_id: string | null;
  region_name: string | null;
  department_id: string | null;
  department_name: string | null;
  summary: Record<string, unknown>;
  created_at: string;
}

export interface AuditLogListResponse {
  items: AuditLogEntry[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface AuditLogQueryParams {
  page?: number;
  page_size?: number;
  action?: string;
  entity_type?: string;
  entity_id?: string;
  date_from?: string;
  date_to?: string;
}

export interface JurisdictionRule {
  id: string;
  department_id: string;
  department_code: string;
  department_name: string;
  category_id: string;
  category_code: string;
  category_name: string;
  region_id: string;
  region_code: string;
  region_name: string;
  local_body_id: string | null;
  local_body_name: string | null;
  asset_class: string | null;
  match_priority: number;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface JurisdictionRuleListResponse {
  items: JurisdictionRule[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface IntelligenceTrendBucket {
  label: string;
  window_start: string;
  window_end: string;
  issue_count: number;
}

export interface IntelligenceBreakdown {
  id: string | null;
  code: string;
  name: string;
  total_issues: number;
  open_issues: number;
  resolved_or_closed_issues: number;
}

export interface IntelligenceSummaryResponse {
  total_issues: number;
  open_issues: number;
  in_progress_issues: number;
  pending_verification_issues: number;
  resolved_issues: number;
  closed_issues: number;
  avg_resolution_hours: number | null;
  avg_backlog_age_hours: number | null;
  dispute_rate: number | null;
  disputed_issue_count: number;
  dispute_eligible_issue_count: number;
  reopen_rate: number | null;
  reopened_issue_count: number;
  ever_resolved_issue_count: number;
  trend_buckets: IntelligenceTrendBucket[];
  department_breakdown: IntelligenceBreakdown[];
  region_breakdown: IntelligenceBreakdown[];
  is_platform_admin_redacted: boolean;
  metric_definitions: Record<string, string>;
  data_notice: string;
}

export interface RecurringCluster {
  grouping_type: 'asset' | 'public_grid_cell';
  group_key: string;
  asset_id: string | null;
  asset_label: string | null;
  public_lat: number | null;
  public_lng: number | null;
  category_code: string;
  category_name: string;
  region_name: string | null;
  distinct_issue_count: number;
  analysis_window_days: number;
  threshold: number;
  earliest_submitted_at: string;
  latest_submitted_at: string;
  rule_explanation: string;
}

export interface PreventiveRecommendation {
  recommendation_id: string;
  reference_type: 'asset' | 'public_grid_cell' | 'region';
  reference_id: string;
  reference_label: string;
  recommendation_type: string;
  triggering_count: number;
  threshold: number;
  analysis_window_days: number;
  reason: string;
  suggested_action: string;
  is_rule_based: boolean;
  data_notice: string;
}

export interface RecurringIntelligenceResponse {
  analysis_window_days: number;
  threshold: number;
  clusters: RecurringCluster[];
  recommendations: PreventiveRecommendation[];
  total_clusters: number;
  data_notice: string;
}

export interface HotspotItem {
  region_id: string;
  region_code: string;
  region_name: string;
  category_code: string;
  category_name: string;
  status_counts: Record<string, number>;
  total_count: number;
  period_days: number;
}

export interface HotspotSummaryResponse {
  period_days: number;
  classification: string;
  is_predictive_risk_score: boolean;
  items: HotspotItem[];
  total_groups: number;
  data_notice: string;
}

export interface AssetIntelligence {
  id: string;
  asset_code: string;
  asset_type: string;
  name_en: string;
  name_ta: string | null;
  region_id: string;
  region_name: string;
  department_id: string | null;
  department_name: string | null;
  condition_status: string;
  is_simulated: boolean;
  public_issue_count: number;
  recurring_issue_count: number;
}

export interface AssetIntelligenceListResponse {
  items: AssetIntelligence[];
  total: number;
  analysis_window_days: number;
  recurring_threshold: number;
  data_notice: string;
}
