"""Strict zero-PII Pydantic response schemas for Public Transparency APIs (Day 11 Task 1).

Privacy Guarantee:
- No email, phone, user_id, reporter_id, assigned_operator_id, verifier_id, full_name,
  exact latitude/longitude, address_text, description, title, internal_note, is_internal,
  storage_path, storage_bucket, or signed_url fields exist on any Public* schema.
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel


class PublicCategoryStatOut(BaseModel):
    category_code: str
    category_name: str
    count: int


class PublicStatsOut(BaseModel):
    total_issues: int
    open_issues: int
    in_progress_issues: int
    pending_verification_issues: int
    resolved_issues: int
    closed_issues: int
    by_status: dict[str, int]
    by_priority: dict[str, int]
    by_category: list[PublicCategoryStatOut]
    data_notice: str


class PublicMapPointOut(BaseModel):
    """Privacy-safe map pin using rounded (~110 m grid) coordinates only."""

    id: UUID
    reference_code: str
    category_code: str
    category_name: str
    region_code: str
    region_name: str
    department_name: Optional[str] = None
    status: str
    priority_level: str
    public_lat: float
    public_lng: float
    submitted_at: datetime
    resolved_at: Optional[datetime] = None
    is_demo_data: bool


class PublicMapListOut(BaseModel):
    items: list[PublicMapPointOut]
    total: int
    data_notice: str


class PublicCommunityFeedbackSummaryOut(BaseModel):
    """Anonymised aggregate community feedback only (no user IDs or comments)."""

    total_count: int
    average_rating: Optional[float] = None
    satisfied_count: int
    dissatisfied_count: int


class PublicIssueSummaryOut(BaseModel):
    id: UUID
    reference_code: str
    category_code: str
    category_name: str
    region_code: str
    region_name: str
    department_code: Optional[str] = None
    department_name: Optional[str] = None
    status: str
    priority_level: str
    safety_hazard_flag: bool
    public_lat: float
    public_lng: float
    submitted_at: datetime
    resolved_at: Optional[datetime] = None
    closed_at: Optional[datetime] = None
    verification_outcome: Optional[str] = None
    community_feedback: PublicCommunityFeedbackSummaryOut
    is_demo_data: bool


class PublicIssueListOut(BaseModel):
    items: list[PublicIssueSummaryOut]
    total: int
    limit: int
    offset: int
    data_notice: str


class PublicTimelineEntryOut(BaseModel):
    """Status transition timestamps only — omits staff identifiers and notes."""

    from_status: Optional[str] = None
    to_status: str
    created_at: datetime


class PublicIssueDetailOut(PublicIssueSummaryOut):
    public_timeline: list[PublicTimelineEntryOut]
    data_notice: str


class PublicDepartmentActivityOut(BaseModel):
    department_code: str
    department_name: str
    government_level_name: str
    region_name: str
    total_issues: int
    open_issues: int
    resolved_or_closed_issues: int
    avg_resolution_hours: Optional[float] = None
    sla_target_hours: int
    is_simulated: bool


class PublicDepartmentActivityListOut(BaseModel):
    items: list[PublicDepartmentActivityOut]
    total: int
    data_notice: str
