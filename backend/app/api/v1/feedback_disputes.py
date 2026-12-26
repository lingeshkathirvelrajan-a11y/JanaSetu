"""Citizen feedback & dispute management endpoints (Day 10 Task 1)."""

from __future__ import annotations

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import AuthContext, require_permission
from app.schemas.feedback_dispute import (
    CitizenDisputeListOut,
    CitizenFeedbackListOut,
    CommunityFeedbackCreateRequest,
    CommunityFeedbackCreateResponse,
    CommunityFeedbackListOut,
    DisputeCreateRequest,
    DisputeCreateResponse,
    DisputeReviewRequest,
    DisputeReviewResponse,
    DisputeStatus,
    FeedbackCreateRequest,
    FeedbackCreateResponse,
    GovDisputeListOut,
    GovIssueDisputeListOut,
)
from app.services import feedback_dispute_service

citizen_router = APIRouter(
    prefix="/issues",
    tags=["Citizen Feedback & Disputes"],
)

gov_router = APIRouter(
    prefix="/gov",
    tags=["Government Operations (Disputes)"],
)


@citizen_router.post(
    "/{issue_id}/feedback",
    response_model=FeedbackCreateResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit reporter feedback for an eligible owned issue",
)
def submit_feedback(
    issue_id: UUID,
    payload: FeedbackCreateRequest,
    current_user: AuthContext = Depends(require_permission("issue:feedback")),
    db: Session = Depends(get_db),
) -> FeedbackCreateResponse:
    return feedback_dispute_service.submit_reporter_feedback(
        db, issue_id, payload, current_user
    )


@citizen_router.get(
    "/{issue_id}/feedback",
    response_model=CitizenFeedbackListOut,
    summary="List feedback submitted by the authenticated reporter for an owned issue",
)
def list_my_feedback(
    issue_id: UUID,
    current_user: AuthContext = Depends(require_permission("issue:view_own")),
    db: Session = Depends(get_db),
) -> CitizenFeedbackListOut:
    return feedback_dispute_service.list_my_issue_feedback(db, issue_id, current_user)


@citizen_router.post(
    "/{issue_id}/community-feedback",
    response_model=CommunityFeedbackCreateResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit independent community feedback on a publicly resolved or closed issue",
)
def submit_community_feedback(
    issue_id: UUID,
    payload: CommunityFeedbackCreateRequest,
    current_user: AuthContext = Depends(require_permission("issue:feedback")),
    db: Session = Depends(get_db),
) -> CommunityFeedbackCreateResponse:
    return feedback_dispute_service.submit_community_feedback(
        db, issue_id, payload, current_user
    )


@citizen_router.get(
    "/{issue_id}/community-feedback",
    response_model=CommunityFeedbackListOut,
    summary="List privacy-safe community feedback and summary for a publicly resolved or closed issue",
)
def list_community_feedback(
    issue_id: UUID,
    current_user: AuthContext = Depends(require_permission("issue:feedback")),
    db: Session = Depends(get_db),
) -> CommunityFeedbackListOut:
    return feedback_dispute_service.list_community_feedback(db, issue_id, current_user)


@citizen_router.post(
    "/{issue_id}/disputes",
    response_model=DisputeCreateResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Raise a dispute on an owned pending_verification or resolved issue",
)
def create_dispute(
    issue_id: UUID,
    payload: DisputeCreateRequest,
    current_user: AuthContext = Depends(require_permission("issue:feedback")),
    db: Session = Depends(get_db),
) -> DisputeCreateResponse:
    return feedback_dispute_service.create_citizen_dispute(
        db, issue_id, payload, current_user
    )


@citizen_router.get(
    "/{issue_id}/disputes",
    response_model=CitizenDisputeListOut,
    summary="List citizen-safe dispute history for an owned issue",
)
def list_my_disputes(
    issue_id: UUID,
    current_user: AuthContext = Depends(require_permission("issue:view_own")),
    db: Session = Depends(get_db),
) -> CitizenDisputeListOut:
    return feedback_dispute_service.list_my_issue_disputes(db, issue_id, current_user)


@gov_router.get(
    "/disputes",
    response_model=GovDisputeListOut,
    summary="List citizen disputes strictly within the caller's government scope",
)
def list_gov_disputes(
    status_filter: Optional[DisputeStatus] = Query(default=None, alias="status"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: AuthContext = Depends(require_permission("issue:view_queue")),
    db: Session = Depends(get_db),
) -> GovDisputeListOut:
    return feedback_dispute_service.list_gov_disputes(
        db,
        current_user,
        dispute_status=status_filter,
        limit=limit,
        offset=offset,
    )


@gov_router.get(
    "/issues/{issue_id}/disputes",
    response_model=GovIssueDisputeListOut,
    summary="List disputes for a specific scoped issue",
)
def list_gov_issue_disputes(
    issue_id: UUID,
    current_user: AuthContext = Depends(require_permission("issue:view_queue")),
    db: Session = Depends(get_db),
) -> GovIssueDisputeListOut:
    return feedback_dispute_service.list_gov_issue_disputes(db, issue_id, current_user)


@gov_router.post(
    "/issues/{issue_id}/disputes/{dispute_id}/review",
    response_model=DisputeReviewResponse,
    summary="Review a scoped citizen dispute and record a permitted decision",
)
def review_dispute(
    issue_id: UUID,
    dispute_id: UUID,
    payload: DisputeReviewRequest,
    current_user: AuthContext = Depends(require_permission("issue:reopen")),
    db: Session = Depends(get_db),
) -> DisputeReviewResponse:
    return feedback_dispute_service.review_dispute(
        db, issue_id, dispute_id, payload, current_user
    )
