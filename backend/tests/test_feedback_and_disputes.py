"""Day 10 Task 1 tests: Citizen Feedback & Dispute Management Foundation."""

from __future__ import annotations

import hashlib
import uuid
from datetime import datetime, timezone
from io import BytesIO

import pytest
from PIL import Image

from app.core.config import get_settings
from app.core.database import get_session_factory
from app.models.entities import (
    AuditLog,
    CitizenFeedback,
    CivicIssue,
    Dispute,
    IssueLocation,
    IssueStatusHistory,
    ResolutionEvidence,
    Role,
    User,
    UserProfile,
    UserRole,
    VerificationRecord,
)
from app.services import issue_state_service, storage_service

CAT_ROADS = "60000000-0000-0000-0000-000000000001"
REGION_WARD_W01 = "30000000-0000-0000-0000-000000000007"
REGION_STATE_TN = "30000000-0000-0000-0000-000000000002"
DEPT_ROADS = "50000000-0000-0000-0000-000000000001"
DEPT_WATER = "50000000-0000-0000-0000-000000000004"

DEMO_CITIZEN_ID = "a0000000-0000-0000-0000-000000000001"
DEMO_ROADS_OP_ID = "a0000000-0000-0000-0000-000000000002"
DEMO_ROADS_SUP_ID = "a0000000-0000-0000-0000-000000000003"
DEMO_DIST_ADMIN_ID = "a0000000-0000-0000-0000-000000000004"

CITIZEN_EMAIL = "citizen.demo@janasetu.local"
OPERATOR_EMAIL = "operator.demo@janasetu.local"
SUPERVISOR_EMAIL = "supervisor.demo@janasetu.local"
DISTRICT_EMAIL = "district.demo@janasetu.local"
PLATFORM_EMAIL = "platform.demo@janasetu.local"

OTHER_CITIZEN_EMAIL = "other.citizen.d10@janasetu.local"
WATER_SUP_EMAIL = "water.sup.d10@janasetu.local"


def _demo_headers(client, email: str) -> dict:
    resp = client.post("/api/v1/auth/demo-token", json={"email": email})
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def _ensure_extra_users(session) -> tuple[uuid.UUID, uuid.UUID]:
    """Create a second citizen and a water-department supervisor idempotently."""
    cit_role = session.query(Role).filter_by(code="citizen").one()
    sup_role = session.query(Role).filter_by(code="dept_supervisor").one()

    other_cit = session.query(User).filter_by(email=OTHER_CITIZEN_EMAIL).one_or_none()
    if other_cit is None:
        other_cit = User(
            id=uuid.UUID("b0000000-0000-0000-0000-000000000010"),
            email=OTHER_CITIZEN_EMAIL,
            is_active=True,
            is_demo_account=True,
        )
        session.add(other_cit)
        session.flush()
        session.add(UserProfile(user_id=other_cit.id, full_name="Second Demo Citizen"))
        session.add(UserRole(user_id=other_cit.id, role_id=cit_role.id, is_active=True))

    water_sup = session.query(User).filter_by(email=WATER_SUP_EMAIL).one_or_none()
    if water_sup is None:
        water_sup = User(
            id=uuid.UUID("b0000000-0000-0000-0000-000000000011"),
            email=WATER_SUP_EMAIL,
            is_active=True,
            is_demo_account=True,
        )
        session.add(water_sup)
        session.flush()
        session.add(UserProfile(user_id=water_sup.id, full_name="Water Demo Supervisor"))
        session.add(
            UserRole(
                user_id=water_sup.id,
                role_id=sup_role.id,
                department_id=uuid.UUID(DEPT_WATER),
                region_id=uuid.UUID(REGION_WARD_W01),
                is_active=True,
            )
        )

    session.commit()
    return other_cit.id, water_sup.id


