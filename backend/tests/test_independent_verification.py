"""Day 9 Task 4 tests: independent human verification, rollback, audit & history."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

import pytest

from app.core.config import get_settings
from app.core.database import get_session_factory
from app.models.entities import (
    AdministrativeRegion,
    AuditLog,
    CivicIssue,
    IssueLocation,
    ResolutionEvidence,
    VerificationRecord,
)
from app.services import issue_state_service, storage_service

CAT_ROADS = "60000000-0000-0000-0000-000000000001"
CAT_WATER = "60000000-0000-0000-0000-000000000003"
REGION_INDIA = "30000000-0000-0000-0000-000000000001"
REGION_WARD_W01 = "30000000-0000-0000-0000-000000000007"
DEPT_ROADS = "50000000-0000-0000-0000-000000000001"
DEPT_WATER = "50000000-0000-0000-0000-000000000004"
DEMO_CITIZEN_ID = "a0000000-0000-0000-0000-000000000001"
DEMO_ROADS_OP_ID = "a0000000-0000-0000-0000-000000000002"
DEMO_ROADS_SUP_ID = "a0000000-0000-0000-0000-000000000003"
DEMO_DIST_ADMIN_ID = "a0000000-0000-0000-0000-000000000004"

VALID_CHECKLIST = {
    "location_matches_report": True,
    "work_appears_complete": True,
    "evidence_is_clear": True,
    "no_safety_hazard_remaining": True,
    "cv_advisory_reviewed": True,
}


def _demo_headers(client, email: str) -> dict:
    tok = client.post("/api/v1/auth/demo-token", json={"email": email}).json()["access_token"]
    return {"Authorization": f"Bearer {tok}"}


def _seed_issue_with_evidence(
    session,
    *,
    ref_code: str,
    submitted_by: str = DEMO_ROADS_OP_ID,
    department_id: str | None = DEPT_ROADS,
    region_id: str = REGION_WARD_W01,
    category_id: str = CAT_ROADS,
    status: str = "pending_verification",
    cv_signals: dict | None = None,
) -> tuple[CivicIssue, ResolutionEvidence]:
    iss = CivicIssue(
        reference_code=ref_code,
        reporter_id=uuid.UUID(DEMO_CITIZEN_ID),
        category_id=uuid.UUID(category_id),
        region_id=uuid.UUID(region_id),
        current_department_id=uuid.UUID(department_id) if department_id else None,
        assigned_operator_id=uuid.UUID(DEMO_ROADS_OP_ID),
        title="Road patch pending verification",
        description="Issue ready for independent supervisor verification testing.",
        status=status,
        priority_level="medium",
        priority_score=45.0,
        priority_breakdown={"formula_version": "v2"},
        safety_hazard_flag=False,
        is_public=True,
        is_demo_data=True,
        submitted_at=datetime.now(timezone.utc),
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
    ev = ResolutionEvidence(
        issue_id=iss.id,
        submitted_by=uuid.UUID(submitted_by),
        storage_bucket=get_settings().storage_bucket_private,
        storage_path=f"resolution/{iss.id}/{uuid.uuid4().hex}.jpg",
        mime_type="image/jpeg",
        file_size_bytes=4096,
        sha256_hash="a" * 64,
        exif_metadata={"exif_present": False},
        cv_signals=cv_signals or {"cv_analysis_status": "completed", "blur_advisory": "possibly_blurry"},
        work_summary="Completed cold-mix patch.",
        is_public_permitted=False,
    )
    session.add(ev)
    session.commit()
    return iss, ev


def test_independent_approval_needs_rework_rejected_and_history(
    client, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Ensure ZERO Storage uploads or deletions occur during verification
    def forbid_storage(*args, **kwargs):
        raise AssertionError("Verification must never touch Storage!")

    monkeypatch.setattr(storage_service, "upload_private_object", forbid_storage)
    monkeypatch.setattr(storage_service, "delete_private_object", forbid_storage)

    session = get_session_factory()()
    try:
        iss, ev1 = _seed_issue_with_evidence(
            session,
            ref_code="JS-CBE-2026-960001",
            submitted_by=DEMO_ROADS_OP_ID,
            status="pending_verification",
            # Even with blurry/warning CV signals, human verifier remains authoritative
            cv_signals={"cv_analysis_status": "completed", "blur_advisory": "possibly_blurry", "blank_image_suspected": True},
        )
        issue_id, ev1_id = str(iss.id), str(ev1.id)
    finally:
        session.close()

    sup_hdr = _demo_headers(client, "supervisor.demo@janasetu.local")

    # 1. Needs rework -> in_progress (record preserved)
    r_rw = client.post(
        f"/api/v1/gov/issues/{issue_id}/verify",
        headers=sup_hdr,
        json={
            "evidence_id": ev1_id,
            "decision": "needs_rework",
            "remarks": "Please upload a clearer daylight photo showing full lane.",
            "checklist_json": {**VALID_CHECKLIST, "evidence_is_clear": False},
        },
    )
    assert r_rw.status_code == 201
    assert r_rw.json()["verification"]["decision"] == "needs_rework"
    assert r_rw.json()["previous_status"] == "pending_verification"
    assert r_rw.json()["new_status"] == "in_progress"

    # Put back to pending_verification for next attempt
    session = get_session_factory()()
    try:
        session.get(CivicIssue, uuid.UUID(issue_id)).status = "pending_verification"
        session.commit()
    finally:
        session.close()

    # 2. Rejected -> in_progress (record preserved)
    r_rej = client.post(
        f"/api/v1/gov/issues/{issue_id}/verify",
        headers=sup_hdr,
        json={
            "evidence_id": ev1_id,
            "decision": "rejected",
            "remarks": "Photo does not show the reported pothole corner.",
            "checklist_json": {**VALID_CHECKLIST, "location_matches_report": False},
        },
    )
    assert r_rej.status_code == 201
    assert r_rej.json()["verification"]["decision"] == "rejected"
    assert r_rej.json()["new_status"] == "in_progress"

    # Put back to pending_verification for independent approval
    session = get_session_factory()()
    try:
        session.get(CivicIssue, uuid.UUID(issue_id)).status = "pending_verification"
        session.commit()
    finally:
        session.close()

    # 3. Approved -> resolved (despite advisory CV warning — human decides!)
    r_ok = client.post(
        f"/api/v1/gov/issues/{issue_id}/verify",
        headers=sup_hdr,
        json={
            "evidence_id": ev1_id,
            "decision": "approved",
            "remarks": "Verified in person alongside photo; surface level and safe.",
            "checklist_json": VALID_CHECKLIST,
        },
    )
    assert r_ok.status_code == 201
    ob = r_ok.json()
    assert ob["verification"]["decision"] == "approved"
    assert ob["verification"]["verifier_id"] == DEMO_ROADS_SUP_ID
    assert ob["new_status"] == "resolved"
    assert "storage_path" not in r_ok.text

    # History preserves all 3 sequential attempts in order
    r_hist = client.get(f"/api/v1/gov/issues/{issue_id}/verifications", headers=sup_hdr)
    assert r_hist.status_code == 200
    decisions = [item["decision"] for item in r_hist.json()["items"]]
    assert decisions == ["needs_rework", "rejected", "approved"]
    assert "storage_path" not in r_hist.text

    # Audit logs recorded without storage paths; evidence row untouched
    session = get_session_factory()()
    try:
        audits = (
            session.query(AuditLog)
            .filter(AuditLog.action == "issue.verification_recorded")
            .all()
        )
        assert len(audits) == 3
        for a in audits:
            assert "storage_path" not in a.summary_json
            assert "storage_bucket" not in a.summary_json
            assert a.summary_json["verifier_role"] == "dept_supervisor"
        ev_row = session.get(ResolutionEvidence, uuid.UUID(ev1_id))
        assert ev_row is not None and ev_row.work_summary == "Completed cold-mix patch."
    finally:
        session.close()


def test_self_verification_rbac_and_scope_enforcement(client) -> None:
    session = get_session_factory()()
    try:
        other_state = AdministrativeRegion(
            id=uuid.uuid4(),
            parent_region_id=uuid.UUID(REGION_INDIA),
            region_type="state",
            code="IN-AP",
            name_en="Andhra Pradesh",
            is_pilot_region=False,
            is_simulated=True,
        )
        session.add(other_state)
        session.flush()

        # Supervisor uploaded own evidence -> cannot self-verify!
        iss_self, ev_self = _seed_issue_with_evidence(
            session,
            ref_code="JS-CBE-2026-960010",
            submitted_by=DEMO_ROADS_SUP_ID,
            status="pending_verification",
        )
        # Water dept issue (cross-dept for Roads supervisor)
        iss_water, ev_water = _seed_issue_with_evidence(
            session,
            ref_code="JS-CBE-2026-960011",
            submitted_by=DEMO_ROADS_OP_ID,
            department_id=DEPT_WATER,
            category_id=CAT_WATER,
            status="pending_verification",
        )
        # Other state issue (cross-region for Coimbatore district admin)
        iss_other_reg, ev_other_reg = _seed_issue_with_evidence(
            session,
            ref_code="JS-CBE-2026-960012",
            submitted_by=DEMO_ROADS_OP_ID,
            department_id=None,
            region_id=str(other_state.id),
            status="pending_verification",
        )
        ids = {
            "self_i": str(iss_self.id),
            "self_e": str(ev_self.id),
            "water_i": str(iss_water.id),
            "water_e": str(ev_water.id),
            "reg_i": str(iss_other_reg.id),
            "reg_e": str(ev_other_reg.id),
        }
    finally:
        session.close()

    sup_hdr = _demo_headers(client, "supervisor.demo@janasetu.local")
    op_hdr = _demo_headers(client, "operator.demo@janasetu.local")
    plat_hdr = _demo_headers(client, "platform.demo@janasetu.local")
    cit_hdr = _demo_headers(client, "citizen.demo@janasetu.local")
    dist_hdr = _demo_headers(client, "district.demo@janasetu.local")

    payload_self = {
        "evidence_id": ids["self_e"],
        "decision": "approved",
        "remarks": "Attempting to approve own upload.",
        "checklist_json": VALID_CHECKLIST,
    }

    # Unauthenticated -> 401; citizen, operator, platform_admin -> 403
    assert client.post(f"/api/v1/gov/issues/{ids['self_i']}/verify", json=payload_self).status_code == 401
    assert client.post(f"/api/v1/gov/issues/{ids['self_i']}/verify", headers=cit_hdr, json=payload_self).status_code == 403
    assert client.post(f"/api/v1/gov/issues/{ids['self_i']}/verify", headers=op_hdr, json=payload_self).status_code == 403
    assert client.post(f"/api/v1/gov/issues/{ids['self_i']}/verify", headers=plat_hdr, json=payload_self).status_code == 403
    assert client.get(f"/api/v1/gov/issues/{ids['self_i']}/verifications", headers=plat_hdr).status_code == 403

    # Self-verification -> 403 FORBIDDEN_SELF_VERIFICATION
    r_self = client.post(f"/api/v1/gov/issues/{ids['self_i']}/verify", headers=sup_hdr, json=payload_self)
    assert r_self.status_code == 403
    assert r_self.json()["error"]["code"] == "FORBIDDEN_SELF_VERIFICATION"

    # Cross-department & cross-region -> 404 (both submit & history)
    assert (
        client.post(
            f"/api/v1/gov/issues/{ids['water_i']}/verify",
            headers=sup_hdr,
            json={**payload_self, "evidence_id": ids["water_e"]},
        ).status_code
        == 404
    )
    assert client.get(f"/api/v1/gov/issues/{ids['water_i']}/verifications", headers=sup_hdr).status_code == 404
    assert (
        client.post(
            f"/api/v1/gov/issues/{ids['reg_i']}/verify",
            headers=dist_hdr,
            json={**payload_self, "evidence_id": ids["reg_e"]},
        ).status_code
        == 404
    )
    assert client.get(f"/api/v1/gov/issues/{ids['reg_i']}/verifications", headers=dist_hdr).status_code == 404

    # Evidence belonging to another issue -> 404
    assert (
        client.post(
            f"/api/v1/gov/issues/{ids['self_i']}/verify",
            headers=dist_hdr,
            json={**payload_self, "evidence_id": ids["water_e"]},
        ).status_code
        == 404
    )
    # Nonexistent evidence -> 404
    assert (
        client.post(
            f"/api/v1/gov/issues/{ids['self_i']}/verify",
            headers=dist_hdr,
            json={**payload_self, "evidence_id": str(uuid.uuid4())},
        ).status_code
        == 404
    )

    # Independent district admin CAN approve the supervisor's upload!
    r_ind = client.post(
        f"/api/v1/gov/issues/{ids['self_i']}/verify",
        headers=dist_hdr,
        json={**payload_self, "remarks": "Independently verified by district admin."},
    )
    assert r_ind.status_code == 201
    assert r_ind.json()["verification"]["verifier_id"] == DEMO_DIST_ADMIN_ID
    assert r_ind.json()["new_status"] == "resolved"


def test_validation_invalid_status_and_atomic_rollback(
    client, monkeypatch: pytest.MonkeyPatch
) -> None:
    session = get_session_factory()()
    try:
        iss_ok, ev_ok = _seed_issue_with_evidence(session, ref_code="JS-CBE-2026-960020", status="pending_verification")
        iss_wrong, ev_wrong = _seed_issue_with_evidence(session, ref_code="JS-CBE-2026-960021", status="in_progress")
        id_ok, ev_ok_id = str(iss_ok.id), str(ev_ok.id)
        id_wrong, ev_wrong_id = str(iss_wrong.id), str(ev_wrong.id)
    finally:
        session.close()

    sup_hdr = _demo_headers(client, "supervisor.demo@janasetu.local")

    # Invalid decision -> 422
    assert (
        client.post(
            f"/api/v1/gov/issues/{id_ok}/verify",
            headers=sup_hdr,
            json={"evidence_id": ev_ok_id, "decision": "maybe", "remarks": "Valid remarks", "checklist_json": VALID_CHECKLIST},
        ).status_code
        == 422
    )
    # Missing & empty remarks -> 422
    assert (
        client.post(
            f"/api/v1/gov/issues/{id_ok}/verify",
            headers=sup_hdr,
            json={"evidence_id": ev_ok_id, "decision": "approved", "checklist_json": VALID_CHECKLIST},
        ).status_code
        == 422
    )
    assert (
        client.post(
            f"/api/v1/gov/issues/{id_ok}/verify",
            headers=sup_hdr,
            json={"evidence_id": ev_ok_id, "decision": "approved", "remarks": "   ", "checklist_json": VALID_CHECKLIST},
        ).status_code
        == 422
    )
    # Invalid checklist structure -> 422
    assert (
        client.post(
            f"/api/v1/gov/issues/{id_ok}/verify",
            headers=sup_hdr,
            json={"evidence_id": ev_ok_id, "decision": "approved", "remarks": "Valid remarks", "checklist_json": {"unexpected": True}},
        ).status_code
        == 422
    )
    # Injected verifier_id / to_status -> 422
    assert (
        client.post(
            f"/api/v1/gov/issues/{id_ok}/verify",
            headers=sup_hdr,
            json={"evidence_id": ev_ok_id, "decision": "approved", "remarks": "Valid remarks", "checklist_json": VALID_CHECKLIST, "verifier_id": DEMO_DIST_ADMIN_ID},
        ).status_code
        == 422
    )
    # Wrong issue status (in_progress) -> 409
    assert (
        client.post(
            f"/api/v1/gov/issues/{id_wrong}/verify",
            headers=sup_hdr,
            json={"evidence_id": ev_wrong_id, "decision": "approved", "remarks": "Premature approval.", "checklist_json": VALID_CHECKLIST},
        ).status_code
        == 409
    )

    # Atomic rollback if transition fails AFTER VerificationRecord flush
    def failing_transition(*args, **kwargs):
        raise RuntimeError("Simulated state transition failure")

    monkeypatch.setattr(issue_state_service, "transition_issue_status", failing_transition)
    r_rb = client.post(
        f"/api/v1/gov/issues/{id_ok}/verify",
        headers=sup_hdr,
        json={"evidence_id": ev_ok_id, "decision": "approved", "remarks": "Should roll back cleanly.", "checklist_json": VALID_CHECKLIST},
    )
    assert r_rb.status_code == 500

    session = get_session_factory()()
    try:
        assert session.query(VerificationRecord).count() == 0
        assert session.get(CivicIssue, uuid.UUID(id_ok)).status == "pending_verification"
        assert session.query(AuditLog).filter(AuditLog.action == "issue.verification_recorded").count() == 0
    finally:
        session.close()
