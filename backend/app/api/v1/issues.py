"""Citizen civic issue reporting and duplicate-check endpoints."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, File, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import AppError
from app.core.security import AuthContext, require_permission
from app.schemas.issue import (
    AttachmentSignedUrlOut,
    CitizenAttachmentListOut,
    CitizenIssueListOut,
    CitizenIssueOut,
    CitizenMessageCreateRequest,
    DuplicateCheckRequest,
    DuplicateCheckResponse,
    IssueAttachmentOut,
    IssueCreateRequest,
    IssueMessageListOut,
    IssueMessageOut,
    IssueTimelineOut,
)
from app.services import duplicate_service, issue_service

router = APIRouter(prefix="/issues", tags=["Civic Issues (Citizen)"])


@router.post(
    "",
    response_model=CitizenIssueOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new civic issue report (authenticated citizen)",
)
def create_issue(
    payload: IssueCreateRequest,
    current_user: AuthContext = Depends(require_permission("issue:create")),
    db: Session = Depends(get_db),
) -> CitizenIssueOut:
    return issue_service.create_citizen_issue(db, payload, current_user)


@router.post(
    "/duplicate-check",
    response_model=DuplicateCheckResponse,
    summary="Read-only privacy-safe duplicate and related-issue check",
)
def check_duplicates(
    payload: DuplicateCheckRequest,
    current_user: AuthContext = Depends(require_permission("issue:create")),
    db: Session = Depends(get_db),
) -> DuplicateCheckResponse:
    return duplicate_service.check_duplicates_preview(db, payload)


@router.get(
    "/my",
    response_model=CitizenIssueListOut,
    summary="List civic issues submitted by the authenticated citizen",
)
def list_my_issues(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: AuthContext = Depends(require_permission("issue:view_own")),
    db: Session = Depends(get_db),
) -> CitizenIssueListOut:
    items, total = issue_service.get_my_issues(db, current_user, limit=limit, offset=offset)
    return CitizenIssueListOut(items=items, total=total, limit=limit, offset=offset)


@router.get(
    "/{issue_id}",
    response_model=CitizenIssueOut,
    summary="Get details of a civic issue owned by the authenticated citizen",
)
def get_my_issue(
    issue_id: UUID,
    current_user: AuthContext = Depends(require_permission("issue:view_own")),
    db: Session = Depends(get_db),
) -> CitizenIssueOut:
    return issue_service.get_my_issue_by_id(db, issue_id, current_user)


@router.post(
    "/{issue_id}/attachments",
    response_model=IssueAttachmentOut,
    status_code=status.HTTP_201_CREATED,
    summary="Upload a private evidence image for an issue owned by the authenticated citizen",
)
async def upload_issue_attachment(
    issue_id: UUID,
    file: UploadFile = File(...),
    current_user: AuthContext = Depends(require_permission("issue:create")),
    db: Session = Depends(get_db),
) -> IssueAttachmentOut:
    settings = get_settings()
    max_bytes = settings.max_upload_mb * 1024 * 1024
    # Bounded read prevents huge uploads from exhausting server memory
    content = await file.read(max_bytes + 1)
    if len(content) > max_bytes:
        raise AppError(
            code="FILE_TOO_LARGE",
            message=f"Uploaded image exceeds the maximum allowed size of {settings.max_upload_mb} MB.",
            status_code=413,
        )

    return issue_service.attach_issue_evidence(
        db=db,
        issue_id=issue_id,
        content=content,
        filename=file.filename,
        declared_mime=file.content_type,
        current_user=current_user,
    )


@router.get(
    "/{issue_id}/timeline",
    response_model=IssueTimelineOut,
    summary="Get citizen-safe chronological status timeline for an owned issue",
)
def get_issue_timeline(
    issue_id: UUID,
    current_user: AuthContext = Depends(require_permission("issue:view_own")),
    db: Session = Depends(get_db),
) -> IssueTimelineOut:
    return issue_service.get_my_issue_timeline(db, issue_id, current_user)


@router.get(
    "/{issue_id}/attachments",
    response_model=CitizenAttachmentListOut,
    summary="List citizen-safe attachment metadata for an owned issue",
)
def list_issue_attachments(
    issue_id: UUID,
    current_user: AuthContext = Depends(require_permission("issue:view_own")),
    db: Session = Depends(get_db),
) -> CitizenAttachmentListOut:
    return issue_service.list_my_issue_attachments(db, issue_id, current_user)


@router.get(
    "/{issue_id}/attachments/{attachment_id}/signed-url",
    response_model=AttachmentSignedUrlOut,
    summary="Generate a short-lived signed download URL for an owned private attachment",
)
def get_attachment_signed_url(
    issue_id: UUID,
    attachment_id: UUID,
    current_user: AuthContext = Depends(require_permission("issue:view_own")),
    db: Session = Depends(get_db),
) -> AttachmentSignedUrlOut:
    return issue_service.get_my_attachment_signed_url(db, issue_id, attachment_id, current_user)


@router.get(
    "/{issue_id}/messages",
    response_model=IssueMessageListOut,
    summary="List public citizen–official messages for an owned issue",
)
def list_issue_messages(
    issue_id: UUID,
    current_user: AuthContext = Depends(require_permission("issue:view_own")),
    db: Session = Depends(get_db),
) -> IssueMessageListOut:
    return issue_service.list_my_issue_messages(db, issue_id, current_user)


@router.post(
    "/{issue_id}/messages",
    response_model=IssueMessageOut,
    status_code=status.HTTP_201_CREATED,
    summary="Send a public message on an owned issue",
)
def send_issue_message(
    issue_id: UUID,
    payload: CitizenMessageCreateRequest,
    current_user: AuthContext = Depends(require_permission("issue:view_own")),
    db: Session = Depends(get_db),
) -> IssueMessageOut:
    return issue_service.send_citizen_issue_message(db, issue_id, payload, current_user)