def _seed_issue(
    session,
    *,
    ref_code: str,
    reporter_id: str = DEMO_CITIZEN_ID,
    department_id: str | None = DEPT_ROADS,
    region_id: str = REGION_WARD_W01,
    status: str = "resolved",
    with_evidence_and_verification: bool = False,
) -> tuple[CivicIssue, uuid.UUID | None, uuid.UUID | None]:
    iss = CivicIssue(
        reference_code=ref_code,
        reporter_id=uuid.UUID(reporter_id),
        category_id=uuid.UUID(CAT_ROADS),
        region_id=uuid.UUID(region_id),
        current_department_id=uuid.UUID(department_id) if department_id else None,
        assigned_operator_id=uuid.UUID(DEMO_ROADS_OP_ID),
        title="Pothole repair feedback test",
        description="Civic issue prepared for Day 10 feedback and dispute testing.",
        status=status,
        priority_level="medium",
        priority_score=45.0,
        priority_breakdown={"formula_version": "v2"},
        safety_hazard_flag=False,
        is_public=True,
        is_demo_data=True,
        submitted_at=datetime.now(timezone.utc),
        resolved_at=datetime.now(timezone.utc) if status in ("resolved", "closed") else None,
    )
    session.add(iss)
    session.flush()
    session.add(
        IssueLocation(
            issue_id=iss.id,
            latitude=11.016842,
            longitude=76.967418,
            public_lat=11.017,
            public_lng=76.967,
            location_source="map_pin",
        )
    )

    ev_id = None
    ver_id = None
    if with_evidence_and_verification:
        ev = ResolutionEvidence(
            issue_id=iss.id,
            submitted_by=uuid.UUID(DEMO_ROADS_OP_ID),
            storage_bucket=get_settings().storage_bucket_private,
            storage_path=f"resolution/{iss.id}/{uuid.uuid4().hex}.jpg",
            mime_type="image/jpeg",
            file_size_bytes=2048,
            sha256_hash="f" * 64,
            exif_metadata={"exif_present": False},
            cv_signals={"cv_analysis_status": "completed"},
            work_summary="Surface patched.",
            is_public_permitted=False,
        )
        session.add(ev)
        session.flush()
        ver = VerificationRecord(
            issue_id=iss.id,
            evidence_id=ev.id,
            verifier_id=uuid.UUID(DEMO_ROADS_SUP_ID),
            decision="approved",
            checklist_json={
                "location_matches_report": True,
                "work_appears_complete": True,
                "evidence_is_clear": True,
                "no_safety_hazard_remaining": True,
                "cv_advisory_reviewed": True,
            },
            remarks="Verified repair in field check.",
        )
        session.add(ver)
        session.flush()
        ev_id = ev.id
        ver_id = ver.id

    session.commit()
    return iss, ev_id, ver_id


