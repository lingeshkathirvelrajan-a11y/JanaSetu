"""Strict Pydantic v2 schemas for Module 16 — AI Complaint Analyzer.

Design Guarantees:
- Uses `ConfigDict(extra="forbid")` to reject unexpected or injected fields.
- Reuses existing `AssetClassHint` and `CandidateDuplicateOut` types from
  `app.schemas.issue` — never invents nonexistent subcategory fields.
- Validates latitude and longitude as a paired WGS-84 coordinate.
- Never sends private `address_text` or exact GPS coordinates to Gemini.
"""

from __future__ import annotations

from typing import Literal, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.issue import AssetClassHint, CandidateDuplicateOut

AnalyzerLanguage = Literal["en", "ta"]
AnalyzerSourceMode = Literal["llm", "rule_based_fallback"]
RoutingPreviewStatus = Literal["exact_asset", "wildcard_region", "manual_triage", "not_evaluated"]
MissingInfoField = Literal[
    "exact_location",
    "nearby_landmark",
    "issue_duration",
    "damage_extent",
    "recurring_nature",
    "evidence_photo",
]

MAX_TITLE_CHARS = 160
MIN_DESCRIPTION_CHARS = 15
MAX_DESCRIPTION_CHARS = 3000
MAX_ADDRESS_CHARS = 255
MAX_LANDMARK_CHARS = 160


class ComplaintAnalysisRequest(BaseModel):
    """Read-only pre-submission request payload for AI Complaint Analysis."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: Optional[str] = Field(default=None, max_length=MAX_TITLE_CHARS)
    description: str = Field(..., min_length=MIN_DESCRIPTION_CHARS, max_length=MAX_DESCRIPTION_CHARS)
    language: AnalyzerLanguage = "en"
    region_id: Optional[UUID] = None
    latitude: Optional[float] = Field(default=None, ge=-90.0, le=90.0)
    longitude: Optional[float] = Field(default=None, ge=-180.0, le=180.0)
    landmark_text: Optional[str] = Field(default=None, max_length=MAX_LANDMARK_CHARS)
    address_text: Optional[str] = Field(default=None, max_length=MAX_ADDRESS_CHARS)
    has_photo: bool = False
    selected_category_id: Optional[UUID] = None
    selected_asset_class_hint: AssetClassHint = "unknown"
    selected_safety_hazard_flag: bool = False

    @field_validator("description")
    @classmethod
    def validate_description_non_blank(cls, value: str) -> str:
        cleaned = value.replace("\x00", "").strip()
        if len(cleaned) < MIN_DESCRIPTION_CHARS:
            raise ValueError(
                f"Description must contain at least {MIN_DESCRIPTION_CHARS} non-whitespace characters."
            )
        return cleaned

    @model_validator(mode="after")
    def validate_coordinate_pair(self) -> "ComplaintAnalysisRequest":
        has_lat = self.latitude is not None
        has_lng = self.longitude is not None
        if has_lat != has_lng:
            raise ValueError("Both latitude and longitude must be provided together.")
        return self


class RecommendedCategoryOut(BaseModel):
    """Database-backed canonical category recommendation (never model-invented IDs)."""

    category_id: UUID
    category_code: str
    category_name: str
    category_name_ta: Optional[str] = None
    base_severity: int = Field(..., ge=1, le=4)
    confidence: float = Field(..., ge=0.0, le=1.0)
    reason: str


class RecommendedAssetClassOut(BaseModel):
    """Canonical `asset_class_hint` routing recommendation (not a subcategory table)."""

    asset_class_hint: AssetClassHint
    confidence: float = Field(..., ge=0.0, le=1.0)
    reason: str
    is_routing_hint: bool = True


class SeverityAssessmentOut(BaseModel):
    """Advisory safety-hazard recommendation paired with DB category `base_severity`."""

    suggested_safety_hazard_flag: bool
    base_severity: int = Field(..., ge=1, le=4)
    reason: str


class PriorityRecommendationOut(BaseModel):
    """Deterministic `priority_service.compute_priority()` v2 calculation result."""

    formula_version: str
    priority_level: Literal["low", "medium", "high", "critical"]
    priority_score: float = Field(..., ge=0.0, le=100.0)
    breakdown: dict
    reason: str


class DepartmentRecommendationOut(BaseModel):
    """Deterministic `routing_service.resolve_department()` output (zero internal notes)."""

    evaluated: bool
    match_type: RoutingPreviewStatus
    department_id: Optional[UUID] = None
    department_name: Optional[str] = None
    matched_region_id: Optional[UUID] = None
    matched_region_name: Optional[str] = None
    routing_rule_id: Optional[UUID] = None
    routing_explanation: str
    note: Optional[str] = None


class MissingInfoItemOut(BaseModel):
    """Helpful optional detail that may improve complaint quality and triage."""

    field: MissingInfoField
    label: str
    prompt: str
    is_optional: bool = True


class DuplicateWarningOut(BaseModel):
    """Privacy-safe read-only duplicate preview from `duplicate_service`."""

    evaluated: bool
    duplicate_count: int = 0
    related_count: int = 0
    candidates: list[CandidateDuplicateOut] = Field(default_factory=list)
    note: str


class ComplaintAnalysisResponse(BaseModel):
    """Complete advisory, read-only response for pre-submission complaint analysis."""

    summary: str
    recommended_category: RecommendedCategoryOut
    recommended_asset_class: RecommendedAssetClassOut
    severity_assessment: SeverityAssessmentOut
    priority_recommendation: PriorityRecommendationOut
    department_recommendation: DepartmentRecommendationOut
    missing_information: list[MissingInfoItemOut] = Field(default_factory=list)
    duplicate_warning: DuplicateWarningOut
    language: AnalyzerLanguage
    is_advisory: bool = True
    read_only: bool = True
    source_mode: AnalyzerSourceMode
    fallback_reason: Optional[str] = None
    model: Optional[str] = None
    disclaimer: str
