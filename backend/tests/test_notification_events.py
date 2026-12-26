"""Day 13 Task 3 tests: Notification Event Integration Across Workflows.

Covers all 8 documented workflow events, internal-note exclusion, scoped reviewer
resolution (no cross-department broadcast), deduplication, no-op skipping,
PII/raw-text privacy, and atomic transaction rollback.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from io import BytesIO

import pytest
from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_session_factory
from app.models.entities import (
    CivicIssue,
    IssueLocation,
    Notification,
    Role,
    User,
    UserProfile,
    UserRole,
)
from app.services import notification_service, storage_service

CAT_ROADS = "60000000-0000-0000-0000-000000000001"
REGION_TN = "30000000-0000-0000-0000-000000000002"
REGION_CBE = "30000000-0000-0000-0000-000000000003"
REGION_WARD_W01 = "30000000-0000-0000-0000-000000000007"
REGION_WARD_W02 = "30000000-0000-0000-0000-000000000008"
DEPT_ROADS = "50000000-0000-0000-0000-000000000001"
DEPT_WATER = "50000000-0000-0000-0000-000000000004"

CITIZEN_ID = uuid.UUID("a0000000-0000-0000-0000-000000000001")
OPERATOR_ID = uuid.UUID("a0000000-0000-0000-0000-000000000002")
SUPERVISOR_ID = uuid.UUID("a0000000-0000-0000-0000-000000000003")
DISTRICT_ID = uuid.UUID("a0000000-0000-0000-0000-000000000004")
STATE_ID = uuid.UUID("a0000000-0000-0000-0000-000000000005")
PLATFORM_ID = uuid.UUID("a0000000-0000-0000-0000-000000000006")

CITIZEN_EMAIL = "citizen.demo@janasetu.local"
OPERATOR_EMAIL = "operator.demo@janasetu.local"
SUPERVISOR_EMAIL = "supervisor.demo@janasetu.local"
DISTRICT_EMAIL = "district.demo@janasetu.local"
PLATFORM_EMAIL = "platform.demo@janasetu.local"

WATER_SUP_ID = uuid.UUID("c0000000-0000-0000-0000-000000000011")
WATER_SUP_EMAIL = "water.sup.d13@janasetu.local"
WARD2_SUP_ID = uuid.UUID("c0000000-0000-0000-0000-000000000012")
INACTIVE_SUP_ID = uuid.UUID("c0000000-0000-0000-0000-000000000013")
ROADS_OP2_ID = uuid.UUID("c0000000-0000-0000-0000-000000000014")
ROADS_OP2_EMAIL = "roads.op2.d13@janasetu.local"


def _demo_headers(client, email: str) -> dict[str, str]:
    resp = client.post("/api/v1/auth/demo-token", json={"email": email})
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def _make_jpeg_bytes(color=(30, 120, 60)) -> bytes:
    buf = BytesIO()
    Image.new("RGB", (64, 48), color=color).save(buf, format="JPEG")
    return buf.getvalue()


def _mock_storage(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        storage_service,
        "upload_private_object",
        lambda *, bucket, object_path, content, content_type: (bucket, object_path),
    )
    monkeypatch.setattr(storage_service, "delete_private_object", lambda bucket, object_path: None)


def _seed_extra_staff(session: Session) -> None:
    sup_role = session.execute(select(Role).where(Role.code == "dept_supervisor")).scalar_one()
    op_role = session.execute(select(Role).where(Role.code == "dept_operator")).scalar_one()

    specs = [
        (WATER_SUP_ID, WATER_SUP_EMAIL, "Water Sup D13", sup_role.id, uuid.UUID(REGION_CBE), uuid.UUID(DEPT_WATER), True),
        (WARD2_SUP_ID, "ward2.sup.d13@janasetu.local", "Ward2 Sup D13", sup_role.id, uuid.UUID(REGION_WARD_W02), uuid.UUID(DEPT_ROADS), True),
        (INACTIVE_SUP_ID, "inactive.sup.d13@janasetu.local", "Inactive Sup D13", sup_role.id, uuid.UUID(REGION_CBE), uuid.UUID(DEPT_ROADS), False),
        (ROADS_OP2_ID, ROADS_OP2_EMAIL, "Roads Op2 D13", op_role.id, uuid.UUID(REGION_CBE), uuid.UUID(DEPT_ROADS), True),
    ]
    for uid, email, name, role_id, reg_id, dept_id, active in specs:
        if session.get(User, uid) is None:
            session.add(User(id=uid, email=email, is_active=active, is_demo_account=True))
            session.flush()
            session.add(UserProfile(user_id=uid, full_name=name))
            session.add(
                UserRole(
                    user_id=uid,
                    role_id=role_id,
                    region_id=reg_id,
                    department_id=dept_id,
                    is_active=active,
                )
            )
    session.commit()


def _seed_issue(
    session: Session,
    *,
    ref_code: str,
    department_id: str | None = DEPT_ROADS,
    assigned_operator_id: uuid.UUID | None = OPERATOR_ID,
    region_id: str = REGION_WARD_W01,
    status: str = "in_progress",
) -> CivicIssue:
    issue = CivicIssue(
        reference_code=ref_code,
        reporter_id=CITIZEN_ID,
        category_id=uuid.UUID(CAT_ROADS),
        region_id=uuid.UUID(region_id),
        current_department_id=uuid.UUID(department_id) if department_id else None,
        assigned_operator_id=assigned_operator_id,
        title="Notification workflow test issue",
        description="PRIVATE_RAW_DESCRIPTION_DO_NOT_LEAK",
        status=status,
        priority_level="medium",
        priority_score=45.0,
        priority_breakdown={"formula_version": "v2"},
        safety_hazard_flag=False,
        is_public=True,
        is_demo_data=True,
        submitted_at=datetime.now(timezone.utc),
    )
    session.add(issue)
    session.flush()
    session.add(
        IssueLocation(
            issue_id=issue.id,
            latitude=11.016842,
            longitude=76.967418,
            public_lat=11.017,
            public_lng=76.967,
            location_source="map_pin",
            address_text="PRIVATE_ADDRESS_42_DO_NOT_LEAK",
        )
    )
    session.commit()
    return issue


def _all_notifications(user_id: uuid.UUID | None = None, ntype: str | None = None) -> list[Notification]:
    session = get_session_factory()()
    try:
        stmt = select(Notification)
        if user_id is not None:
            stmt = stmt.where(Notification.user_id == user_id)
        if ntype is not None:
            stmt = stmt.where(Notification.notification_type == ntype)
        return list(session.execute(stmt.order_by(Notification.created_at.asc())).scalars().all())
    finally:
        session.close()


def test_events_1_to_4_create_assign_status_and_messages(client) -> None:
    session = get_session_factory()()
    try:
        _seed_extra_staff(session)
    finally:
        session.close()

    cit_h = _demo_headers(client, CITIZEN_EMAIL)
    op_h = _demo_headers(client, OPERATOR_EMAIL)
    sup_h = _demo_headers(client, SUPERVISOR_EMAIL)

    # Event 1: issue_created
    create_resp = client.post(
        "/api/v1/issues",
        headers=cit_h,
        json={
            "title": "Deep pothole near bus stand",
            "description": "SECRET_ISSUE_DESCRIPTION_XYZ",
            "category_id": CAT_ROADS,
            "region_id": REGION_WARD_W01,
            "latitude": 11.0168,
            "longitude": 76.9674,
            "address_text": "SECRET_DOOR_NO_99",
            "asset_class_hint": "local_road",
            "safety_hazard_flag": True,
        },
    )
    assert create_resp.status_code == 201, create_resp.text
    issue_data = create_resp.json()
    issue_id = uuid.UUID(issue_data["id"])
    ref_code = issue_data["reference_code"]

    created_notifs = _all_notifications(CITIZEN_ID, "issue_created")
    assert len(created_notifs) == 1
    assert created_notifs[0].issue_id == issue_id
    assert ref_code in created_notifs[0].body
    assert "SECRET_ISSUE_DESCRIPTION_XYZ" not in created_notifs[0].body
    assert "SECRET_DOOR_NO_99" not in created_notifs[0].body

    # Event 2: issue_assigned (operator + reporter notified, deduplicated)
    assign_resp = client.post(
        f"/api/v1/gov/issues/{issue_id}/assign",
        headers=sup_h,
        json={
            "to_department_id": DEPT_ROADS,
            "to_operator_id": str(OPERATOR_ID),
            "reason": "PRIVATE_ASSIGN_REASON_ABC",
        },
    )
    assert assign_resp.status_code == 200, assign_resp.text
    assigned_notifs = _all_notifications(ntype="issue_assigned")
    assert sorted(n.user_id for n in assigned_notifs) == sorted([CITIZEN_ID, OPERATOR_ID])
    for n in assigned_notifs:
        assert "PRIVATE_ASSIGN_REASON_ABC" not in n.body
        assert ref_code in n.body

    # Repeating the identical assignment emits ZERO duplicate notifications
    repeat_assign = client.post(
        f"/api/v1/gov/issues/{issue_id}/assign",
        headers=sup_h,
        json={
            "to_department_id": DEPT_ROADS,
            "to_operator_id": str(OPERATOR_ID),
            "reason": "Re-checking existing assignment",
        },
    )
    assert repeat_assign.status_code == 200, repeat_assign.text
    assert len(_all_notifications(ntype="issue_assigned")) == 2

    # Event 3: status_updated (excludes actor supervisor; never leaks notes)
    status_resp = client.post(
        f"/api/v1/gov/issues/{issue_id}/status",
        headers=sup_h,
        json={
            "to_status": "assigned",
            "public_note": "PRIVATE_PUBLIC_NOTE_LEAKCHECK",
            "internal_note": "TOP_SECRET_INTERNAL_NOTE_LEAKCHECK",
        },
    )
    assert status_resp.status_code == 200, status_resp.text
    status_notifs = _all_notifications(ntype="status_updated")
    assert sorted(n.user_id for n in status_notifs) == sorted([CITIZEN_ID, OPERATOR_ID])
    for n in status_notifs:
        assert "PRIVATE_PUBLIC_NOTE_LEAKCHECK" not in n.body
        assert "TOP_SECRET_INTERNAL_NOTE_LEAKCHECK" not in n.body
        assert "assigned" in n.body

    # Event 4a: Citizen public message notifies assigned operator, no raw message text
    cit_msg = client.post(
        f"/api/v1/issues/{issue_id}/messages",
        headers=cit_h,
        json={"message_text": "CITIZEN_RAW_MSG_SHOULD_NOT_APPEAR"},
    )
    assert cit_msg.status_code == 201, cit_msg.text
    pub_notifs = _all_notifications(OPERATOR_ID, "public_message")
    assert len(pub_notifs) == 1
    assert "CITIZEN_RAW_MSG_SHOULD_NOT_APPEAR" not in pub_notifs[0].body
    assert ref_code in pub_notifs[0].body

    # Event 4b: Staff INTERNAL message creates ZERO notifications
    internal_msg = client.post(
        f"/api/v1/gov/issues/{issue_id}/messages",
        headers=sup_h,
        json={"message_text": "STAFF_INTERNAL_ONLY_SECRET", "is_internal": True},
    )
    assert internal_msg.status_code == 201, internal_msg.text
    assert len(_all_notifications(ntype="public_message")) == 1  # unchanged!

    # Event 4c: Staff PUBLIC message notifies reporter, no raw message text
    public_msg = client.post(
        f"/api/v1/gov/issues/{issue_id}/messages",
        headers=sup_h,
        json={"message_text": "STAFF_PUBLIC_RAW_TEXT_NO_LEAK", "is_internal": False},
    )
    assert public_msg.status_code == 201, public_msg.text
    cit_pub_notifs = _all_notifications(CITIZEN_ID, "public_message")
    assert len(cit_pub_notifs) == 1
    assert "STAFF_PUBLIC_RAW_TEXT_NO_LEAK" not in cit_pub_notifs[0].body
    assert ref_code in cit_pub_notifs[0].body

    # Ensure operator's unread feed matches expected safe schema via API
    op_feed = client.get("/api/v1/notifications", headers=op_h)
    assert op_feed.status_code == 200
    assert op_feed.json()["total"] == 3
    for item in op_feed.json()["items"]:
        assert "user_id" not in item
        assert "TOP_SECRET_INTERNAL_NOTE_LEAKCHECK" not in item["body"]
        assert "CITIZEN_RAW_MSG_SHOULD_NOT_APPEAR" not in item["body"]


def test_events_5_to_8_evidence_verification_and_disputes(
    client, monkeypatch: pytest.MonkeyPatch
) -> None:
    _mock_storage(monkeypatch)
    session = get_session_factory()()
    try:
        _seed_extra_staff(session)
        issue = _seed_issue(session, ref_code="JS-CBE-2026-009301", status="in_progress")
        issue_id = issue.id
        ref_code = issue.reference_code
    finally:
        session.close()

    cit_h = _demo_headers(client, CITIZEN_EMAIL)
    op_h = _demo_headers(client, OPERATOR_EMAIL)
    sup_h = _demo_headers(client, SUPERVISOR_EMAIL)
    dist_h = _demo_headers(client, DISTRICT_EMAIL)

    # Event 5: evidence_submitted -> ONLY active Roads dept_supervisor in ancestor region
    ev_resp = client.post(
        f"/api/v1/gov/issues/{issue_id}/evidence",
        headers=op_h,
        files={"file": ("PRIVATE_FILENAME_999.jpg", _make_jpeg_bytes(), "image/jpeg")},
        data={"work_summary": "PRIVATE_WORK_SUMMARY_888"},
    )
    assert ev_resp.status_code == 201, ev_resp.text
    evidence_id = ev_resp.json()["id"]

    ev_notifs = _all_notifications(ntype="evidence_submitted")
    assert [n.user_id for n in ev_notifs] == [SUPERVISOR_ID]
    assert WATER_SUP_ID not in [n.user_id for n in ev_notifs]
    assert WARD2_SUP_ID not in [n.user_id for n in ev_notifs]
    assert INACTIVE_SUP_ID not in [n.user_id for n in ev_notifs]
    assert PLATFORM_ID not in [n.user_id for n in ev_notifs]
    assert CITIZEN_ID not in [n.user_id for n in ev_notifs]
    body_text = ev_notifs[0].body
    assert ref_code in body_text
    assert "PRIVATE_FILENAME_999" not in body_text
    assert "PRIVATE_WORK_SUMMARY_888" not in body_text
    assert "resolution/" not in body_text
    assert "http" not in body_text.lower()

    # Transition in_progress -> pending_verification
    pv = client.post(
        f"/api/v1/gov/issues/{issue_id}/status",
        headers=op_h,
        json={"to_status": "pending_verification"},
    )
    assert pv.status_code == 200, pv.text

    # Event 6: verification_decision -> deduplicated {reporter, evidence.submitted_by}
    ver_resp = client.post(
        f"/api/v1/gov/issues/{issue_id}/verify",
        headers=sup_h,
        json={
            "evidence_id": evidence_id,
            "decision": "approved",
            "remarks": "PRIVATE_VERIFIER_REMARKS_777",
            "checklist_json": {
                "location_matches_report": True,
                "work_appears_complete": True,
                "evidence_is_clear": True,
                "no_safety_hazard_remaining": True,
                "cv_advisory_reviewed": True,
            },
        },
    )
    assert ver_resp.status_code == 201, ver_resp.text
    ver_notifs = _all_notifications(ntype="verification_decision")
    assert sorted(n.user_id for n in ver_notifs) == sorted([CITIZEN_ID, OPERATOR_ID])
    for n in ver_notifs:
        assert "approved" in n.body
        assert "PRIVATE_VERIFIER_REMARKS_777" not in n.body

    # Event 7: dispute_created -> ONLY active scoped Roads dept_supervisor (reason_code only)
    disp_resp = client.post(
        f"/api/v1/issues/{issue_id}/disputes",
        headers=cit_h,
        json={
            "reason_code": "partial_fix",
            "description": "RAW_CITIZEN_DISPUTE_DESCRIPTION_666",
        },
    )
    assert disp_resp.status_code == 201, disp_resp.text
    dispute_id = disp_resp.json()["dispute"]["id"]

    disp_notifs = _all_notifications(ntype="dispute_created")
    assert [n.user_id for n in disp_notifs] == [SUPERVISOR_ID]
    assert "partial_fix" in disp_notifs[0].body
    assert "RAW_CITIZEN_DISPUTE_DESCRIPTION_666" not in disp_notifs[0].body

    # Reporter-initiated transition (resolved -> disputed) also notified assigned operator
    op_status_notifs = [
        n for n in _all_notifications(OPERATOR_ID, "status_updated") if "disputed" in n.body
    ]
    assert len(op_status_notifs) == 1

    # Event 8: dispute_reviewed -> reporter notified with decision label only
    rev_resp = client.post(
        f"/api/v1/gov/issues/{issue_id}/disputes/{dispute_id}/review",
        headers=dist_h,
        json={
            "decision": "upheld_reopened",
            "resolution_note": "PRIVATE_RESOLUTION_NOTE_555",
        },
    )
    assert rev_resp.status_code == 200, rev_resp.text
    rev_notifs = _all_notifications(ntype="dispute_reviewed")
    assert [n.user_id for n in rev_notifs] == [CITIZEN_ID]
    assert "upheld_reopened" in rev_notifs[0].body
    assert "PRIVATE_RESOLUTION_NOTE_555" not in rev_notifs[0].body


def test_manual_triage_reviewer_fallback_and_atomic_rollback(
    client, monkeypatch: pytest.MonkeyPatch
) -> None:
    session = get_session_factory()()
    try:
        _seed_extra_staff(session)
        # Manual-triage issue has department_id=None -> falls back to active district/state admin
        reviewers = notification_service.resolve_scoped_reviewer_ids(
            session,
            department_id=None,
            region_id=uuid.UUID(REGION_WARD_W01),
            exclude_user_id=CITIZEN_ID,
        )
        assert sorted(reviewers) == sorted([DISTRICT_ID, STATE_ID])
        assert SUPERVISOR_ID not in reviewers
        assert WATER_SUP_ID not in reviewers
        assert PLATFORM_ID not in reviewers

        # Unknown region returns empty list (fail closed)
        assert (
            notification_service.resolve_scoped_reviewer_ids(
                session,
                department_id=None,
                region_id=uuid.uuid4(),
            )
            == []
        )
    finally:
        session.close()

    # Atomic rollback: if create_notification fails inside create_citizen_issue,
    # neither the issue nor any notification persists.
    cit_h = _demo_headers(client, CITIZEN_EMAIL)

    def _boom(*args, **kwargs):
        raise RuntimeError("simulated notification failure")

    monkeypatch.setattr(notification_service, "create_notification", _boom)

    failed = client.post(
        "/api/v1/issues",
        headers=cit_h,
        json={
            "title": "Rollback verification pothole",
            "description": "Issue must roll back when notification fails.",
            "category_id": CAT_ROADS,
            "region_id": REGION_WARD_W01,
            "latitude": 11.0168,
            "longitude": 76.9674,
            "asset_class_hint": "local_road",
        },
    )
    assert failed.status_code == 500
    assert _all_notifications() == []

    session = get_session_factory()()
    try:
        assert session.execute(select(CivicIssue)).scalars().all() == []
    finally:
        session.close()