def test_feedback_submission_validation_ownership_duplicate_and_audit(client) -> None:
    session = get_session_factory()()
    try:
        other_cit_id, _ = _ensure_extra_users(session)
        resolved_issue, _, ver_id = _seed_issue(
            session,
            ref_code="JS-CBE-2026-970001",
            status="resolved",
            with_evidence_and_verification=True,
        )
        pending_issue, _, _ = _seed_issue(
            session,
            ref_code="JS-CBE-2026-970002",
            status="pending_verification",
        )
        other_issue, _, _ = _seed_issue(
            session,
            ref_code="JS-CBE-2026-970003",
            reporter_id=str(other_cit_id),
            status="resolved",
        )
        resolved_id = resolved_issue.id
        pending_id = pending_issue.id
        other_id = other_issue.id
    finally:
        session.close()

    citizen = _demo_headers(client, CITIZEN_EMAIL)
    other_citizen = _demo_headers(client, OTHER_CITIZEN_EMAIL)

    # Unauthenticated rejected
    assert client.post(
        f"/api/v1/issues/{resolved_id}/feedback",
        json={"rating": 5, "is_satisfied": True},
    ).status_code == 401

    # Non-owner gets 404 (anti-enumeration)
    assert client.post(
        f"/api/v1/issues/{other_id}/feedback",
        headers=citizen,
        json={"rating": 4, "is_satisfied": True},
    ).status_code == 404

    # Invalid ratings & comment length rejected (422)
    assert client.post(
        f"/api/v1/issues/{resolved_id}/feedback",
        headers=citizen,
        json={"rating": 0, "is_satisfied": False},
    ).status_code == 422
    assert client.post(
        f"/api/v1/issues/{resolved_id}/feedback",
        headers=citizen,
        json={"rating": 6, "is_satisfied": True},
    ).status_code == 422
    assert client.post(
        f"/api/v1/issues/{resolved_id}/feedback",
        headers=citizen,
        json={"rating": 4, "comment": "x" * 2001},
    ).status_code == 422
    # Injected client user_id / feedback_type rejected
    assert client.post(
        f"/api/v1/issues/{resolved_id}/feedback",
        headers=citizen,
        json={"rating": 5, "user_id": DEMO_ROADS_OP_ID},
    ).status_code == 422
    assert client.post(
        f"/api/v1/issues/{resolved_id}/feedback",
        headers=citizen,
        json={"rating": 5, "feedback_type": "community"},
    ).status_code == 422

    # Ineligible status (pending_verification) blocked — cannot bypass Day 9 verification
    assert client.post(
        f"/api/v1/issues/{pending_id}/feedback",
        headers=citizen,
        json={"rating": 5, "is_satisfied": True, "confirm_closure": True},
    ).status_code == 409

    # Cannot close while dissatisfied
    assert client.post(
        f"/api/v1/issues/{resolved_id}/feedback",
        headers=citizen,
        json={"rating": 1, "is_satisfied": False, "confirm_closure": True},
    ).status_code == 400

    # Valid feedback with whitespace-only comment normalized to None; confirm_closure=True closes
    res = client.post(
        f"/api/v1/issues/{resolved_id}/feedback",
        headers=citizen,
        json={
            "rating": 5,
            "is_satisfied": True,
            "comment": "   ",
            "confirm_closure": True,
        },
    )
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["feedback"]["feedback_type"] == "reporter"
    assert body["feedback"]["rating"] == 5
    assert body["feedback"]["comment"] is None
    assert body["previous_issue_status"] == "resolved"
    assert body["new_issue_status"] == "closed"
    assert body["status_changed"] is True

    # Duplicate feedback rejected (409)
    dup = client.post(
        f"/api/v1/issues/{resolved_id}/feedback",
        headers=citizen,
        json={"rating": 4, "is_satisfied": True},
    )
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == "DUPLICATE_FEEDBACK"

    # Citizen retrieval isolation
    own_list = client.get(f"/api/v1/issues/{resolved_id}/feedback", headers=citizen)
    assert own_list.status_code == 200
    assert len(own_list.json()["items"]) == 1
    assert client.get(f"/api/v1/issues/{resolved_id}/feedback", headers=other_citizen).status_code == 404

    # Audit log written & verification record untouched
    session = get_session_factory()()
    try:
        audit = session.query(AuditLog).filter_by(action="issue.feedback_submitted", entity_id=uuid.UUID(body["feedback"]["id"])).one()
        assert audit.actor_id == uuid.UUID(DEMO_CITIZEN_ID)
        assert "comment" not in audit.summary_json
        assert audit.summary_json["confirmed_closure"] is True
        assert session.get(VerificationRecord, ver_id) is not None
    finally:
        session.close()


