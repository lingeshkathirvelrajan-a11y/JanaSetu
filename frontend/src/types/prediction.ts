/**
 * Strict TypeScript mirrors of `backend/app/schemas/prediction.py`
 * (Module 18 — AI Civic Prediction & Hotspot Intelligence).
 *
 * Read-only, advisory, zero-PII, and zero-coordinate types.
 */

export const METHODOLOGY_VERSION = 'civic_prediction_v1' as const;

export type DataSufficiencyStatus = 'sufficient_data' | 'insufficient_data';
export type ConfidenceTier = 'low' | 'medium' | 'high' | 'insufficient';
export type RiskLevel = 'low' | 'medium' | 'high' | 'elevated' | 'insufficient';
export type PriorityCue = 'low' | 'medium' | 'high' | 'critical';
export type RecommendationCategory =
  | 'hotspot_monitoring'
  | 'category_surge'
  | 'asset_preventive_maintenance'
  | 'backlog_intervention'
  | 'data_collection';
export type PredictionLanguage = 'en' | 'ta';
export type PredictionSourceMode = 'llm' | 'rule_based_fallback';

export interface DataSufficiencyOut {
  status: DataSufficiencyStatus;
  total_issues: number;
  active_weeks: number;
  historical_span_days: number;
  min_issues_required: number;
  min_active_weeks_required: number;
  seasonal_analysis_available: boolean;
  seasonal_min_days_required: number;
  reason: string;
}

export interface WeeklyTrendBucketOut {
  week_label: string;
  window_start: string;
  window_end: string;
  issue_count: number;
  open_count: number;
  resolved_or_closed_count: number;
  safety_hazard_count: number;
}

export interface ForecastRangeOut {
  low: number;
  mid: number;
  high: number;
}

export interface VolumeProjectionOut {
  forecast_days: number;
  weekly_velocity_recent: number;
  weekly_velocity_previous: number;
  velocity_change_pct: number | null;
  moving_average_weekly: number | null;
  linear_slope_per_week: number | null;
  projected_next_period: ForecastRangeOut | null;
  confidence_tier: ConfidenceTier;
  method_note: string;
}

export interface RiskFactorOut {
  factor_key: string;
  label: string;
  raw_value: number;
  normalized_value: number;
  weight: number;
  contribution: number;
  explanation: string;
}

export interface HotspotRiskOut {
  region_id: string;
  region_code: string;
  region_name: string;
  category_code: string;
  category_name: string;
  risk_score: number;
  risk_level: RiskLevel;
  classification: 'statistical_heuristic';
  observed_issues: number;
  unresolved_issues: number;
  safety_hazard_issues: number;
  disputed_or_reopened_issues: number;
  recurring_cluster_count: number;
  factors: RiskFactorOut[];
}

export interface CategoryRiskOut {
  category_code: string;
  category_name: string;
  observed_issues: number;
  recent_velocity_per_week: number;
  previous_velocity_per_week: number;
  velocity_change_pct: number | null;
  unresolved_issues: number;
  safety_hazard_ratio: number | null;
  risk_score: number;
  risk_level: RiskLevel;
  factors: RiskFactorOut[];
}

export interface AssetRiskOut {
  asset_id: string;
  asset_code: string;
  asset_type: string;
  name_en: string;
  region_name: string;
  condition_status: string;
  is_simulated: boolean;
  watch_score: number;
  risk_level: RiskLevel;
  recurring_issue_count: number;
  unresolved_issue_count: number;
  disputed_or_reopened_count: number;
  factors: RiskFactorOut[];
}

export interface PreventivePriorityOut {
  priority_id: string;
  priority_level: PriorityCue;
  recommendation_category: RecommendationCategory;
  reference_label: string;
  related_risk_score: number | null;
  title: string;
  explanation: string;
  supporting_indicators: string[];
  suggested_action: string;
}

export interface PredictionOverviewOut {
  window_days: number;
  forecast_days: number;
  is_advisory: true;
  read_only: true;
  methodology_version: typeof METHODOLOGY_VERSION;
  data_sufficiency: DataSufficiencyOut;
  is_platform_admin_redacted: boolean;
  weekly_trends: WeeklyTrendBucketOut[];
  volume_projection: VolumeProjectionOut;
  hotspot_risks: HotspotRiskOut[];
  category_risks: CategoryRiskOut[];
  asset_watchlist: AssetRiskOut[];
  preventive_priorities: PreventivePriorityOut[];
  heuristic_weights_documented: Record<string, number>;
  is_simulated_data_notice: string;
  correlation_notice: string;
  disclaimer: string;
}

export interface PredictionNarrativeOut {
  is_advisory: true;
  read_only: true;
  methodology_version: typeof METHODOLOGY_VERSION;
  data_sufficiency: DataSufficiencyOut;
  language: PredictionLanguage;
  summary: string;
  key_observations: string[];
  recommended_focus: string[];
  source_mode: PredictionSourceMode;
  fallback_reason: string | null;
  model: string | null;
  is_simulated_data_notice: string;
  correlation_notice: string;
  disclaimer: string;
}

export interface PredictionOverviewParams {
  window_days?: number;
  forecast_days?: number;
}

export interface PredictionExplainRequest {
  language: PredictionLanguage;
  window_days: number;
  forecast_days: number;
}
