"""Pydantic schemas for Government Operations Portal APIs (Day 8 Task 2)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

IssueStatus = Literal[
    "submitted",
    "under_review",
    "assigned",
    "in_progress",
    "pending_verification",
    "resolved",
    "closed",
    "disputed",
    "reopened",
    "duplicate",
    "rejected",
]
PriorityLevel = Literal["low", "medium", "high", "critical"]


class GovIssueLocationOut(BaseModel):
    """Exact fields are nulled for `platform_admin`-only accounts."""

    latitude: Optional[float] = None
    longitude: Optional[float] = None
    public_lat: float
    public_lng: float
    address_text: Optional[str] = None
    landmark_text: Optional[str] = None
    ward_label: Optional[str] = None
    location_source: str


class GovIssueSummaryOut(BaseModel):
    id: UUID
    reference_code: str
    title: str
    status: str
    priority_level: str
    priority_score: float
    safety_hazard_flag: bool
    category_id: UUID
    category_code: str
    category_name: str
    region_id: UUID
    region_name: str
    department_id: Optional[UUID] = None
    department_name: Optional[str] = None
    assigned_operator_id: Optional[UUID] = None
    assigned_operator_name: Optional[str] = None
    is_demo_data: bool
    is_redacted: bool = False
    submitted_at: datetime
    updated_at: datetime


class GovIssueListOut(BaseModel):
    items: list[GovIssueSummaryOut]
    total: int
    limit: int
    offset: int


class GovIssueDetailOut(BaseModel):
    id: UUID
    reference_code: str
    title: str
    description: str
    status: str
    priority_level: str
    priority_score: float
    priority_breakdown: dict
    safety_hazard_flag: bool
    category_id: UUID
    category_code: str
    category_name: str
    region_id: UUID
    region_name: str
    department_id: Optional[UUID] = None
    department_name: Optional[str] = None
    assigned_operator_id: Optional[UUID] = None
    assigned_operator_name: Optional[str] = None
    asset_class_hint: Optional[str] = None
    routing_explanation: Optional[str] = None
    duplicate_of_issue_id: Optional[UUID] = None
    is_demo_data: bool
    is_redacted: bool = False
    location: GovIssueLocationOut
    submitted_at: datetime
    resolved_at: Optional[datetime] = None
    closed_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


class GovTimelineEntryOut(BaseModel):
    """Includes `internal_note` ONLY when caller holds `notes:view_internal`."""

    id: UUID
    from_status: Optional[str] = None
    to_status: str
    public_note: Optional[str] = None
    internal_note: Optional[str] = None
    created_at: datetime


class GovTimelineOut(BaseModel):
    issue_id: UUID
    items: list[GovTimelineEntryOut]


class GovStatusUpdateRequest(BaseModel):
    """Strict payload for status transitions — blocks injected actor/role/audit fields."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    to_status: IssueStatus
    public_note: Optional[str] = Field(default=None, max_length=2000)
    internal_note: Optional[str] = Field(default=None, max_length=2000)


class GovStatusUpdateOut(BaseModel):
    issue_id: UUID
    reference_code: str
    from_status: Optional[str] = None
    to_status: str
    public_note: Optional[str] = None
    internal_note: Optional[str] = None
    updated_at: datetime


# ---------------------------------------------------------------------------
# Day 8 Task 3: Assignment, Duplicate Review, Priority Override, Messaging, Analytics
# ---------------------------------------------------------------------------

class GovDepartmentOptionOut(BaseModel):
    id: UUID
    code: str
    name_en: str
    region_id: UUID
    is_simulated: bool


class GovOperatorOptionOut(BaseModel):
    """Privacy-safe operator lookup (no email or phone exposed)."""

    user_id: UUID
    full_name: str
    role_code: str
    department_id: UUID
    department_name: str


class GovAssignRequest(BaseModel):
    """Strict payload for assignment/reassignment — actor ID comes strictly from JWT."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    to_department_id: Optional[UUID] = None
    to_operator_id: Optional[UUID] = None
    reason: str = Field(..., min_length=5, max_length=1000)


class GovAssignOut(BaseModel):
    issue_id: UUID
    reference_code: str
    assignment_id: UUID
    assignment_type: str
    from_department_id: Optional[UUID] = None
    to_department_id: UUID
    to_department_name: str
    from_operator_id: Optional[UUID] = None
    to_operator_id: Optional[UUID] = None
    to_operator_name: Optional[str] = None
    reason: str
    created_at: datetime


class GovRelationOut(BaseModel):
    id: UUID
    direction: Literal["incoming", "outgoing"]
    relation_type: str
    status: str
    similarity_score: Optional[float] = None
    distance_meters: Optional[float] = None
    source_issue_id: UUID
    related_issue_id: UUID
    counterparty_issue_id: UUID
    counterparty_reference_code: str
    counterparty_title: str
    counterparty_status: str
    reviewed_by: Optional[UUID] = None
    created_at: datetime


class GovRelationListOut(BaseModel):
    issue_id: UUID
    items: list[GovRelationOut]


class GovRelationReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    decision: Literal["confirmed", "dismissed"]
    reason: str = Field(..., min_length=5, max_length=1000)


class GovRelationReviewOut(BaseModel):
    relation_id: UUID
    issue_id: UUID
    related_issue_id: UUID
    relation_type: str
    previous_status: str
    new_status: str
    priority_recalculated: bool
    canonical_issue_id: Optional[UUID] = None
    canonical_priority_score: Optional[float] = None
    canonical_priority_level: Optional[str] = None
    reason: str


class GovPriorityOverrideRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    priority_score: float = Field(..., ge=0.0, le=100.0)
    reason: str = Field(..., min_length=5, max_length=1000)


class GovPriorityOverrideOut(BaseModel):
    issue_id: UUID
    reference_code: str
    previous_score: float
    previous_level: str
    new_score: float
    new_level: str
    original_calculated_score: Optional[float] = None
    priority_breakdown: dict
    reason: str
    updated_at: datetime


class GovMessageCreateRequest(BaseModel):
    """Strict staff message payload — blocks spoofed sender_id/role labels."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    message_text: str = Field(..., min_length=1, max_length=5000)
    is_internal: bool = False


class GovMessageOut(BaseModel):
    id: UUID
    issue_id: UUID
    sender_role_label: str
    message_text: str
    is_internal: bool
    is_own_message: bool
    created_at: datetime


class GovMessageListOut(BaseModel):
    issue_id: UUID
    items: list[GovMessageOut]


class CategoryCountOut(BaseModel):
    category_id: UUID
    category_code: str
    category_name: str
    count: int


class OperatorWorkloadOut(BaseModel):
    operator_id: UUID
    operator_name: str
    department_id: Optional[UUID] = None
    open_issues_count: int


class GovAnalyticsSummaryOut(BaseModel):
    total_issues: int
    unassigned_manual_triage_count: int
    by_status: dict[str, int]
    by_priority: dict[str, int]
    by_category: list[CategoryCountOut]
    operator_workload: list[OperatorWorkloadOut]
    is_platform_admin_redacted: bool
    disclaimer: str = "Based on simulated demonstration data."