def test_dispute_lifecycle_scope_preservation_and_audit(client) -> None:
    session = get_session_factory()()
    try:
        other_cit_id, _ = _ensure_extra_users(session)
        resolved_issue, ev_id, ver_id = _seed_issue(
            session,
            ref_code="JS-CBE-2026-970010",
            status="resolved",
            with_evidence_and_verification=True,
        )
        submitted_issue, _, _ = _seed_issue(
            session,
            ref_code="JS-CBE-2026-970011",
            status="submitted",
        )
        state_level_issue, _, _ = _seed_issue(
            session,
            ref_code="JS-CBE-2026-970012",
            region_id=REGION_STATE_TN,
            department_id=None,
            status="resolved",
        )
        other_issue, _, _ = _seed_issue(
            session,
            ref_code="JS-CBE-2026-970013",
            reporter_id=str(other_cit_id),
            status="resolved",
        )
        iss_id = resolved_issue.id
        sub_id = submitted_issue.id
        state_id = state_level_issue.id
        other_id = other_issue.id
    finally:
        session.close()

    citizen = _demo_headers(client, CITIZEN_EMAIL)
    operator = _demo_headers(client, OPERATOR_EMAIL)
    roads_sup = _demo_headers(client, SUPERVISOR_EMAIL)
    water_sup = _demo_headers(client, WATER_SUP_EMAIL)
    district = _demo_headers(client, DISTRICT_EMAIL)
    platform = _demo_headers(client, PLATFORM_EMAIL)

    # Unauthenticated & non-owner rejected
    assert client.post(
        f"/api/v1/issues/{iss_id}/disputes",
        json={"reason_code": "not_fixed", "description": "The pothole is still completely open."},
    ).status_code == 401
    assert client.post(
        f"/api/v1/issues/{other_id}/disputes",
        headers=citizen,
        json={"reason_code": "not_fixed", "description": "Trying to dispute someone else issue."},
    ).status_code == 404

    # Validation checks: missing reason, invalid reason, short description
    assert client.post(
        f"/api/v1/issues/{iss_id}/disputes",
        headers=citizen,
        json={"description": "Missing reason code completely."},
    ).status_code == 422
    assert client.post(
        f"/api/v1/issues/{iss_id}/disputes",
        headers=citizen,
        json={"reason_code": "invalid_code", "description": "Bad reason code test string."},
    ).status_code == 422
    assert client.post(
        f"/api/v1/issues/{iss_id}/disputes",
        headers=citizen,
        json={"reason_code": "not_fixed", "description": "too short"},
    ).status_code == 422

    # Ineligible status blocked
    assert client.post(
        f"/api/v1/issues/{sub_id}/disputes",
        headers=citizen,
        json={"reason_code": "not_fixed", "description": "Issue was not even assigned yet."},
    ).status_code == 409

    # Valid dispute creation
    secret_desc = "Sensitive citizen description that must not copy into audit JSON."
    created = client.post(
        f"/api/v1/issues/{iss_id}/disputes",
        headers=citizen,
        json={"reason_code": "partial_fix", "description": secret_desc},
    )
    assert created.status_code == 201, created.text
    disp_id = created.json()["dispute"]["id"]
    assert created.json()["dispute"]["status"] == "open"
    assert created.json()["previous_issue_status"] == "resolved"
    assert created.json()["new_issue_status"] == "disputed"
    assert "reviewed_by" not in created.json()["dispute"]

    # Duplicate active dispute blocked (409)
    dup = client.post(
        f"/api/v1/issues/{iss_id}/disputes",
        headers=citizen,
        json={"reason_code": "not_fixed", "description": "Second dispute while first is active."},
    )
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == "ACTIVE_DISPUTE_EXISTS"

    # Unauthorized reviews rejected (403)
    review_url = f"/api/v1/gov/issues/{iss_id}/disputes/{disp_id}/review"
    for headers in (citizen, operator, platform):
        assert client.post(
            review_url,
            headers=headers,
            json={"decision": "under_review", "resolution_note": "Unauthorized attempt."},
        ).status_code == 403

    # Platform admin blocked from dispute queue
    assert client.get("/api/v1/gov/disputes", headers=platform).status_code == 403
    assert client.get(f"/api/v1/gov/issues/{iss_id}/disputes", headers=platform).status_code == 403

    # Cross-department & cross-region scope enforcement
    assert client.get(f"/api/v1/gov/issues/{iss_id}/disputes", headers=water_sup).status_code == 404
    assert client.post(
        review_url,
        headers=water_sup,
        json={"decision": "under_review", "resolution_note": "Wrong department."},
    ).status_code == 404
    water_queue = client.get("/api/v1/gov/disputes", headers=water_sup)
    assert water_queue.status_code == 200
    assert all(d["issue_id"] != str(iss_id) for d in water_queue.json()["items"])

    # Roads supervisor sees the dispute; invalid decision rejected
    roads_queue = client.get("/api/v1/gov/disputes?status=open", headers=roads_sup)
    assert roads_queue.status_code == 200
    assert any(d["id"] == disp_id for d in roads_queue.json()["items"])
    assert client.post(
        review_url,
        headers=roads_sup,
        json={"decision": "auto_resolve", "resolution_note": "Not allowed."},
    ).status_code == 422

    # Move open -> under_review (issue stays disputed)
    step1 = client.post(
        review_url,
        headers=roads_sup,
        json={"decision": "under_review", "resolution_note": "Assigned inspector for site check."},
    )
    assert step1.status_code == 200, step1.text
    assert step1.json()["dispute"]["status"] == "under_review"
    assert step1.json()["new_issue_status"] == "disputed"

    # under_review -> under_review rejected (409)
    assert client.post(
        review_url,
        headers=roads_sup,
        json={"decision": "under_review", "resolution_note": "Duplicate under_review step."},
    ).status_code == 409

    # Upheld -> issue transitions disputed -> reopened; district admin authorized
    step2 = client.post(
        review_url,
        headers=district,
        json={"decision": "upheld_reopened", "resolution_note": "Confirmed edge patch still cracked."},
    )
    assert step2.status_code == 200, step2.text
    assert step2.json()["dispute"]["status"] == "upheld_reopened"
    assert step2.json()["dispute"]["resolved_at"] is not None
    assert step2.json()["previous_issue_status"] == "disputed"
    assert step2.json()["new_issue_status"] == "reopened"

    # Cannot re-review finalized dispute (409)
    assert client.post(
        review_url,
        headers=roads_sup,
        json={"decision": "dismissed", "resolution_note": "Trying to flip finalized decision."},
    ).status_code == 409

    # Citizen dispute history preserves full record
    cit_hist = client.get(f"/api/v1/issues/{iss_id}/disputes", headers=citizen)
    assert cit_hist.status_code == 200
    assert cit_hist.json()["items"][0]["status"] == "upheld_reopened"
    assert "reviewed_by" not in cit_hist.json()["items"][0]

    # Verify old evidence, verification record, and clean audits remain intact
    session = get_session_factory()()
    try:
        assert session.get(ResolutionEvidence, ev_id) is not None
        assert session.get(VerificationRecord, ver_id) is not None
        create_audit = session.query(AuditLog).filter_by(action="dispute.created", entity_id=uuid.UUID(disp_id)).one()
        assert secret_desc not in str(create_audit.summary_json)
        assert session.query(AuditLog).filter_by(action="dispute.reviewed", entity_id=uuid.UUID(disp_id)).count() == 1
        assert session.query(AuditLog).filter_by(action="dispute.decision_recorded", entity_id=uuid.UUID(disp_id)).count() == 1
        # State-level unassigned issue is out of scope for Coimbatore district_admin
        assert client.get(f"/api/v1/gov/issues/{state_id}/disputes", headers=district).status_code == 404
    finally:
        session.close()


