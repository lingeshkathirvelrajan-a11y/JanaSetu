import type { AssetClassHint, PriorityBreakdown } from './issue';

export type AnalyzerLanguage = 'en' | 'ta';
export type AnalyzerSourceMode = 'llm' | 'rule_based_fallback';
export type RoutingPreviewStatus =
  | 'exact_asset'
  | 'wildcard_region'
  | 'manual_triage'
  | 'not_evaluated';
export type MissingInfoField =
  | 'exact_location'
  | 'nearby_landmark'
  | 'issue_duration'
  | 'damage_extent'
  | 'recurring_nature'
  | 'evidence_photo';

export interface ComplaintAnalysisRequest {
  title?: string | null;
  description: string;
  language: AnalyzerLanguage;
  region_id?: string | null;
  latitude?: number | null;
  longitude?: number | null;
  landmark_text?: string | null;
  address_text?: string | null;
  has_photo: boolean;
  selected_category_id?: string | null;
  selected_asset_class_hint: AssetClassHint;
  selected_safety_hazard_flag: boolean;
}

export interface RecommendedCategory {
  category_id: string;
  category_code: string;
  category_name: string;
  category_name_ta: string | null;
  base_severity: number;
  confidence: number;
  reason: string;
}

export interface RecommendedAssetClass {
  asset_class_hint: AssetClassHint;
  confidence: number;
  reason: string;
  is_routing_hint: boolean;
}

export interface SeverityAssessment {
  suggested_safety_hazard_flag: boolean;
  base_severity: number;
  reason: string;
}

export interface PriorityRecommendation {
  formula_version: string;
  priority_level: 'low' | 'medium' | 'high' | 'critical';
  priority_score: number;
  breakdown: PriorityBreakdown;
  reason: string;
}

export interface DepartmentRecommendation {
  evaluated: boolean;
  match_type: RoutingPreviewStatus;
  department_id: string | null;
  department_name: string | null;
  matched_region_id: string | null;
  matched_region_name: string | null;
  routing_rule_id: string | null;
  routing_explanation: string;
  note: string | null;
}

export interface MissingInformation {
  field: MissingInfoField;
  label: string;
  prompt: string;
  is_optional: boolean;
}

export interface DuplicateCandidateSummary {
  issue_id: string;
  reference_code: string;
  title: string;
  status: string;
  category_code: string;
  category_name: string;
  public_lat: number;
  public_lng: number;
  distance_meters: number;
  similarity_score: number;
  relation_type: 'duplicate_of' | 'related_to';
  submitted_at: string;
}

export interface DuplicateWarning {
  evaluated: boolean;
  duplicate_count: number;
  related_count: number;
  candidates: DuplicateCandidateSummary[];
  note: string;
}

export interface ComplaintAnalysisResponse {
  summary: string;
  recommended_category: RecommendedCategory;
  recommended_asset_class: RecommendedAssetClass;
  severity_assessment: SeverityAssessment;
  priority_recommendation: PriorityRecommendation;
  department_recommendation: DepartmentRecommendation;
  missing_information: MissingInformation[];
  duplicate_warning: DuplicateWarning;
  language: AnalyzerLanguage;
  is_advisory: boolean;
  read_only: boolean;
  source_mode: AnalyzerSourceMode;
  fallback_reason: string | null;
  model: string | null;
  disclaimer: string;
}
