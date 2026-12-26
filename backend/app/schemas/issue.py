"""Pydantic schemas for citizen civic issue reporting (Day 5 backend foundation).

Security Note:
`IssueCreateRequest` uses `extra="forbid"` so clients CANNOT inject server-owned
fields such as `reporter_id`, `current_department_id`, `status`, or `priority_level`.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

LocationSource = Literal["map_pin", "browser_gps", "manual"]
AssetClassHint = Literal[
    "local_road",
    "state_highway",
    "national_highway",
    "storm_drain",
    "water_pipeline",
    "streetlight_zone",
    "waste_point",
    "public_facility",
    "unknown",
]


class IssueCreateRequest(BaseModel):
    """Validated payload submitted by an authenticated citizen to report an issue."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str = Field(..., min_length=5, max_length=160)
    description: str = Field(..., min_length=15, max_length=3000)
    category_id: UUID
    region_id: UUID
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    address_text: Optional[str] = Field(default=None, max_length=255)
    landmark_text: Optional[str] = Field(default=None, max_length=160)
    ward_label: Optional[str] = Field(default=None, max_length=80)
    location_source: LocationSource = "map_pin"
    asset_class_hint: Optional[AssetClassHint] = None
    safety_hazard_flag: bool = False


class IssueLocationOut(BaseModel):
    latitude: float
    longitude: float
    public_lat: float
    public_lng: float
    address_text: Optional[str] = None
    landmark_text: Optional[str] = None
    ward_label: Optional[str] = None
    location_source: str


class CitizenIssueOut(BaseModel):
    """Owner-scoped issue response (never exposes internal staff notes)."""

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
    asset_class_hint: Optional[str] = None
    routing_explanation: Optional[str] = None
    is_demo_data: bool
    location: IssueLocationOut
    submitted_at: datetime
    created_at: datetime


class CitizenIssueListOut(BaseModel):
    items: list[CitizenIssueOut]
    total: int
    limit: int
    offset: int


class IssueAttachmentOut(BaseModel):
    """Attachment metadata only — never exposes Storage credentials or public URLs."""

    id: UUID
    issue_id: UUID
    storage_bucket: str
    storage_path: str
    mime_type: str
    file_size_bytes: int
    sha256_hash: str
    width_px: Optional[int] = None
    height_px: Optional[int] = None
    exif_metadata: Optional[dict] = None
    quality_signals: Optional[dict] = None
    is_public_permitted: bool
    created_at: datetime


RelationType = Literal["duplicate_of", "related_to"]


class DuplicateCheckRequest(BaseModel):
    """Read-only payload for pre-submit duplicate and related-issue checks."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    category_id: UUID
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    title: str = Field(..., min_length=5, max_length=160)
    description: str = Field(..., min_length=15, max_length=3000)
    exclude_issue_id: Optional[UUID] = None
    radius_meters: float = Field(default=150.0, gt=0.0, le=500.0)
    window_days: int = Field(default=30, ge=1, le=90)
    limit: int = Field(default=25, ge=1, le=25)


class CandidateDuplicateOut(BaseModel):
    """Privacy-safe summary of a nearby potentially duplicate or related issue.

    Never exposes another citizen's identity, contact details, exact coordinates,
    street address, attachments, or internal staff notes.
    """

    issue_id: UUID
    reference_code: str
    title: str
    status: str
    category_code: str
    category_name: str
    public_lat: float
    public_lng: float
    distance_meters: float
    similarity_score: float
    relation_type: RelationType
    submitted_at: datetime


class DuplicateCheckResponse(BaseModel):
    candidates: list[CandidateDuplicateOut]
    duplicate_count: int
    related_count: int
    radius_meters: float
    window_days: int
    read_only: bool = True
    note: str = (
        "Advisory similarity check only. Submitting a report never merges, "
        "deletes, or automatically rejects existing issues."
    )


RoutingMatchType = Literal["exact_asset", "wildcard_region", "manual_triage"]


class RoutingPreviewRequest(BaseModel):
    """Read-only payload to preview jurisdiction routing before submitting an issue.

    `extra="forbid"` rejects client-injected fields such as `department_id` or
    `routing_rule_id`.
    """

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    category_id: UUID
    region_id: UUID
    asset_class_hint: Optional[AssetClassHint] = None


class RoutingPreviewResponse(BaseModel):
    """User-safe routing preview — never exposes internal admin rule notes."""

    matched: bool
    match_type: RoutingMatchType
    department_id: Optional[UUID] = None
    department_name: Optional[str] = None
    matched_region_id: Optional[UUID] = None
    matched_region_name: Optional[str] = None
    routing_rule_id: Optional[UUID] = None
    routing_explanation: str
    read_only: bool = True


# ---------------------------------------------------------------------------
# Day 7 Task 3: Timeline, Private Evidence Viewing & Public Communication
# ---------------------------------------------------------------------------

class TimelineEntryOut(BaseModel):
    """Citizen-safe status transition entry (never exposes `internal_note` or staff IDs)."""

    id: UUID
    from_status: Optional[str] = None
    to_status: str
    public_note: Optional[str] = None
    created_at: datetime


class IssueTimelineOut(BaseModel):
    issue_id: UUID
    items: list[TimelineEntryOut]


class CitizenAttachmentSummaryOut(BaseModel):
    """Citizen-safe attachment metadata (never exposes raw `storage_path` or bucket)."""

    id: UUID
    issue_id: UUID
    mime_type: str
    file_size_bytes: int
    sha256_hash: str
    width_px: Optional[int] = None
    height_px: Optional[int] = None
    exif_available: bool
    exif_metadata: Optional[dict] = None
    is_public_permitted: bool
    created_at: datetime


class CitizenAttachmentListOut(BaseModel):
    issue_id: UUID
    items: list[CitizenAttachmentSummaryOut]


class AttachmentSignedUrlOut(BaseModel):
    """Short-lived signed download URL response (no raw path, bucket, or credentials)."""

    attachment_id: UUID
    issue_id: UUID
    signed_url: str
    expires_in_seconds: int
    mime_type: str


class CitizenMessageCreateRequest(BaseModel):
    """Strict payload for citizen replies — rejects injected sender/internal fields."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    message_text: str = Field(..., min_length=1, max_length=5000)


class IssueMessageOut(BaseModel):
    """Public message entry (internal staff messages are strictly excluded)."""

    id: UUID
    issue_id: UUID
    sender_role_label: str
    message_text: str
    is_own_message: bool
    created_at: datetime


class IssueMessageListOut(BaseModel):
    issue_id: UUID
    items: list[IssueMessageOut]
