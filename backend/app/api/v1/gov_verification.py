"""Government resolution evidence upload, metadata & signed-URL APIs (Day 9 Task 2)."""

from __future__ import annotations

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import AppError
from app.core.security import AuthContext, require_permission
from app.schemas.verification import (
    EvidenceSignedUrlOut,
    ResolutionEvidenceListOut,
    ResolutionEvidenceOut,
    VerificationDecisionResponse,
    VerificationHistoryOut,
    VerificationSubmitRequest,
)
from app.services import evidence_service, verification_service

router = APIRouter(prefix="/gov/issues", tags=["Government Operations (Resolution Evidence)"])


@router.post(
    "/{issue_id}/evidence",
    response_model=ResolutionEvidenceOut,
    status_code=status.HTTP_201_CREATED,
    summary="Submit private resolution evidence image with SHA-256 reuse check",
)
async def submit_resolution_evidence(
    issue_id: UUID,
    file: UploadFile = File(...),
    work_summary: str = Form(..., min_length=5, max_length=2000),
    captured_at_declared: Optional[str] = Form(default=None),
    current_user: AuthContext = Depends(require_permission("evidence:submit")),
    db: Session = Depends(get_db),
) -> ResolutionEvidenceOut:
    settings = get_settings()
    max_bytes = settings.max_upload_mb * 1024 * 1024
    # Bounded read prevents oversized uploads from exhausting memory
    content = await file.read(max_bytes + 1)
    if len(content) > max_bytes:
        raise AppError(
            code="FILE_TOO_LARGE",
            message=f"Uploaded image exceeds the maximum allowed size of {settings.max_upload_mb} MB.",
            status_code=413,
        )

    return evidence_service.submit_resolution_evidence(
        db=db,
        issue_id=issue_id,
        content=content,
        filename=file.filename,
        declared_mime=file.content_type,
        work_summary=work_summary,
        captured_at_declared=captured_at_declared,
        current_user=current_user,
    )


@router.get(
    "/{issue_id}/evidence",
    response_model=ResolutionEvidenceListOut,
    summary="List resolution evidence metadata for a scoped issue (blocked for platform_admin-only)",
)
def list_resolution_evidence(
    issue_id: UUID,
    current_user: AuthContext = Depends(require_permission("issue:view_queue")),
    db: Session = Depends(get_db),
) -> ResolutionEvidenceListOut:
    return evidence_service.list_resolution_evidence(db, issue_id, current_user)


@router.get(
    "/{issue_id}/evidence/{evidence_id}/signed-url",
    response_model=EvidenceSignedUrlOut,
    summary="Generate short-lived signed download URL for private resolution evidence (max 300s)",
)
def get_resolution_evidence_signed_url(
    issue_id: UUID,
    evidence_id: UUID,
    current_user: AuthContext = Depends(require_permission("issue:view_queue")),
    db: Session = Depends(get_db),
) -> EvidenceSignedUrlOut:
    return evidence_service.get_resolution_evidence_signed_url(
        db, issue_id, evidence_id, current_user
    )


@router.post(
    "/{issue_id}/verify",
    response_model=VerificationDecisionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit an independent human verification decision on resolution evidence",
)
def submit_verification_decision(
    issue_id: UUID,
    payload: VerificationSubmitRequest,
    current_user: AuthContext = Depends(require_permission("verification:approve")),
    db: Session = Depends(get_db),
) -> VerificationDecisionResponse:
    return verification_service.submit_verification_decision(db, issue_id, payload, current_user)


@router.get(
    "/{issue_id}/verifications",
    response_model=VerificationHistoryOut,
    summary="List verification history for a scoped issue (blocked for platform_admin-only)",
)
def list_verification_history(
    issue_id: UUID,
    current_user: AuthContext = Depends(require_permission("issue:view_queue")),
    db: Session = Depends(get_db),
) -> VerificationHistoryOut:
    return verification_service.list_verification_history(db, issue_id, current_user)
