import type { IssueStatus } from './issueStatus';

export type { IssueStatus };
export type PriorityLevel = 'low' | 'medium' | 'high' | 'critical';

export interface GovOverviewResponse {
  portal: string;
  message: string;
  department_scopes: string[];
  open_queue_count: number;
  pending_verification_count: number;
  is_platform_admin_redacted: boolean;
  next_milestone: string;
  permissions: string[];
}

export interface GovIssueLocation {
  latitude: number | null;
  longitude: number | null;
  public_lat: number;
  public_lng: number;
  address_text: string | null;
  landmark_text: string | null;
  ward_label: string | null;
  location_source: string;
}

export interface GovIssueSummary {
  id: string;
  reference_code: string;
  title: string;
  status: IssueStatus;
  priority_level: PriorityLevel;
  priority_score: number;
  safety_hazard_flag: boolean;
  category_id: string;
  category_code: string;
  category_name: string;
  region_id: string;
  region_name: string;
  department_id: string | null;
  department_name: string | null;
  assigned_operator_id: string | null;
  assigned_operator_name: string | null;
  is_demo_data: boolean;
  is_redacted: boolean;
  submitted_at: string;
  updated_at: string;
}

export interface GovIssueListResponse {
  items: GovIssueSummary[];
  total: number;
  limit: number;
  offset: number;
}

export interface GovIssueQueryParams {
  status?: IssueStatus | '';
  priority?: PriorityLevel | '';
  category_id?: string;
  region_id?: string;
  department_id?: string;
  assigned_to_me?: boolean;
  unassigned?: boolean;
  search?: string;
  limit?: number;
  offset?: number;
}

export interface ManualOverrideMeta {
  overridden?: boolean;
  override_count?: number;
  score?: number;
  level?: string;
  previous_score?: number;
  previous_level?: string;
  reason?: string;
  overridden_by?: string;
  overridden_by_role?: string;
  overridden_at?: string;
}

export interface GovPriorityBreakdown {
  formula_version?: string;
  base_severity?: number;
  severity_points?: number;
  safety_hazard_flag?: boolean;
  safety_hazard_points?: number;
  linked_duplicate_count?: number;
  duplicate_points?: number;
  age_days?: number;
  age_points?: number;
  raw_total?: number;
  total_score?: number;
  original_calculated?: GovPriorityBreakdown;
  manual_override?: ManualOverrideMeta;
  [key: string]: unknown;
}

