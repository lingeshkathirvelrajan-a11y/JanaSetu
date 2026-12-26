"""Pydantic schemas for Government resolution evidence submission & viewing (Day 9 Task 2)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ResolutionEvidenceOut(BaseModel):
    """Evidence metadata response — never exposes storage paths, buckets, or credentials."""

    id: UUID
    issue_id: UUID
    submitted_by: UUID
    submitted_by_name: Optional[str] = None
    mime_type: str
    file_size_bytes: int
    sha256_hash: str
    width_px: Optional[int] = None
    height_px: Optional[int] = None
    captured_at_declared: Optional[datetime] = None
    exif_available: bool
    exif_metadata: Optional[dict] = None
    cv_signals: Optional[dict] = None
    work_summary: str
    is_public_permitted: bool
    created_at: datetime


class ResolutionEvidenceListOut(BaseModel):
    issue_id: UUID
    items: list[ResolutionEvidenceOut]


class EvidenceSignedUrlOut(BaseModel):
    """Short-lived signed download URL response (no raw path, bucket, or credentials)."""

    evidence_id: UUID
    issue_id: UUID
    signed_url: str
    expires_in_seconds: int
    mime_type: str


# ---------------------------------------------------------------------------
# Day 9 Task 4: Independent Human Verification & Verification Records
# ---------------------------------------------------------------------------

VerificationDecision = Literal["approved", "needs_rework", "rejected"]


class VerificationChecklist(BaseModel):
    """Structured human verification checklist (`extra="forbid"` rejects malformed keys)."""

    model_config = ConfigDict(extra="forbid")

    location_matches_report: bool
    work_appears_complete: bool
    evidence_is_clear: bool
    no_safety_hazard_remaining: bool
    cv_advisory_reviewed: bool


class VerificationSubmitRequest(BaseModel):
    """Strict verification decision payload — blocks injected verifier/status/scope fields."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    evidence_id: UUID
    decision: VerificationDecision
    remarks: str = Field(..., min_length=5, max_length=2000)
    checklist_json: VerificationChecklist


class VerificationRecordOut(BaseModel):
    id: UUID
    issue_id: UUID
    evidence_id: UUID
    verifier_id: UUID
    verifier_name: Optional[str] = None
    decision: str
    checklist_json: dict
    remarks: str
    verified_at: datetime


class VerificationDecisionResponse(BaseModel):
    verification: VerificationRecordOut
    issue_id: UUID
    reference_code: str
    previous_status: str
    new_status: str


class VerificationHistoryOut(BaseModel):
    issue_id: UUID
    items: list[VerificationRecordOut]
