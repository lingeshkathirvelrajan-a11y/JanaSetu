import type {
  AnalyzerLanguage,
  AnalyzerSourceMode,
  RecommendedAssetClass,
  RecommendedCategory,
} from './complaintAnalyzer';

export type ImageQualityStatus = 'good' | 'caution' | 'poor' | 'unavailable';
export type BlurAdvisory = 'clear' | 'possibly_blurry' | 'unavailable';
export type BrightnessAdvisory =
  | 'balanced'
  | 'possibly_underexposed'
  | 'possibly_overexposed'
  | 'unavailable';

export interface ImageQuality {
  status: ImageQualityStatus;
  blur_advisory: BlurAdvisory;
  brightness_advisory: BrightnessAdvisory;
  low_contrast_detected: boolean | null;
  blank_image_suspected: boolean | null;
  width_px: number;
  height_px: number;
  warnings: string[];
}

export interface VisualAnalysisRequest {
  file: File;
  language: AnalyzerLanguage;
  contextNote?: string | null;
}

export interface VisualAnalysisResponse {
  visual_summary: string;
  is_civic_issue_detected: boolean;
  detected_issue_label: string | null;
  recommended_category: RecommendedCategory | null;
  recommended_asset_class: RecommendedAssetClass | null;
  visual_observations: string[];
  severity_observations: string;
  suggested_safety_hazard_flag: boolean;
  confidence: number | null;
  image_quality: ImageQuality;
  missing_information: string[];
  manual_review_recommended: boolean;
  manual_review_reason: string | null;
  language: AnalyzerLanguage;
  is_advisory: true;
  read_only: true;
  source_mode: AnalyzerSourceMode;
  fallback_reason: string | null;
  model: string | null;
  disclaimer: string;
}
