"""Strict Pydantic v2 schemas for Module 17 — AI Visual Civic Issue Detection.

Privacy & Safety Guarantees:
- Uses `ConfigDict(extra="forbid")` to reject unexpected or injected fields.
- Reuses canonical `RecommendedCategoryOut` and `RecommendedAssetClassOut` from
  `app.schemas.complaint_analyzer` (strictly 8 categories, 9 asset-class hints).
- Never exposes raw image bytes, base64 payloads, EXIF values, GPS coordinates,
  reporter identifiers, storage paths, API keys, department names, or complaint IDs.
- Model confidence is explicitly documented as an advisory estimate only — not a
  calibrated probability.
"""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.complaint_analyzer import (
    AnalyzerLanguage,
    AnalyzerSourceMode,
    RecommendedAssetClassOut,
    RecommendedCategoryOut,
)

ImageQualityStatus = Literal["good", "caution", "poor", "unavailable"]
BlurAdvisory = Literal["clear", "possibly_blurry", "unavailable"]
BrightnessAdvisory = Literal[
    "balanced",
    "possibly_underexposed",
    "possibly_overexposed",
    "unavailable",
]


class ImageQualityOut(BaseModel):
    """Deterministic OpenCV image-quality signals (never exposes EXIF/GPS or raw bytes)."""

    model_config = ConfigDict(extra="forbid")

    status: ImageQualityStatus
    blur_advisory: BlurAdvisory
    brightness_advisory: BrightnessAdvisory
    low_contrast_detected: Optional[bool] = None
    blank_image_suspected: Optional[bool] = None
    width_px: int = Field(..., ge=1)
    height_px: int = Field(..., ge=1)
    warnings: list[str] = Field(default_factory=list)


class VisualAnalysisResponse(BaseModel):
    """Advisory, strictly read-only response for civic photograph analysis."""

    model_config = ConfigDict(extra="forbid")

    visual_summary: str
    is_civic_issue_detected: bool
    detected_issue_label: Optional[str] = None
    recommended_category: Optional[RecommendedCategoryOut] = None
    recommended_asset_class: Optional[RecommendedAssetClassOut] = None
    visual_observations: list[str] = Field(default_factory=list)
    severity_observations: str
    suggested_safety_hazard_flag: bool = False
    confidence: Optional[float] = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="Advisory model estimate (0.0–1.0), not a calibrated probability.",
    )
    image_quality: ImageQualityOut
    missing_information: list[str] = Field(default_factory=list)
    manual_review_recommended: bool
    manual_review_reason: Optional[str] = None
    language: AnalyzerLanguage
    is_advisory: Literal[True] = True
    read_only: Literal[True] = True
    source_mode: AnalyzerSourceMode
    fallback_reason: Optional[str] = None
    model: Optional[str] = None
    disclaimer: str
