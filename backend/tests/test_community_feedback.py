"""Day 10 Task 2 tests: Independent Community Feedback System."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

import pytest

from app.core.config import get_settings
from app.core.database import get_session_factory
from app.models.entities import (
    AuditLog,
    CitizenFeedback,
    CivicIssue,
    Dispute,
    IssueLocation,
    ResolutionEvidence,
    Role,
    User,
    UserProfile,
    UserRole,
    VerificationRecord,
)
from app.services import feedback_dispute_service

CAT_ROADS = "60000000-0000-0000-0000-000000000001"
REGION_WARD_W01 = "30000000-0000-0000-0000-000000000007"
DEPT_ROADS = "50000000-0000-0000-0000-000000000001"

DEMO_CITIZEN_ID = "a0000000-0000-0000-0000-000000000001"
DEMO_ROADS_OP_ID = "a0000000-0000-0000-0000-000000000002"
DEMO_ROADS_SUP_ID = "a0000000-0000-0000-0000-000000000003"

REPORTER_EMAIL = "citizen.demo@janasetu.local"
OPERATOR_EMAIL = "operator.demo@janasetu.local"
SUPERVISOR_EMAIL = "supervisor.demo@janasetu.local"
DISTRICT_EMAIL = "district.demo@janasetu.local"
PLATFORM_EMAIL = "platform.demo@janasetu.local"

COMM_A_EMAIL = "comm.a.d10t2@janasetu.local"
COMM_B_EMAIL = "comm.b.d10t2@janasetu.local"


def _demo_headers(client, email: str) -> dict:
    resp = client.post("/api/v1/auth/demo-token", json={"email": email})
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def _ensure_community_citizens(session) -> tuple[uuid.UUID, uuid.UUID]:
    cit_role = session.query(Role).filter_by(code="citizen").one()
    ids: list[uuid.UUID] = []
    for uid, email, name in (
        ("c0000000-0000-0000-0000-000000000001", COMM_A_EMAIL, "Community Citizen A"),
        ("c0000000-0000-0000-0000-000000000002", COMM_B_EMAIL, "Community Citizen B"),
    ):
        u = session.query(User).filter_by(email=email).one_or_none()
        if u is None:
            u = User(
                id=uuid.UUID(uid),
                email=email,
                is_active=True,
                is_demo_account=True,
            )
            session.add(u)
            session.flush()
            session.add(UserProfile(user_id=u.id, full_name=name, phone="9000000000"))
            session.add(UserRole(user_id=u.id, role_id=cit_role.id, is_active=True))
        ids.append(u.id)
    session.commit()
    return ids[0], ids[1]


def _seed_issue(
    session,
    *,
    ref_code: str,
    status: str = "resolved",
    is_public: bool = True,
    with_ver_and_dispute: bool = False,
) -> tuple[CivicIssue, uuid.UUID | None, uuid.UUID | None]:
    iss = CivicIssue(
        reference_code=ref_code,
        reporter_id=uuid.UUID(DEMO_CITIZEN_ID),
        category_id=uuid.UUID(CAT_ROADS),
        region_id=uuid.UUID(REGION_WARD_W01),
        current_department_id=uuid.UUID(DEPT_ROADS),
        assigned_operator_id=uuid.UUID(DEMO_ROADS_OP_ID),
        title="Public resolved road issue",
        description="Issue seeded for independent community feedback tests.",
        status=status,
        priority_level="medium",
        priority_score=45.0,
        priority_breakdown={"formula_version": "v2"},
        safety_hazard_flag=False,
        is_public=is_public,
        is_demo_data=True,
        submitted_at=datetime.now(timezone.utc),
        resolved_at=datetime.now(timezone.utc) if status in ("resolved", "closed") else None,
        closed_at=datetime.now(timezone.utc) if status == "closed" else None,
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

    ver_id = None
    disp_id = None
    if with_ver_and_dispute:
        ev = ResolutionEvidence(
            issue_id=iss.id,
            submitted_by=uuid.UUID(DEMO_ROADS_OP_ID),
            storage_bucket=get_settings().storage_bucket_private,
            storage_path=f"resolution/{iss.id}/{uuid.uuid4().hex}.jpg",
            mime_type="image/jpeg",
            file_size_bytes=2048,
            sha256_hash="e" * 64,
            exif_metadata={"exif_present": False},
            cv_signals={"cv_analysis_status": "completed"},
            work_summary="Patched road.",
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
            remarks="Verified repair.",
        )
        session.add(ver)
        disp = Dispute(
            issue_id=iss.id,
            raised_by=uuid.UUID(DEMO_CITIZEN_ID),
            reason_code="partial_fix",
            description="Historical resolved dispute for regression check.",
            status="dismissed",
            reviewed_by=uuid.UUID(DEMO_ROADS_SUP_ID),
            resolution_note="Checked on-site.",
            resolved_at=datetime.now(timezone.utc),
        )
        session.add(disp)
        session.flush()
        ver_id = ver.id
        disp_id = disp.id

    session.commit()
    return iss, ver_id, disp_id


def test_community_feedback_auth_validation_and_eligibility(client) -> None:
    session = get_session_factory()()
    try:
        _ensure_community_citizens(session)
        resolved_pub, _, _ = _seed_issue(session, ref_code="JS-CBE-2026-980001", status="resolved", is_public=True)
        closed_pub, _, _ = _seed_issue(session, ref_code="JS-CBE-2026-980002", status="closed", is_public=True)
        private_res, _, _ = _seed_issue(session, ref_code="JS-CBE-2026-980003", status="resolved", is_public=False)
        unresolved, _, _ = _seed_issue(session, ref_code="JS-CBE-2026-980004", status="in_progress", is_public=True)
        pending_ver, _, _ = _seed_issue(session, ref_code="JS-CBE-2026-980005", status="pending_verification", is_public=True)
        res_id, closed_id, priv_id = resolved_pub.id, closed_pub.id, private_res.id
        unres_id, pend_id = unresolved.id, pending_ver.id
    finally:
        session.close()

    reporter = _demo_headers(client, REPORTER_EMAIL)
    comm_a = _demo_headers(client, COMM_A_EMAIL)
    operator = _demo_headers(client, OPERATOR_EMAIL)
    supervisor = _demo_headers(client, SUPERVISOR_EMAIL)
    district = _demo_headers(client, DISTRICT_EMAIL)
    platform = _demo_headers(client, PLATFORM_EMAIL)

    # 2. Unauthenticated rejected (401)
    assert client.post(
        f"/api/v1/issues/{res_id}/community-feedback",
        json={"rating": 4, "is_satisfied": True},
    ).status_code == 401
    assert client.get(f"/api/v1/issues/{res_id}/community-feedback").status_code == 401

    # 3. Non-citizen roles rejected (403)
    for headers in (operator, supervisor, district, platform):
        assert client.post(
            f"/api/v1/issues/{res_id}/community-feedback",
            headers=headers,
            json={"rating": 4, "is_satisfied": True},
        ).status_code == 403
        assert client.get(
            f"/api/v1/issues/{res_id}/community-feedback",
            headers=headers,
        ).status_code == 403

    # Original reporter blocked from independent community feedback on own issue (403)
    self_fb = client.post(
        f"/api/v1/issues/{res_id}/community-feedback",
        headers=reporter,
        json={"rating": 5, "is_satisfied": True},
    )
    assert self_fb.status_code == 403
    assert self_fb.json()["error"]["code"] == "FORBIDDEN_SELF_COMMUNITY_FEEDBACK"

    # 5–10. Strict validation checks (422)
    for bad_payload in (
        {"rating": 5, "feedback_type": "reporter"},
        {"rating": 5, "user_id": DEMO_CITIZEN_ID},
        {"rating": 5, "confirm_closure": True},
        {"rating": 0, "is_satisfied": False},
        {"rating": 6, "is_satisfied": True},
        {"rating": 4, "comment": "x" * 2001},
        {"comment": "Only a comment without rating or satisfaction"},
        {},
    ):
        assert client.post(
            f"/api/v1/issues/{res_id}/community-feedback",
            headers=comm_a,
            json=bad_payload,
        ).status_code == 422, f"Expected 422 for {bad_payload}"

    # Nonexistent & private issues return 404 (anti-enumeration)
    assert client.post(
        f"/api/v1/issues/{uuid.uuid4()}/community-feedback",
        headers=comm_a,
        json={"rating": 4, "is_satisfied": True},
    ).status_code == 404
    assert client.post(
        f"/api/v1/issues/{priv_id}/community-feedback",
        headers=comm_a,
        json={"rating": 4, "is_satisfied": True},
    ).status_code == 404
    assert client.get(f"/api/v1/issues/{priv_id}/community-feedback", headers=comm_a).status_code == 404

    # 11–12. Unresolved & pending_verification rejected (409)
    for bad_id in (unres_id, pend_id):
        assert client.post(
            f"/api/v1/issues/{bad_id}/community-feedback",
            headers=comm_a,
            json={"rating": 4, "is_satisfied": True},
        ).status_code == 409
        assert client.get(
            f"/api/v1/issues/{bad_id}/community-feedback",
            headers=comm_a,
        ).status_code == 409

    # 14 & 20. Empty list on eligible closed issue, then acceptance on closed issue
    empty = client.get(f"/api/v1/issues/{closed_id}/community-feedback", headers=comm_a)
    assert empty.status_code == 200
    assert empty.json()["items"] == []
    assert empty.json()["summary"] == {
        "total_count": 0,
        "average_rating": None,
        "satisfied_count": 0,
        "dissatisfied_count": 0,
    }

    closed_post = client.post(
        f"/api/v1/issues/{closed_id}/community-feedback",
        headers=comm_a,
        json={"rating": 4, "is_satisfied": True, "comment": "   "},
    )
    assert closed_post.status_code == 201
    assert closed_post.json()["feedback"]["feedback_type"] == "community"
    assert closed_post.json()["feedback"]["comment"] is None
    assert closed_post.json()["issue_status"] == "closed"


def test_community_feedback_independence_privacy_audit_and_immutability(client) -> None:
    session = get_session_factory()()
    try:
        comm_a_id, _ = _ensure_community_citizens(session)
        iss, ver_id, disp_id = _seed_issue(
            session,
            ref_code="JS-CBE-2026-980010",
            status="resolved",
            is_public=True,
            with_ver_and_dispute=True,
        )
        iss_id = iss.id
    finally:
        session.close()

    reporter = _demo_headers(client, REPORTER_EMAIL)
    comm_a = _demo_headers(client, COMM_A_EMAIL)
    comm_b = _demo_headers(client, COMM_B_EMAIL)

    # 16. Reporter submits reporter feedback first — must NOT block community feedback
    rep_res = client.post(
        f"/api/v1/issues/{iss_id}/feedback",
        headers=reporter,
        json={"rating": 5, "is_satisfied": True, "comment": "Reporter note stays private from community list."},
    )
    assert rep_res.status_code == 201
    rep_fb_id = rep_res.json()["feedback"]["id"]

    # 1 & 13. Community citizen A submits community feedback on resolved public issue
    secret_comment = "Community observation text that must stay out of audit JSON."
    a_res = client.post(
        f"/api/v1/issues/{iss_id}/community-feedback",
        headers=comm_a,
        json={"rating": 4, "is_satisfied": True, "comment": secret_comment},
    )
    assert a_res.status_code == 201, a_res.text
    a_body = a_res.json()
    assert a_body["feedback"]["feedback_type"] == "community"
    assert a_body["issue_status"] == "resolved"
    a_fb_id = a_body["feedback"]["id"]

    # 15. Duplicate community feedback rejected with specific 409 code
    dup = client.post(
        f"/api/v1/issues/{iss_id}/community-feedback",
        headers=comm_a,
        json={"rating": 3, "is_satisfied": False},
    )
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == "DUPLICATE_COMMUNITY_FEEDBACK"

    # Community citizen B submits second independent rating
    b_res = client.post(
        f"/api/v1/issues/{iss_id}/community-feedback",
        headers=comm_b,
        json={"rating": 2, "is_satisfied": False, "comment": "Edges still uneven near kerb."},
    )
    assert b_res.status_code == 201

    # 17–19. Retrieval returns community records ONLY, zero PII / user UUIDs, accurate aggregates
    listed = client.get(f"/api/v1/issues/{iss_id}/community-feedback", headers=comm_a)
    assert listed.status_code == 200
    payload = listed.json()
    assert payload["summary"] == {
        "total_count": 2,
        "average_rating": 3.0,
        "satisfied_count": 1,
        "dissatisfied_count": 1,
    }
    assert len(payload["items"]) == 2
    for item in payload["items"]:
        assert item["feedback_type"] == "community"
        assert item["id"] != rep_fb_id
        for forbidden_key in ("user_id", "email", "phone", "full_name", "submitted_by"):
            assert forbidden_key not in item
    assert str(comm_a_id) not in str(payload)
    assert "9000000000" not in str(payload)
    assert "Community Citizen A" not in str(payload)
    assert "Reporter note stays private" not in str(payload)

    # 21–25. Audit log created without raw comment; issue/verification/dispute/reporter unchanged
    session = get_session_factory()()
    try:
        audit = (
            session.query(AuditLog)
            .filter_by(action="issue.community_feedback_submitted", entity_id=uuid.UUID(a_fb_id))
            .one()
        )
        assert audit.summary_json["feedback_type"] == "community"
        assert audit.summary_json["has_comment"] is True
        assert audit.summary_json["comment_length"] == len(secret_comment)
        assert secret_comment not in str(audit.summary_json)

        assert session.get(CivicIssue, iss_id).status == "resolved"
        assert session.get(VerificationRecord, ver_id).decision == "approved"
        assert session.get(Dispute, disp_id).status == "dismissed"
        assert session.get(CitizenFeedback, uuid.UUID(rep_fb_id)).feedback_type == "reporter"
    finally:
        session.close()


def test_community_feedback_atomic_rollback(client, monkeypatch: pytest.MonkeyPatch) -> None:
    session = get_session_factory()()
    try:
        _ensure_community_citizens(session)
        iss, _, _ = _seed_issue(session, ref_code="JS-CBE-2026-980020", status="resolved", is_public=True)
        iss_id = iss.id
    finally:
        session.close()

    comm_a = _demo_headers(client, COMM_A_EMAIL)

    def boom(*args, **kwargs):
        raise RuntimeError("simulated audit failure")

    monkeypatch.setattr(feedback_dispute_service, "AuditLog", boom)
    res = client.post(
        f"/api/v1/issues/{iss_id}/community-feedback",
        headers=comm_a,
        json={"rating": 5, "is_satisfied": True, "comment": "Should roll back cleanly."},
    )
    assert res.status_code == 500

    session = get_session_factory()()
    try:
        assert session.query(CitizenFeedback).filter_by(issue_id=iss_id).count() == 0
    finally:
        session.close()
