"""Strict Pydantic v2 schemas for Module 18 — AI Civic Prediction & Hotspot Intelligence.

Honesty, Advisory & Privacy Guarantees:
- Every model uses `ConfigDict(extra="forbid")` to reject unexpected or injected fields.
- Distinguishes observed historical facts, statistical volume projections, and
  transparent 0–100 heuristic risk scores (`civic_prediction_v1`).
- Insufficient data returns explicit `data_sufficiency.status = "insufficient_data"`
  with `null` forecast projections — never fabricated values.
- Never exposes citizen PII, `reporter_id`, issue descriptions, `address_text`,
  exact GPS coordinates, or attachment contents.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

METHODOLOGY_VERSION = "civic_prediction_v1"

DataSufficiencyStatus = Literal["sufficient_data", "insufficient_data"]
ConfidenceTier = Literal["low", "medium", "high", "insufficient"]
RiskLevel = Literal["low", "medium", "high", "elevated", "insufficient"]
PriorityCue = Literal["low", "medium", "high", "critical"]
RecommendationCategory = Literal[
    "hotspot_monitoring",
    "category_surge",
    "asset_preventive_maintenance",
    "backlog_intervention",
    "data_collection",
]
PredictionLanguage = Literal["en", "ta"]
PredictionSourceMode = Literal["llm", "rule_based_fallback"]


class DataSufficiencyOut(BaseModel):
    """Explicit sample-size and historical-span assessment."""

    model_config = ConfigDict(extra="forbid")

    status: DataSufficiencyStatus
    total_issues: int = Field(..., ge=0)
    active_weeks: int = Field(..., ge=0)
    historical_span_days: float = Field(..., ge=0.0)
    min_issues_required: int = Field(..., ge=1)
    min_active_weeks_required: int = Field(..., ge=1)
    seasonal_analysis_available: bool
    seasonal_min_days_required: int = Field(..., ge=1)
    reason: str


class WeeklyTrendBucketOut(BaseModel):
    """Observed UTC 7-day aggregate bucket (zero PII)."""

    model_config = ConfigDict(extra="forbid")

    week_label: str
    window_start: datetime
    window_end: datetime
    issue_count: int = Field(..., ge=0)
    open_count: int = Field(..., ge=0)
    resolved_or_closed_count: int = Field(..., ge=0)
    safety_hazard_count: int = Field(..., ge=0)


class ForecastRangeOut(BaseModel):
    """Conservative advisory projected volume band (never a guaranteed outcome)."""

    model_config = ConfigDict(extra="forbid")

    low: float = Field(..., ge=0.0)
    mid: float = Field(..., ge=0.0)
    high: float = Field(..., ge=0.0)


class VolumeProjectionOut(BaseModel):
    """Short-horizon statistical volume projection (null when data is insufficient)."""

    model_config = ConfigDict(extra="forbid")

    forecast_days: int = Field(..., ge=1, le=90)
    weekly_velocity_recent: float = Field(..., ge=0.0)
    weekly_velocity_previous: float = Field(..., ge=0.0)
    velocity_change_pct: Optional[float] = None
    moving_average_weekly: Optional[float] = Field(default=None, ge=0.0)
    linear_slope_per_week: Optional[float] = None
    projected_next_period: Optional[ForecastRangeOut] = None
    confidence_tier: ConfidenceTier
    method_note: str


class RiskFactorOut(BaseModel):
    """Explainable factor contribution inside a heuristic 0–100 score."""

    model_config = ConfigDict(extra="forbid")

    factor_key: str
    label: str
    raw_value: float
    normalized_value: float = Field(..., ge=0.0, le=1.0)
    weight: float = Field(..., ge=0.0, le=1.0)
    contribution: float = Field(..., ge=0.0, le=100.0)
    explanation: str


class HotspotRiskOut(BaseModel):
    """Scoped regional/category statistical heuristic hotspot risk score (0–100)."""

    model_config = ConfigDict(extra="forbid")

    region_id: UUID
    region_code: str
    region_name: str
    category_code: str
    category_name: str
    risk_score: float = Field(..., ge=0.0, le=100.0)
    risk_level: RiskLevel
    classification: Literal["statistical_heuristic"] = "statistical_heuristic"
    observed_issues: int = Field(..., ge=0)
    unresolved_issues: int = Field(..., ge=0)
    safety_hazard_issues: int = Field(..., ge=0)
    disputed_or_reopened_issues: int = Field(..., ge=0)
    recurring_cluster_count: int = Field(..., ge=0)
    factors: list[RiskFactorOut] = Field(default_factory=list)


class CategoryRiskOut(BaseModel):
    """Category-level velocity, backlog, safety ratio, and heuristic risk score."""

    model_config = ConfigDict(extra="forbid")

    category_code: str
    category_name: str
    observed_issues: int = Field(..., ge=0)
    recent_velocity_per_week: float = Field(..., ge=0.0)
    previous_velocity_per_week: float = Field(..., ge=0.0)
    velocity_change_pct: Optional[float] = None
    unresolved_issues: int = Field(..., ge=0)
    safety_hazard_ratio: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    risk_score: float = Field(..., ge=0.0, le=100.0)
    risk_level: RiskLevel
    factors: list[RiskFactorOut] = Field(default_factory=list)


class AssetRiskOut(BaseModel):
    """Infrastructure asset advisory watch score (never exposes exact coordinates)."""

    model_config = ConfigDict(extra="forbid")

    asset_id: UUID
    asset_code: str
    asset_type: str
    name_en: str
    region_name: str
    condition_status: str
    is_simulated: bool
    watch_score: float = Field(..., ge=0.0, le=100.0)
    risk_level: RiskLevel
    recurring_issue_count: int = Field(..., ge=0)
    unresolved_issue_count: int = Field(..., ge=0)
    disputed_or_reopened_count: int = Field(..., ge=0)
    factors: list[RiskFactorOut] = Field(default_factory=list)


class PreventivePriorityOut(BaseModel):
    """Ranked deterministic advisory preventive-maintenance recommendation."""

    model_config = ConfigDict(extra="forbid")

    priority_id: str
    priority_level: PriorityCue
    recommendation_category: RecommendationCategory
    reference_label: str
    related_risk_score: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    title: str
    explanation: str
    supporting_indicators: list[str] = Field(default_factory=list)
    suggested_action: str


class PredictionOverviewOut(BaseModel):
    """Top-level read-only advisory civic prediction & hotspot intelligence output."""

    model_config = ConfigDict(extra="forbid")

    window_days: int = Field(..., ge=7, le=365)
    forecast_days: int = Field(..., ge=7, le=90)
    is_advisory: Literal[True] = True
    read_only: Literal[True] = True
    methodology_version: Literal["civic_prediction_v1"] = METHODOLOGY_VERSION
    data_sufficiency: DataSufficiencyOut
    is_platform_admin_redacted: bool
    weekly_trends: list[WeeklyTrendBucketOut] = Field(default_factory=list)
    volume_projection: VolumeProjectionOut
    hotspot_risks: list[HotspotRiskOut] = Field(default_factory=list)
    category_risks: list[CategoryRiskOut] = Field(default_factory=list)
    asset_watchlist: list[AssetRiskOut] = Field(default_factory=list)
    preventive_priorities: list[PreventivePriorityOut] = Field(default_factory=list)
    heuristic_weights_documented: dict[str, float]
    is_simulated_data_notice: str
    correlation_notice: str
    disclaimer: str


class PredictionNarrativeOut(BaseModel):
    """Optional bilingual AI/fallback narrative explaining pre-computed aggregates."""

    model_config = ConfigDict(extra="forbid")

    is_advisory: Literal[True] = True
    read_only: Literal[True] = True
    methodology_version: Literal["civic_prediction_v1"] = METHODOLOGY_VERSION
    data_sufficiency: DataSufficiencyOut
    language: PredictionLanguage
    summary: str
    key_observations: list[str] = Field(default_factory=list)
    recommended_focus: list[str] = Field(default_factory=list)
    source_mode: PredictionSourceMode
    fallback_reason: Optional[str] = None
    model: Optional[str] = None
    is_simulated_data_notice: str
    correlation_notice: str
    disclaimer: str
