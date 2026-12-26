"""Government Operations Portal issue queue, detail, timeline, evidence & status APIs (Day 8 Task 2)."""

from __future__ import annotations

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import AuthContext, require_permission
from app.schemas.gov import (
    GovAssignOut,
    GovAssignRequest,
    GovIssueDetailOut,
    GovIssueListOut,
    GovMessageCreateRequest,
    GovMessageListOut,
    GovMessageOut,
    GovPriorityOverrideOut,
    GovPriorityOverrideRequest,
    GovRelationListOut,
    GovRelationReviewOut,
    GovRelationReviewRequest,
    GovStatusUpdateOut,
    GovStatusUpdateRequest,
    GovTimelineOut,
    IssueStatus,
    PriorityLevel,
)
from app.schemas.issue import AttachmentSignedUrlOut, CitizenAttachmentListOut
from app.services import gov_issue_service, gov_workflow_service

router = APIRouter(prefix="/gov/issues", tags=["Government Operations (Issues)"])


@router.get(
    "",
    response_model=GovIssueListOut,
    summary="List scoped civic issues for the authenticated government role",
)
def list_gov_issues(
    status: Optional[IssueStatus] = Query(default=None),
    priority: Optional[PriorityLevel] = Query(default=None),
    category_id: Optional[UUID] = Query(default=None),
    region_id: Optional[UUID] = Query(default=None),
    department_id: Optional[UUID] = Query(default=None),
    assigned_to_me: bool = Query(default=False),
    unassigned: bool = Query(default=False),
    search: Optional[str] = Query(default=None, max_length=120),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: AuthContext = Depends(require_permission("issue:view_queue")),
    db: Session = Depends(get_db),
) -> GovIssueListOut:
    return gov_issue_service.list_gov_issues(
        db=db,
        current_user=current_user,
        status=status,
        priority=priority,
        category_id=category_id,
        region_id=region_id,
        department_id=department_id,
        assigned_to_me=assigned_to_me,
        unassigned=unassigned,
        search=search,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/{issue_id}",
    response_model=GovIssueDetailOut,
    summary="Get scoped civic issue details (redacted for platform_admin-only)",
)
def get_gov_issue(
    issue_id: UUID,
    current_user: AuthContext = Depends(require_permission("issue:view_queue")),
    db: Session = Depends(get_db),
) -> GovIssueDetailOut:
    return gov_issue_service.get_gov_issue_detail(db, issue_id, current_user)


@router.get(
    "/{issue_id}/timeline",
    response_model=GovTimelineOut,
    summary="Get status timeline (internal notes shown only with notes:view_internal)",
)
def get_gov_issue_timeline(
    issue_id: UUID,
    current_user: AuthContext = Depends(require_permission("issue:view_queue")),
    db: Session = Depends(get_db),
) -> GovTimelineOut:
    return gov_issue_service.get_gov_issue_timeline(db, issue_id, current_user)


@router.get(
    "/{issue_id}/attachments",
    response_model=CitizenAttachmentListOut,
    summary="List evidence metadata for a scoped issue (blocked for platform_admin-only)",
)
def list_gov_issue_attachments(
    issue_id: UUID,
    current_user: AuthContext = Depends(require_permission("issue:view_queue")),
    db: Session = Depends(get_db),
) -> CitizenAttachmentListOut:
    return gov_issue_service.list_gov_issue_attachments(db, issue_id, current_user)


@router.get(
    "/{issue_id}/attachments/{attachment_id}/signed-url",
    response_model=AttachmentSignedUrlOut,
    summary="Generate short-lived signed URL for private evidence (blocked for platform_admin-only)",
)
def get_gov_attachment_signed_url(
    issue_id: UUID,
    attachment_id: UUID,
    current_user: AuthContext = Depends(require_permission("issue:view_queue")),
    db: Session = Depends(get_db),
) -> AttachmentSignedUrlOut:
    return gov_issue_service.get_gov_attachment_signed_url(
        db, issue_id, attachment_id, current_user
    )


@router.post(
    "/{issue_id}/status",
    response_model=GovStatusUpdateOut,
    summary="Transition a scoped civic issue using the canonical state machine",
)
def update_gov_issue_status(
    issue_id: UUID,
    payload: GovStatusUpdateRequest,
    current_user: AuthContext = Depends(require_permission("issue:update_status")),
    db: Session = Depends(get_db),
) -> GovStatusUpdateOut:
    return gov_issue_service.update_gov_issue_status(db, issue_id, payload, current_user)


@router.post(
    "/{issue_id}/assign",
    response_model=GovAssignOut,
    summary="Assign or reassign a scoped civic issue (supervisor/admin only)",
)
def assign_gov_issue(
    issue_id: UUID,
    payload: GovAssignRequest,
    current_user: AuthContext = Depends(require_permission("issue:assign")),
    db: Session = Depends(get_db),
) -> GovAssignOut:
    return gov_workflow_service.assign_gov_issue(db, issue_id, payload, current_user)


@router.get(
    "/{issue_id}/relations",
    response_model=GovRelationListOut,
    summary="List duplicate/related issue links within caller's scope",
)
def list_gov_issue_relations(
    issue_id: UUID,
    current_user: AuthContext = Depends(require_permission("issue:view_queue")),
    db: Session = Depends(get_db),
) -> GovRelationListOut:
    return gov_workflow_service.list_gov_issue_relations(db, issue_id, current_user)


@router.post(
    "/{issue_id}/relations/{relation_id}/review",
    response_model=GovRelationReviewOut,
    summary="Confirm or dismiss a suggested duplicate/related link (recalculates canonical priority on confirm)",
)
def review_gov_issue_relation(
    issue_id: UUID,
    relation_id: UUID,
    payload: GovRelationReviewRequest,
    current_user: AuthContext = Depends(require_permission("issue:assign")),
    db: Session = Depends(get_db),
) -> GovRelationReviewOut:
    return gov_workflow_service.review_gov_issue_relation(
        db, issue_id, relation_id, payload, current_user
    )


@router.post(
    "/{issue_id}/priority-override",
    response_model=GovPriorityOverrideOut,
    summary="Manually override issue priority while preserving original calculated breakdown",
)
def override_gov_issue_priority(
    issue_id: UUID,
    payload: GovPriorityOverrideRequest,
    current_user: AuthContext = Depends(require_permission("issue:assign")),
    db: Session = Depends(get_db),
) -> GovPriorityOverrideOut:
    return gov_workflow_service.override_gov_issue_priority(
        db, issue_id, payload, current_user
    )


@router.get(
    "/{issue_id}/messages",
    response_model=GovMessageListOut,
    summary="List official messages (internal notes included only with notes:view_internal)",
)
def list_gov_issue_messages(
    issue_id: UUID,
    current_user: AuthContext = Depends(require_permission("issue:view_queue")),
    db: Session = Depends(get_db),
) -> GovMessageListOut:
    return gov_workflow_service.list_gov_issue_messages(db, issue_id, current_user)


@router.post(
    "/{issue_id}/messages",
    response_model=GovMessageOut,
    status_code=201,
    summary="Send a public official reply or internal staff note on a scoped issue",
)
def send_gov_issue_message(
    issue_id: UUID,
    payload: GovMessageCreateRequest,
    current_user: AuthContext = Depends(require_permission("issue:update_status")),
    db: Session = Depends(get_db),
) -> GovMessageOut:
    return gov_workflow_service.send_gov_issue_message(db, issue_id, payload, current_user)