def test_dispute_dismissed_and_atomic_rollback(client, monkeypatch: pytest.MonkeyPatch) -> None:
    session = get_session_factory()()
    try:
        iss_dismiss, _, _ = _seed_issue(
            session,
            ref_code="JS-CBE-2026-970020",
            status="pending_verification",
        )
        iss_rollback, _, _ = _seed_issue(
            session,
            ref_code="JS-CBE-2026-970021",
            status="resolved",
        )
        dismiss_id = iss_dismiss.id
        rollback_id = iss_rollback.id
    finally:
        session.close()

    citizen = _demo_headers(client, CITIZEN_EMAIL)
    roads_sup = _demo_headers(client, SUPERVISOR_EMAIL)

    # Dispute on pending_verification -> disputed, then dismissed -> closed
    d_res = client.post(
        f"/api/v1/issues/{dismiss_id}/disputes",
        headers=citizen,
        json={"reason_code": "unclear_evidence", "description": "Photo angle was very unclear at night."},
    )
    assert d_res.status_code == 201
    disp_id = d_res.json()["dispute"]["id"]

    rev = client.post(
        f"/api/v1/gov/issues/{dismiss_id}/disputes/{disp_id}/review",
        headers=roads_sup,
        json={"decision": "dismissed", "resolution_note": "Verified on-site; repair is complete."},
    )
    assert rev.status_code == 200
    assert rev.json()["dispute"]["status"] == "dismissed"
    assert rev.json()["new_issue_status"] == "closed"

    # Simulate failure inside reporter state transition -> dispute MUST roll back atomically
    def boom(*args, **kwargs):
        raise RuntimeError("simulated DB failure")

    monkeypatch.setattr(issue_state_service, "transition_issue_status_by_reporter", boom)
    fail_res = client.post(
        f"/api/v1/issues/{rollback_id}/disputes",
        headers=citizen,
        json={"reason_code": "not_fixed", "description": "Rollback check dispute description text."},
    )
    assert fail_res.status_code == 500

    session = get_session_factory()()
    try:
        assert session.query(Dispute).filter_by(issue_id=rollback_id).count() == 0
        assert session.get(CivicIssue, rollback_id).status == "resolved"
        assert session.query(IssueStatusHistory).filter_by(issue_id=rollback_id).count() == 0
        assert session.query(CitizenFeedback).filter_by(issue_id=rollback_id).count() == 0
    finally:
        session.close()


