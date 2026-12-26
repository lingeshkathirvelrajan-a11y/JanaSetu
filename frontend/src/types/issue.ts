export type LocationSource = 'map_pin' | 'browser_gps' | 'manual';

export type AssetClassHint =
  | 'local_road'
  | 'state_highway'
  | 'national_highway'
  | 'storm_drain'
  | 'water_pipeline'
  | 'streetlight_zone'
  | 'waste_point'
  | 'public_facility'
  | 'unknown';

export const ASSET_CLASS_OPTIONS: Array<{ value: AssetClassHint; label: string; hint: string }> = [
  { value: 'unknown', label: 'Not sure / Let system route', hint: 'Uses category and region default rules' },
  { value: 'local_road', label: 'Local Street / Municipal Road', hint: 'Interior residential or ward street' },
  { value: 'state_highway', label: 'State Highway Corridor', hint: 'State-maintained arterial road' },
  { value: 'national_highway', label: 'National Highway Corridor', hint: 'National highway or bypass stretch' },
  { value: 'storm_drain', label: 'Stormwater Drain / Sewage', hint: 'Roadside drain or sewage line' },
  { value: 'water_pipeline', label: 'Water Supply Pipeline', hint: 'Drinking water feeder or distribution pipe' },
  { value: 'streetlight_zone', label: 'Streetlight / Electrical Pole', hint: 'Public streetlamp or lighting zone' },
  { value: 'waste_point', label: 'Waste Collection Point', hint: 'Bin, dump spot, or collection route' },
  { value: 'public_facility', label: 'Public Facility / Park', hint: 'Bus shelter, park, public toilet, or hall' },
];

export interface IssueCreatePayload {
  title: string;
  description: string;
  category_id: string;
  region_id: string;
  latitude: number;
  longitude: number;
  address_text: string | null;
  landmark_text: string | null;
  ward_label: string | null;
  location_source: LocationSource;
  asset_class_hint: AssetClassHint | null;
  safety_hazard_flag: boolean;
}

export interface IssueLocationResponse {
  latitude: number;
  longitude: number;
  public_lat: number;
  public_lng: number;
  address_text: string | null;
  landmark_text: string | null;
  ward_label: string | null;
  location_source: string;
}

export interface PriorityBreakdown {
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
  [key: string]: unknown;
}

export interface CitizenIssueResponse {
  id: string;
  reference_code: string;
  title: string;
  description: string;
  status: string;
  priority_level: string;
  priority_score: number;
  priority_breakdown: PriorityBreakdown;
  safety_hazard_flag: boolean;
  category_id: string;
  category_code: string;
  category_name: string;
  region_id: string;
  region_name: string;
  department_id: string | null;
  department_name: string | null;
  asset_class_hint: string | null;
  routing_explanation: string | null;
  is_demo_data: boolean;
  location: IssueLocationResponse;
  submitted_at: string;
  created_at: string;
}

export interface CitizenIssueListResponse {
  items: CitizenIssueResponse[];
  total: number;
  limit: number;
  offset: number;
}

export interface IssueAttachmentResponse {
  id: string;
  issue_id: string;
  storage_bucket: string;
  storage_path: string;
  mime_type: string;
  file_size_bytes: number;
  sha256_hash: string;
  width_px: number | null;
  height_px: number | null;
  exif_metadata: Record<string, unknown> | null;
  quality_signals: Record<string, unknown> | null;
  is_public_permitted: boolean;
  created_at: string;
}

export interface TimelineEntry {
  id: string;
  from_status: string | null;
  to_status: string;
  public_note: string | null;
  created_at: string;
}

export interface IssueTimelineResponse {
  issue_id: string;
  items: TimelineEntry[];
}

export interface CitizenAttachmentSummary {
  id: string;
  issue_id: string;
  mime_type: string;
  file_size_bytes: number;
  sha256_hash: string;
  width_px: number | null;
  height_px: number | null;
  exif_available: boolean;
  exif_metadata: Record<string, unknown> | null;
  is_public_permitted: boolean;
  created_at: string;
}

export interface CitizenAttachmentListResponse {
  issue_id: string;
  items: CitizenAttachmentSummary[];
}

export interface AttachmentSignedUrlResponse {
  attachment_id: string;
  issue_id: string;
  signed_url: string;
  expires_in_seconds: number;
  mime_type: string;
}

export interface IssueMessage {
  id: string;
  issue_id: string;
  sender_role_label: string;
  message_text: string;
  is_own_message: boolean;
  created_at: string;
}

export interface IssueMessageListResponse {
  issue_id: string;
  items: IssueMessage[];
}

// ---------------------------------------------------------------------------
// Day 10 Task 3: Citizen Feedback & Dispute Management
// ---------------------------------------------------------------------------

export type DisputeReasonCode =
  | 'not_fixed'
  | 'partial_fix'
  | 'wrong_location'
  | 'poor_quality'
  | 'unclear_evidence'
  | 'other';

export const DISPUTE_REASON_OPTIONS: Array<{ value: DisputeReasonCode; label: string }> = [
  { value: 'not_fixed', label: 'Issue not fixed' },
  { value: 'partial_fix', label: 'Only partially fixed' },
  { value: 'wrong_location', label: 'Wrong location addressed' },
  { value: 'poor_quality', label: 'Poor repair quality' },
  { value: 'unclear_evidence', label: 'Unclear or insufficient evidence' },
  { value: 'other', label: 'Other reason' },
];

export interface CitizenFeedback {
  id: string;
  issue_id: string;
  feedback_type: string;
  rating: number | null;
  is_satisfied: boolean | null;
  comment: string | null;
  created_at: string;
}

export interface FeedbackCreatePayload {
  rating?: number | null;
  is_satisfied?: boolean | null;
  comment?: string | null;
  confirm_closure?: boolean;
}

export interface FeedbackCreateResponse {
  feedback: CitizenFeedback;
  issue_id: string;
  reference_code: string;
  previous_issue_status: string;
  new_issue_status: string;
  status_changed: boolean;
}

export interface CitizenFeedbackListResponse {
  issue_id: string;
  items: CitizenFeedback[];
}

export interface CitizenDispute {
  id: string;
  issue_id: string;
  reason_code: DisputeReasonCode | string;
  description: string;
  status: string;
  resolution_note: string | null;
  created_at: string;
  resolved_at: string | null;
}

export interface DisputeCreatePayload {
  reason_code: DisputeReasonCode;
  description: string;
}

export interface DisputeCreateResponse {
  dispute: CitizenDispute;
  issue_id: string;
  reference_code: string;
  previous_issue_status: string;
  new_issue_status: string;
}

export interface CitizenDisputeListResponse {
  issue_id: string;
  items: CitizenDispute[];
}
