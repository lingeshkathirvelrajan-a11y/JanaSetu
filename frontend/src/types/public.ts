/** Strict zero-PII TypeScript interfaces matching backend `app/schemas/public.py`. */

export interface PublicCategoryStat {
  category_code: string;
  category_name: string;
  count: number;
}

export interface PublicStatsResponse {
  total_issues: number;
  open_issues: number;
  in_progress_issues: number;
  pending_verification_issues: number;
  resolved_issues: number;
  closed_issues: number;
  by_status: Record<string, number>;
  by_priority: Record<string, number>;
  by_category: PublicCategoryStat[];
  data_notice: string;
}

export interface PublicMapPoint {
  id: string;
  reference_code: string;
  category_code: string;
  category_name: string;
  region_code: string;
  region_name: string;
  department_name: string | null;
  status: string;
  priority_level: string;
  public_lat: number;
  public_lng: number;
  submitted_at: string;
  resolved_at: string | null;
  is_demo_data: boolean;
}

export interface PublicMapResponse {
  items: PublicMapPoint[];
  total: number;
  data_notice: string;
}

export interface PublicCommunityFeedbackSummary {
  total_count: number;
  average_rating: number | null;
  satisfied_count: number;
  dissatisfied_count: number;
}

export interface PublicIssueSummary {
  id: string;
  reference_code: string;
  category_code: string;
  category_name: string;
  region_code: string;
  region_name: string;
  department_code: string | null;
  department_name: string | null;
  status: string;
  priority_level: string;
  safety_hazard_flag: boolean;
  public_lat: number;
  public_lng: number;
  submitted_at: string;
  resolved_at: string | null;
  closed_at: string | null;
  verification_outcome: string | null;
  community_feedback: PublicCommunityFeedbackSummary;
  is_demo_data: boolean;
}

export interface PublicIssueListResponse {
  items: PublicIssueSummary[];
  total: number;
  limit: number;
  offset: number;
  data_notice: string;
}

export interface PublicTimelineEntry {
  from_status: string | null;
  to_status: string;
  created_at: string;
}

export interface PublicIssueDetail extends PublicIssueSummary {
  public_timeline: PublicTimelineEntry[];
  data_notice: string;
}

export interface PublicDepartmentActivity {
  department_code: string;
  department_name: string;
  government_level_name: string;
  region_name: string;
  total_issues: number;
  open_issues: number;
  resolved_or_closed_issues: number;
  avg_resolution_hours: number | null;
  sla_target_hours: number;
  is_simulated: boolean;
}

export interface PublicDepartmentActivityListResponse {
  items: PublicDepartmentActivity[];
  total: number;
  data_notice: string;
}

export interface CommunityFeedbackSubmitPayload {
  rating?: number | null;
  is_satisfied?: boolean | null;
  comment?: string | null;
}

export interface CommunityFeedbackSubmitResponse {
  feedback: {
    id: string;
    issue_id: string;
    feedback_type: string;
    rating: number | null;
    is_satisfied: boolean | null;
    comment: string | null;
    created_at: string;
  };
  issue_id: string;
  reference_code: string;
  issue_status: string;
}