def test_full_dispute_reopen_and_reverify_preserves_history(
    client, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Day 10 verification gate: full dispute -> reopen -> new evidence -> re-verify loop."""
    uploads: list[tuple[str, str, int, str]] = []

    def fake_upload(bucket: str, object_path: str, content: bytes, content_type: str) -> None:
        uploads.append((bucket, object_path, len(content), content_type))

    def fake_delete(bucket: str, object_path: str) -> bool:
        raise AssertionError("Historical evidence must never be deleted during re-verification!")

    monkeypatch.setattr(storage_service, "upload_private_object", fake_upload)
    monkeypatch.setattr(storage_service, "delete_private_object", fake_delete)

    session = get_session_factory()()
    try:
        iss, ev1_id, ver1_id = _seed_issue(
            session,
            ref_code="JS-CBE-2026-970030",
            status="resolved",
            with_evidence_and_verification=True,
        )
        ev1_hash = session.get(ResolutionEvidence, ev1_id).sha256_hash
        iss_id = iss.id
    finally:
        session.close()

    citizen = _demo_headers(client, CITIZEN_EMAIL)
    operator = _demo_headers(client, OPERATOR_EMAIL)
    supervisor = _demo_headers(client, SUPERVISOR_EMAIL)
    district = _demo_headers(client, DISTRICT_EMAIL)

    # 1. Citizen raises a dispute on the previously verified & resolved issue
    disp_res = client.post(
        f"/api/v1/issues/{iss_id}/disputes",
        headers=citizen,
        json={
            "reason_code": "partial_fix",
            "description": "Edge of the pothole patch reopened after light rain.",
        },
    )
    assert disp_res.status_code == 201, disp_res.text
    disp_id = disp_res.json()["dispute"]["id"]
    assert disp_res.json()["new_issue_status"] == "disputed"

    # 2. Supervisor reviews & upholds dispute -> reopened
    rev_res = client.post(
        f"/api/v1/gov/issues/{iss_id}/disputes/{disp_id}/review",
        headers=supervisor,
        json={
            "decision": "upheld_reopened",
            "resolution_note": "Confirmed edge crack on follow-up inspection; reopening.",
        },
    )
    assert rev_res.status_code == 200, rev_res.text
    assert rev_res.json()["dispute"]["status"] == "upheld_reopened"
    assert rev_res.json()["new_issue_status"] == "reopened"

    # 3. Verify original evidence & verification remain intact before rework
    session = get_session_factory()()
    try:
        assert session.get(ResolutionEvidence, ev1_id).sha256_hash == ev1_hash
        assert session.get(VerificationRecord, ver1_id).decision == "approved"
    finally:
        session.close()

    # 4. Move reopened -> in_progress using canonical state machine
    to_prog = client.post(
        f"/api/v1/gov/issues/{iss_id}/status",
        headers=supervisor,
        json={
            "to_status": "in_progress",
            "public_note": "Rework crew scheduled for full edge sealing.",
        },
    )
    assert to_prog.status_code == 200, to_prog.text
    assert to_prog.json()["to_status"] == "in_progress"

    # 5. Operator uploads new resolution evidence (mocked private Storage)
    buf = BytesIO()
    Image.new("RGB", (64, 48), color=(40, 120, 180)).save(buf, format="JPEG")
    img_bytes = buf.getvalue()
    expected_ev2_hash = hashlib.sha256(img_bytes).hexdigest()

    ev2_res = client.post(
        f"/api/v1/gov/issues/{iss_id}/evidence",
        headers=operator,
        files={"file": ("rework_after.jpg", img_bytes, "image/jpeg")},
        data={"work_summary": "Excavated and resealed entire pothole perimeter."},
    )
    assert ev2_res.status_code == 201, ev2_res.text
    ev2_id = uuid.UUID(ev2_res.json()["id"])
    assert len(uploads) == 1
    assert ev2_id != ev1_id
    assert ev2_res.json()["sha256_hash"] == expected_ev2_hash

    # 6. Move in_progress -> pending_verification
    to_pend = client.post(
        f"/api/v1/gov/issues/{iss_id}/status",
        headers=operator,
        json={
            "to_status": "pending_verification",
            "public_note": "Rework complete; awaiting independent verification.",
        },
    )
    assert to_pend.status_code == 200, to_pend.text
    assert to_pend.json()["to_status"] == "pending_verification"

    # 7. Anti-self-verification still blocks uploader (403)
    checklist = {
        "location_matches_report": True,
        "work_appears_complete": True,
        "evidence_is_clear": True,
        "no_safety_hazard_remaining": True,
        "cv_advisory_reviewed": True,
    }
    self_ver = client.post(
        f"/api/v1/gov/issues/{iss_id}/verify",
        headers=operator,
        json={
            "evidence_id": str(ev2_id),
            "decision": "approved",
            "remarks": "Attempting self verification after rework.",
            "checklist_json": checklist,
        },
    )
    assert self_ver.status_code == 403

    # 8. Independent verifier (district admin) approves new evidence -> resolved
    ver2_res = client.post(
        f"/api/v1/gov/issues/{iss_id}/verify",
        headers=district,
        json={
            "evidence_id": str(ev2_id),
            "decision": "approved",
            "remarks": "Independent post-rework inspection confirms flush seal.",
            "checklist_json": checklist,
        },
    )
    assert ver2_res.status_code == 201, ver2_res.text
    ver2_id = uuid.UUID(ver2_res.json()["verification"]["id"])
    assert ver2_res.json()["previous_status"] == "pending_verification"
    assert ver2_res.json()["new_status"] == "resolved"

    # 9. Verify BOTH old and new evidence, BOTH verifications, and original dispute remain intact
    ev_list = client.get(f"/api/v1/gov/issues/{iss_id}/evidence", headers=supervisor)
    assert ev_list.status_code == 200
    ev_ids = {item["id"] for item in ev_list.json()["items"]}
    assert ev_ids == {str(ev1_id), str(ev2_id)}

    ver_list = client.get(f"/api/v1/gov/issues/{iss_id}/verifications", headers=supervisor)
    assert ver_list.status_code == 200
    ver_ids = {item["id"] for item in ver_list.json()["items"]}
    assert ver_ids == {str(ver1_id), str(ver2_id)}

    disp_hist = client.get(f"/api/v1/gov/issues/{iss_id}/disputes", headers=supervisor)
    assert disp_hist.status_code == 200
    assert len(disp_hist.json()["items"]) == 1
    assert disp_hist.json()["items"][0]["id"] == disp_id
    assert disp_hist.json()["items"][0]["status"] == "upheld_reopened"
    assert disp_hist.json()["items"][0]["resolved_at"] is not None

    session = get_session_factory()()
    try:
        assert session.get(CivicIssue, iss_id).status == "resolved"
        assert session.get(ResolutionEvidence, ev1_id).sha256_hash == ev1_hash
        assert session.get(ResolutionEvidence, ev2_id).sha256_hash == expected_ev2_hash
        assert session.get(VerificationRecord, ver1_id).evidence_id == ev1_id
        assert session.get(VerificationRecord, ver2_id).evidence_id == ev2_id
    finally:
        session.close()