export interface GovIssueDetail {
  id: string;
  reference_code: string;
  title: string;
  description: string;
  status: IssueStatus;
  priority_level: PriorityLevel;
  priority_score: number;
  priority_breakdown: GovPriorityBreakdown;
  safety_hazard_flag: boolean;
  category_id: string;
  category_code: string;
  category_name: string;
  region_id: string;
  region_name: string;
  department_id: string | null;
  department_name: string | null;
  assigned_operator_id: string | null;
  assigned_operator_name: string | null;
  asset_class_hint: string | null;
  routing_explanation: string | null;
  duplicate_of_issue_id: string | null;
  is_demo_data: boolean;
  is_redacted: boolean;
  location: GovIssueLocation;
  submitted_at: string;
  resolved_at: string | null;
  closed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface GovTimelineEntry {
  id: string;
  from_status: string | null;
  to_status: string;
  public_note: string | null;
  internal_note: string | null;
  created_at: string;
}

export interface GovTimelineResponse {
  issue_id: string;
  items: GovTimelineEntry[];
}

export interface GovStatusUpdatePayload {
  to_status: IssueStatus;
  public_note?: string | null;
  internal_note?: string | null;
}

export interface GovStatusUpdateResponse {
  issue_id: string;
  reference_code: string;
  from_status: string | null;
  to_status: string;
  public_note: string | null;
  internal_note: string | null;
  updated_at: string;
}

export interface GovDepartmentOption {
  id: string;
  code: string;
  name_en: string;
  region_id: string;
  is_simulated: boolean;
}

export interface GovOperatorOption {
  user_id: string;
  full_name: string;
  role_code: string;
  department_id: string;
  department_name: string;
}

export interface GovAssignPayload {
  to_department_id?: string | null;
  to_operator_id?: string | null;
  reason: string;
}

export interface GovAssignResponse {
  issue_id: string;
  reference_code: string;
  assignment_id: string;
  assignment_type: string;
  from_department_id: string | null;
  to_department_id: string;
  to_department_name: string;
  from_operator_id: string | null;
  to_operator_id: string | null;
  to_operator_name: string | null;
  reason: string;
  created_at: string;
}

export interface GovRelation {
  id: string;
  direction: 'incoming' | 'outgoing';
  relation_type: string;
  status: 'suggested' | 'confirmed' | 'dismissed';
  similarity_score: number | null;
  distance_meters: number | null;
  source_issue_id: string;
  related_issue_id: string;
  counterparty_issue_id: string;
  counterparty_reference_code: string;
  counterparty_title: string;
  counterparty_status: string;
  reviewed_by: string | null;
  created_at: string;
}

export interface GovRelationListResponse {
  issue_id: string;
  items: GovRelation[];
}

export interface GovRelationReviewPayload {
  decision: 'confirmed' | 'dismissed';
  reason: string;
}

export interface GovRelationReviewResponse {
  relation_id: string;
  issue_id: string;
  related_issue_id: string;
  relation_type: string;
  previous_status: string;
  new_status: string;
  priority_recalculated: boolean;
  canonical_issue_id: string | null;
  canonical_priority_score: number | null;
  canonical_priority_level: string | null;
  reason: string;
}

export interface GovPriorityOverridePayload {
  priority_score: number;
  reason: string;
}

export interface GovPriorityOverrideResponse {
  issue_id: string;
  reference_code: string;
  previous_score: number;
  previous_level: string;
  new_score: number;
  new_level: string;
  original_calculated_score: number | null;
  priority_breakdown: GovPriorityBreakdown;
  reason: string;
  updated_at: string;
}

export interface GovMessage {
  id: string;
  issue_id: string;
  sender_role_label: string;
  message_text: string;
  is_internal: boolean;
  is_own_message: boolean;
  created_at: string;
}

export interface GovMessageListResponse {
  issue_id: string;
  items: GovMessage[];
}

export interface GovMessageCreatePayload {
  message_text: string;
  is_internal: boolean;
}

export interface CategoryCount {
  category_id: string;
  category_code: string;
  category_name: string;
  count: number;
}

export interface OperatorWorkload {
  operator_id: string;
  operator_name: string;
  department_id: string | null;
  open_issues_count: number;
}

export interface GovAnalyticsSummary {
  total_issues: number;
  unassigned_manual_triage_count: number;
  by_status: Record<string, number>;
  by_priority: Record<string, number>;
  by_category: CategoryCount[];
  operator_workload: OperatorWorkload[];
  is_platform_admin_redacted: boolean;
  disclaimer: string;
}

// ---------------------------------------------------------------------------
// Day 9 Task 5: Resolution Evidence, CV Advisory & Independent Verification
// ---------------------------------------------------------------------------

export interface EvidenceCvSignals {
  analysis_stage?: string;
  before_evidence_hash_match?: boolean;
  previous_resolution_evidence_hash_match?: boolean;
  any_hash_reuse_detected?: boolean;
  advisory_note?: string;
  opencv_analyzed?: boolean;
  cv_analysis_status?: string;
  image_sharpness_score?: number | null;
  blur_advisory?: string;
  mean_luminance?: number | null;
  brightness_advisory?: string;
  contrast_std?: number | null;
  low_contrast_detected?: boolean | null;
  blank_image_suspected?: boolean | null;
  image_comparison_available?: boolean;
  histogram_correlation?: number | null;
  mean_abs_grayscale_diff?: number | null;
  visual_difference_detected?: boolean | null;
  advisory_warnings?: string[];
  analysis_version?: string;
  advisory_statement?: string;
  [key: string]: unknown;
}

export interface ResolutionEvidence {
  id: string;
  issue_id: string;
  submitted_by: string;
  submitted_by_name: string | null;
  mime_type: string;
  file_size_bytes: number;
  sha256_hash: string;
  width_px: number | null;
  height_px: number | null;
  captured_at_declared: string | null;
  exif_available: boolean;
  exif_metadata: Record<string, unknown> | null;
  cv_signals: EvidenceCvSignals | null;
  work_summary: string;
  is_public_permitted: boolean;
  created_at: string;
}

export interface ResolutionEvidenceListResponse {
  issue_id: string;
  items: ResolutionEvidence[];
}

export interface EvidenceSignedUrlResponse {
  evidence_id: string;
  issue_id: string;
  signed_url: string;
  expires_in_seconds: number;
  mime_type: string;
}

export type VerificationDecision = 'approved' | 'needs_rework' | 'rejected';

export interface VerificationChecklist {
  location_matches_report: boolean;
  work_appears_complete: boolean;
  evidence_is_clear: boolean;
  no_safety_hazard_remaining: boolean;
  cv_advisory_reviewed: boolean;
}

export interface VerificationSubmitPayload {
  evidence_id: string;
  decision: VerificationDecision;
  remarks: string;
  checklist_json: VerificationChecklist;
}

export interface VerificationRecord {
  id: string;
  issue_id: string;
  evidence_id: string;
  verifier_id: string;
  verifier_name: string | null;
  decision: VerificationDecision;
  checklist_json: Record<string, boolean>;
  remarks: string;
  verified_at: string;
}

export interface VerificationDecisionResponse {
  verification: VerificationRecord;
  issue_id: string;
  reference_code: string;
  previous_status: string;
  new_status: string;
}

export interface VerificationHistoryResponse {
  issue_id: string;
  items: VerificationRecord[];
}

// ---------------------------------------------------------------------------
// Day 10 Task 3: Government Dispute Queue & Review
// ---------------------------------------------------------------------------

export type DisputeStatus = 'open' | 'under_review' | 'upheld_reopened' | 'dismissed';
export type DisputeReviewDecision = 'under_review' | 'upheld_reopened' | 'dismissed';

export interface GovDispute {
  id: string;
  issue_id: string;
  issue_reference_code: string;
  issue_title: string;
  issue_status: string;
  department_id: string | null;
  region_id: string;
  reason_code: string;
  description: string;
  status: DisputeStatus;
  reviewed_by: string | null;
  reviewer_name: string | null;
  resolution_note: string | null;
  created_at: string;
  resolved_at: string | null;
}

export interface GovDisputeListResponse {
  items: GovDispute[];
  total: number;
  limit: number;
  offset: number;
}

export interface GovIssueDisputeListResponse {
  issue_id: string;
  items: GovDispute[];
}

export interface DisputeReviewPayload {
  decision: DisputeReviewDecision;
  resolution_note: string;
}

export interface DisputeReviewResponse {
  dispute: GovDispute;
  issue_id: string;
  reference_code: string;
  previous_issue_status: string;
  new_issue_status: string;
}
