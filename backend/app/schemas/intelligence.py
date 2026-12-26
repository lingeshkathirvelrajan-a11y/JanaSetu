"""Strict Pydantic response schemas for Day 12 Task 3 Civic Intelligence APIs.

Honesty & Privacy Guarantees:
- All metrics are deterministic SQL/Python aggregations over existing database records.
- Zero AI/ML forecasting or predictive geographic risk scoring (`FR-INT-06` deferred).
- Zero citizen PII, issue descriptions, residential addresses, or exact coordinates.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional
from uuid import UUID

from pydantic import BaseModel


class IntelligenceTrendBucketOut(BaseModel):
    label: str
    window_start: datetime
    window_end: datetime
    issue_count: int


class IntelligenceBreakdownOut(BaseModel):
    id: Optional[UUID] = None
    code: str
    name: str
    total_issues: int
    open_issues: int
    resolved_or_closed_issues: int


class IntelligenceSummaryOut(BaseModel):
    total_issues: int
    open_issues: int
    in_progress_issues: int
    pending_verification_issues: int
    resolved_issues: int
    closed_issues: int
    avg_resolution_hours: Optional[float] = None
    avg_backlog_age_hours: Optional[float] = None
    dispute_rate: Optional[float] = None
    disputed_issue_count: int
    dispute_eligible_issue_count: int
    reopen_rate: Optional[float] = None
    reopened_issue_count: int
    ever_resolved_issue_count: int
    trend_buckets: list[IntelligenceTrendBucketOut]
    department_breakdown: list[IntelligenceBreakdownOut]
    region_breakdown: list[IntelligenceBreakdownOut]
    is_platform_admin_redacted: bool
    metric_definitions: dict[str, str]
    data_notice: str


class RecurringClusterOut(BaseModel):
    grouping_type: Literal["asset", "public_grid_cell"]
    group_key: str
    asset_id: Optional[UUID] = None
    asset_label: Optional[str] = None
    public_lat: Optional[float] = None
    public_lng: Optional[float] = None
    category_code: str
    category_name: str
    region_name: Optional[str] = None
    distinct_issue_count: int
    analysis_window_days: int
    threshold: int
    earliest_submitted_at: datetime
    latest_submitted_at: datetime
    rule_explanation: str


class PreventiveRecommendationOut(BaseModel):
    recommendation_id: str
    reference_type: Literal["asset", "public_grid_cell", "region"]
    reference_id: str
    reference_label: str
    recommendation_type: str
    triggering_count: int
    threshold: float
    analysis_window_days: int
    reason: str
    suggested_action: str
    is_rule_based: bool
    data_notice: str


class RecurringIntelligenceOut(BaseModel):
    analysis_window_days: int
    threshold: int
    clusters: list[RecurringClusterOut]
    recommendations: list[PreventiveRecommendationOut]
    total_clusters: int
    data_notice: str


class HotspotItemOut(BaseModel):
    region_id: UUID
    region_code: str
    region_name: str
    category_code: str
    category_name: str
    status_counts: dict[str, int]
    total_count: int
    period_days: int


class HotspotSummaryOut(BaseModel):
    period_days: int
    classification: str
    is_predictive_risk_score: bool
    items: list[HotspotItemOut]
    total_groups: int
    data_notice: str


class AssetIntelligenceOut(BaseModel):
    id: UUID
    asset_code: str
    asset_type: str
    name_en: str
    name_ta: Optional[str] = None
    region_id: UUID
    region_name: str
    department_id: Optional[UUID] = None
    department_name: Optional[str] = None
    condition_status: str
    is_simulated: bool
    public_issue_count: int
    recurring_issue_count: int


class AssetIntelligenceListOut(BaseModel):
    items: list[AssetIntelligenceOut]
    total: int
    analysis_window_days: int
    recurring_threshold: int
    data_notice: str
