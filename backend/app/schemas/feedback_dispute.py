"""Pydantic v2 schemas for Citizen Feedback & Dispute Management (Day 10 Task 1).

Enforces strict input validation (`extra="forbid"`) and separates citizen-facing
output schemas (`Citizen*`) from government review schemas (`Gov*`) so internal
staff identifiers or notes are never leaked to citizens.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

DisputeReasonCode = Literal[
    "not_fixed",
    "partial_fix",
    "wrong_location",
    "poor_quality",
    "unclear_evidence",
    "other",
]
DisputeStatus = Literal["open", "under_review", "upheld_reopened", "dismissed"]
DisputeReviewDecision = Literal["under_review", "upheld_reopened", "dismissed"]


class _BaseFeedbackRequest(BaseModel):
    """Shared strict validation for reporter and community feedback payloads."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    rating: Optional[int] = Field(default=None, ge=1, le=5)
    is_satisfied: Optional[bool] = None
    comment: Optional[str] = Field(default=None, max_length=2000)

    @field_validator("comment")
    @classmethod
    def _empty_comment_to_none(cls, value: Optional[str]) -> Optional[str]:
        if value is not None and value == "":
            return None
        return value

    @model_validator(mode="after")
    def _require_feedback_signal(self) -> "_BaseFeedbackRequest":
        if self.rating is None and self.is_satisfied is None:
            raise ValueError("Provide at least a rating (1-5) or is_satisfied indicator.")
        return self


class FeedbackCreateRequest(_BaseFeedbackRequest):
    """Reporter feedback payload — identity and feedback_type are server-derived."""

    confirm_closure: bool = False


class CommunityFeedbackCreateRequest(_BaseFeedbackRequest):
    """Independent community feedback payload — never closes or modifies issue status."""


class CitizenFeedbackOut(BaseModel):
    """Citizen-safe feedback record."""

    id: UUID
    issue_id: UUID
    feedback_type: str
    rating: Optional[int] = None
    is_satisfied: Optional[bool] = None
    comment: Optional[str] = None
    created_at: datetime


class FeedbackCreateResponse(BaseModel):
    feedback: CitizenFeedbackOut
    issue_id: UUID
    reference_code: str
    previous_issue_status: str
    new_issue_status: str
    status_changed: bool


class CitizenFeedbackListOut(BaseModel):
    issue_id: UUID
    items: list[CitizenFeedbackOut]


class CommunityFeedbackSummaryOut(BaseModel):
    """Aggregated statistics computed strictly from community feedback records."""

    total_count: int
    average_rating: Optional[float] = None
    satisfied_count: int
    dissatisfied_count: int


class CommunityFeedbackCreateResponse(BaseModel):
    feedback: CitizenFeedbackOut
    issue_id: UUID
    reference_code: str
    issue_status: str


class CommunityFeedbackListOut(BaseModel):
    issue_id: UUID
    reference_code: str
    summary: CommunityFeedbackSummaryOut
    items: list[CitizenFeedbackOut]


class DisputeCreateRequest(BaseModel):
    """Citizen dispute payload — creator, status, and reviewer are server-derived."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    reason_code: DisputeReasonCode
    description: str = Field(..., min_length=10, max_length=2000)


class CitizenDisputeOut(BaseModel):
    """Citizen-safe dispute view (omits internal reviewer UUID)."""

    id: UUID
    issue_id: UUID
    reason_code: str
    description: str
    status: str
    resolution_note: Optional[str] = None
    created_at: datetime
    resolved_at: Optional[datetime] = None


class DisputeCreateResponse(BaseModel):
    dispute: CitizenDisputeOut
    issue_id: UUID
    reference_code: str
    previous_issue_status: str
    new_issue_status: str


class CitizenDisputeListOut(BaseModel):
    issue_id: UUID
    items: list[CitizenDisputeOut]


class DisputeReviewRequest(BaseModel):
    """Authorized government dispute review payload."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    decision: DisputeReviewDecision
    resolution_note: str = Field(..., min_length=5, max_length=2000)


class GovDisputeOut(BaseModel):
    """Scoped government dispute view for authorized supervisors/admins."""

    id: UUID
    issue_id: UUID
    issue_reference_code: str
    issue_title: str
    issue_status: str
    department_id: Optional[UUID] = None
    region_id: UUID
    reason_code: str
    description: str
    status: str
    reviewed_by: Optional[UUID] = None
    reviewer_name: Optional[str] = None
    resolution_note: Optional[str] = None
    created_at: datetime
    resolved_at: Optional[datetime] = None


class GovDisputeListOut(BaseModel):
    items: list[GovDisputeOut]
    total: int
    limit: int
    offset: int


class GovIssueDisputeListOut(BaseModel):
    issue_id: UUID
    items: list[GovDisputeOut]


class DisputeReviewResponse(BaseModel):
    dispute: GovDisputeOut
    issue_id: UUID
    reference_code: str
    previous_issue_status: str
    new_issue_status: str
