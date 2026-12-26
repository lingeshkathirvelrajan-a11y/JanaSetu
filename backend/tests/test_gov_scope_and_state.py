"""Day 8 Task 2 tests: fail-closed scope engine, state machine, and gov queue/detail APIs."""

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
    IssueAttachment,
    IssueLocation,
    IssueStatusHistory,
    ResolutionEvidence,
    Role,
    User,
    UserProfile,
    UserRole,
    VerificationRecord,
)
from app.services import scope_service, storage_service
from tests.conftest import make_test_jwt

# Seeded IDs from seed_service.py
CAT_ROADS = "60000000-0000-0000-0000-000000000001"
CAT_WATER = "60000000-0000-0000-0000-000000000003"

REGION_INDIA = "30000000-0000-0000-0000-000000000001"
REGION_TN = "30000000-0000-0000-0000-000000000002"
REGION_CBE = "30000000-0000-0000-0000-000000000003"
REGION_WARD_W01 = "30000000-0000-0000-0000-000000000007"
REGION_WARD_W02 = "30000000-0000-0000-0000-000000000008"

DEPT_ROADS = "50000000-0000-0000-0000-000000000001"
DEPT_WATER = "50000000-0000-0000-0000-000000000004"

DEMO_CITIZEN_ID = "a0000000-0000-0000-0000-000000000001"
DEMO_ROADS_OP_ID = "a0000000-0000-0000-0000-000000000002"
DEMO_ROADS_SUP_ID = "a0000000-0000-0000-0000-000000000003"


def _demo_headers(client, email: str) -> dict:
    tok = client.post("/api/v1/auth/demo-token", json={"email": email}).json()["access_token"]
    return {"Authorization": f"Bearer {tok}"}


def _create_scoped_user_headers(
    role_code: str,
    *,
    email: str,
    department_id: str | None = None,
    region_id: str | None = None,
) -> tuple[dict, uuid.UUID]:
    uid = uuid.uuid4()
    session = get_session_factory()()
    try:
        role = session.query(Role).filter(Role.code == role_code).one()
        user = User(id=uid, email=email, is_demo_account=True, is_active=True)
        session.add(user)
        session.flush()
        session.add(UserProfile(user_id=uid, full_name=f"Test {role_code}", preferred_language="en"))
        session.add(
            UserRole(
                user_id=uid,
                role_id=role.id,
                department_id=uuid.UUID(department_id) if department_id else None,
                region_id=uuid.UUID(region_id) if region_id else None,
                is_active=True,
            )
        )
        session.commit()
    finally:
        session.close()
    token = make_test_jwt(str(uid), email, full_name=f"Test {role_code}")
    return {"Authorization": f"Bearer {token}"}, uid


def _seed_issue(
    session,
    *,
    ref_code: str,
    title: str,
    region_id: str = REGION_WARD_W01,
    department_id: str | None = DEPT_ROADS,
    category_id: str = CAT_ROADS,
    assigned_operator_id: str | None = None,
    status: str = "submitted",
    priority_level: str = "medium",
    priority_score: float = 45.0,
) -> CivicIssue:
    issue = CivicIssue(
        reference_code=ref_code,
        reporter_id=uuid.UUID(DEMO_CITIZEN_ID),
        category_id=uuid.UUID(category_id),
        region_id=uuid.UUID(region_id),
        current_department_id=uuid.UUID(department_id) if department_id else None,
        assigned_operator_id=uuid.UUID(assigned_operator_id) if assigned_operator_id else None,
        title=title,
        description="Private detailed street issue description mentioning house 42B.",
        status=status,
        priority_level=priority_level,
        priority_score=priority_score,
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
            address_text="42B Private Residential Lane",
            landmark_text="Behind Citizen Home",
            ward_label="Ward W01",
            location_source="map_pin",
        )
    )
    session.add(
        IssueStatusHistory(
            issue_id=issue.id,
            from_status=None,
            to_status=status,
            changed_by=uuid.UUID(DEMO_CITIZEN_ID),
            public_note="Issue submitted.",
            internal_note="INTERNAL-STAFF-TRIAGE-NOTE",
        )
    )
    session.commit()
    return issue


def test_role_based_department_region_and_manual_triage_isolation(client) -> None:
    session = get_session_factory()()
    try:
        # Extra state & district outside Tamil Nadu to test cross-region isolation
        other_state = AdministrativeRegion(
            id=uuid.uuid4(),
            parent_region_id=uuid.UUID(REGION_INDIA),
            region_type="state",
            code="IN-KA",
            name_en="Karnataka",
            is_pilot_region=False,
            is_simulated=True,
        )
        session.add(other_state)
        session.flush()
        other_city = AdministrativeRegion(
            id=uuid.uuid4(),
            parent_region_id=other_state.id,
            region_type="district",
            code="IN-KA-BLR",
            name_en="Bengaluru Urban",
            is_pilot_region=False,
            is_simulated=True,
        )
        session.add(other_city)
        session.flush()

        iss_roads_assigned = _seed_issue(
            session,
            ref_code="JS-CBE-2026-100001",
            title="Roads assigned to Karthik",
            region_id=REGION_WARD_W01,
            department_id=DEPT_ROADS,
            assigned_operator_id=DEMO_ROADS_OP_ID,
            status="assigned",
            priority_level="high",
            priority_score=70.0,
        )
        iss_roads_other_op = _seed_issue(
            session,
            ref_code="JS-CBE-2026-100002",
            title="Roads unassigned operator",
            region_id=REGION_WARD_W02,
            department_id=DEPT_ROADS,
            assigned_operator_id=None,
            status="submitted",
        )
        iss_water = _seed_issue(
            session,
            ref_code="JS-CBE-2026-100003",
            title="Water pipeline leak",
            region_id=REGION_WARD_W01,
            department_id=DEPT_WATER,
            category_id=CAT_WATER,
            status="submitted",
        )
        iss_manual_cbe = _seed_issue(
            session,
            ref_code="JS-CBE-2026-100004",
            title="Manual triage Coimbatore",
            region_id=REGION_WARD_W01,
            department_id=None,
            status="submitted",
        )
        iss_tn_state = _seed_issue(
            session,
            ref_code="JS-CBE-2026-100005",
            title="Tamil Nadu state level issue",
            region_id=REGION_TN,
            department_id=None,
            status="submitted",
        )
        iss_ka = _seed_issue(
            session,
            ref_code="JS-CBE-2026-100006",
            title="Karnataka highway issue",
            region_id=str(other_city.id),
            department_id=None,
            status="submitted",
        )
        ids = {
            "roads_assigned": str(iss_roads_assigned.id),
            "roads_other": str(iss_roads_other_op.id),
            "water": str(iss_water.id),
            "manual_cbe": str(iss_manual_cbe.id),
            "tn_state": str(iss_tn_state.id),
            "ka": str(iss_ka.id),
            "ka_region": str(other_city.id),
        }
    finally:
        session.close()

    # 1. Public visitor (unauth) -> 401; citizen -> 403
    assert client.get("/api/v1/gov/issues").status_code == 401
    citizen_hdr = _demo_headers(client, "citizen.demo@janasetu.local")
    assert client.get("/api/v1/gov/issues", headers=citizen_hdr).status_code == 403

    # 2. dept_operator (Roads): sees ONLY Roads issues; assigned_to_me narrows; Water filter -> 403
    op_hdr = _demo_headers(client, "operator.demo@janasetu.local")
    r_op = client.get("/api/v1/gov/issues", headers=op_hdr)
    assert r_op.status_code == 200
    op_ids = {i["id"] for i in r_op.json()["items"]}
    assert op_ids == {ids["roads_assigned"], ids["roads_other"]}

    r_op_me = client.get("/api/v1/gov/issues?assigned_to_me=true", headers=op_hdr)
    assert {i["id"] for i in r_op_me.json()["items"]} == {ids["roads_assigned"]}

    assert client.get(f"/api/v1/gov/issues?department_id={DEPT_WATER}", headers=op_hdr).status_code == 403
    assert client.get(f"/api/v1/gov/issues/{ids['water']}", headers=op_hdr).status_code == 404
    assert client.get(f"/api/v1/gov/issues/{ids['manual_cbe']}", headers=op_hdr).status_code == 404

    # 3. Empty department scope fails CLOSED (0 issues on BOTH queue and overview!)
    empty_op_hdr, _ = _create_scoped_user_headers(
        "dept_operator", email="empty.op@janasetu.local", department_id=None, region_id=REGION_CBE
    )
    assert client.get("/api/v1/gov/issues", headers=empty_op_hdr).json()["total"] == 0
    ov_empty = client.get("/api/v1/gov/overview", headers=empty_op_hdr).json()
    assert ov_empty["open_queue_count"] == 0
    assert ov_empty["pending_verification_count"] == 0

    # 4. district_admin (Coimbatore): sees descendant wards + manual triage inside CBE, NOT TN parent or KA
    dist_hdr = _demo_headers(client, "district.demo@janasetu.local")
    r_dist = client.get("/api/v1/gov/issues", headers=dist_hdr)
    dist_ids = {i["id"] for i in r_dist.json()["items"]}
    assert dist_ids == {ids["roads_assigned"], ids["roads_other"], ids["water"], ids["manual_cbe"]}
    assert client.get(f"/api/v1/gov/issues?region_id={ids['ka_region']}", headers=dist_hdr).status_code == 403
    assert client.get(f"/api/v1/gov/issues/{ids['ka']}", headers=dist_hdr).status_code == 404
    assert client.get("/api/v1/gov/issues?unassigned=true", headers=dist_hdr).json()["total"] == 1
    assert client.get("/api/v1/gov/overview", headers=dist_hdr).json()["open_queue_count"] == 4

    # 5. state_admin (Tamil Nadu): sees TN + CBE + wards, NOT KA
    state_hdr = _demo_headers(client, "state.demo@janasetu.local")
    state_ids = {i["id"] for i in client.get("/api/v1/gov/issues", headers=state_hdr).json()["items"]}
    assert state_ids == {ids["roads_assigned"], ids["roads_other"], ids["water"], ids["manual_cbe"], ids["tn_state"]}
    assert ids["ka"] not in state_ids
    assert client.get("/api/v1/gov/overview", headers=state_hdr).json()["open_queue_count"] == 5

    # 6. central_admin (national scope with region_id=None): sees all 6
    central_hdr, _ = _create_scoped_user_headers(
        "central_admin", email="central.demo@janasetu.local", department_id=None, region_id=None
    )
    assert client.get("/api/v1/gov/issues", headers=central_hdr).json()["total"] == 6
    assert client.get("/api/v1/gov/issues?priority=high&search=Karthik", headers=central_hdr).json()["total"] == 1
    assert client.get("/api/v1/gov/overview", headers=central_hdr).json()["open_queue_count"] == 6


def test_platform_admin_pii_internal_notes_and_evidence_blocked(
    client, monkeypatch: pytest.MonkeyPatch
) -> None:
    session = get_session_factory()()
    try:
        iss = _seed_issue(session, ref_code="JS-CBE-2026-200001", title="PII protection check")
        bucket = get_settings().storage_bucket_private
        att = IssueAttachment(
            issue_id=iss.id,
            uploaded_by=uuid.UUID(DEMO_CITIZEN_ID),
            storage_bucket=bucket,
            storage_path=f"issues/{iss.id}/secret-file.jpg",
            mime_type="image/jpeg",
            file_size_bytes=2048,
            sha256_hash="d" * 64,
            exif_metadata={"exif_present": False},
            is_public_permitted=False,
        )
        session.add(att)
        session.commit()
        issue_id, att_id = str(iss.id), str(att.id)
    finally:
        session.close()

    plat_hdr = _demo_headers(client, "platform.demo@janasetu.local")
    sup_hdr = _demo_headers(client, "supervisor.demo@janasetu.local")

    # platform_admin overview is marked redacted
    assert client.get("/api/v1/gov/overview", headers=plat_hdr).json()["is_platform_admin_redacted"] is True

    # platform_admin detail redacts exact coords, address, landmark, ward, description
    r_plat = client.get(f"/api/v1/gov/issues/{issue_id}", headers=plat_hdr)
    assert r_plat.status_code == 200
    pb = r_plat.json()
    assert pb["is_redacted"] is True
    assert pb["location"]["latitude"] is None
    assert pb["location"]["longitude"] is None
    assert pb["location"]["address_text"] is None
    assert pb["location"]["landmark_text"] is None
    assert pb["location"]["public_lat"] == 11.017
    assert "42B Private Residential Lane" not in r_plat.text
    assert "house 42B" not in r_plat.text

    # platform_admin timeline hides internal_note; supervisor sees it
    r_plat_tl = client.get(f"/api/v1/gov/issues/{issue_id}/timeline", headers=plat_hdr)
    assert r_plat_tl.status_code == 200
    assert "INTERNAL-STAFF-TRIAGE-NOTE" not in r_plat_tl.text
    r_sup_tl = client.get(f"/api/v1/gov/issues/{issue_id}/timeline", headers=sup_hdr)
    assert r_sup_tl.status_code == 200
    assert "INTERNAL-STAFF-TRIAGE-NOTE" in r_sup_tl.text

    # platform_admin is BLOCKED (403) from private evidence listing & signed URLs
    assert client.get(f"/api/v1/gov/issues/{issue_id}/attachments", headers=plat_hdr).status_code == 403
    assert client.get(f"/api/v1/gov/issues/{issue_id}/attachments/{att_id}/signed-url", headers=plat_hdr).status_code == 403

    # Supervisor can list metadata (no raw storage_path) and request 300s signed URL
    r_sup_atts = client.get(f"/api/v1/gov/issues/{issue_id}/attachments", headers=sup_hdr)
    assert r_sup_atts.status_code == 200
    assert "secret-file.jpg" not in r_sup_atts.text

    monkeypatch.setattr(
        storage_service,
        "create_signed_download_url",
        lambda bucket, object_path, expires_in_seconds=300: ("https://mock.supabase.co/storage/v1/object/sign/b/o?t=1", 300),
    )
    r_sign = client.get(f"/api/v1/gov/issues/{issue_id}/attachments/{att_id}/signed-url", headers=sup_hdr)
    assert r_sign.status_code == 200
    assert r_sign.json()["expires_in_seconds"] == 300
    assert "storage_path" not in r_sign.json()

    # platform_admin cannot update issue status (no issue:update_status)
    assert client.post(f"/api/v1/gov/issues/{issue_id}/status", headers=plat_hdr, json={"to_status": "under_review"}).status_code == 403


def test_cycle_safe_region_descendant_traversal(client) -> None:
    session = get_session_factory()()
    try:
        r1 = AdministrativeRegion(id=uuid.uuid4(), region_type="zone", code="CYC-1", name_en="C1", is_pilot_region=False, is_simulated=True)
        r2 = AdministrativeRegion(id=uuid.uuid4(), parent_region_id=r1.id, region_type="ward", code="CYC-2", name_en="C2", is_pilot_region=False, is_simulated=True)
        session.add_all([r1, r2])
        session.flush()
        r1.parent_region_id = r2.id
        session.commit()

        expanded = scope_service.expand_region_descendants(session, [r1.id])
        assert expanded == frozenset({r1.id, r2.id})
    finally:
        session.close()


def test_state_machine_transitions_gates_self_verify_and_audit(client) -> None:
    session = get_session_factory()()
    try:
        iss = _seed_issue(
            session,
            ref_code="JS-CBE-2026-300001",
            title="Lifecycle transition test",
            department_id=DEPT_ROADS,
            assigned_operator_id=DEMO_ROADS_OP_ID,
            status="submitted",
        )
        issue_id = str(iss.id)
    finally:
        session.close()

    sup_hdr = _demo_headers(client, "supervisor.demo@janasetu.local")
    op_hdr = _demo_headers(client, "operator.demo@janasetu.local")

    # Invalid jump submitted -> resolved => 409
    r_bad = client.post(f"/api/v1/gov/issues/{issue_id}/status", headers=sup_hdr, json={"to_status": "resolved"})
    assert r_bad.status_code == 409

    # Injected actor/role fields => 422
    assert (
        client.post(
            f"/api/v1/gov/issues/{issue_id}/status",
            headers=sup_hdr,
            json={"to_status": "under_review", "changed_by": DEMO_ROADS_SUP_ID},
        ).status_code
        == 422
    )

    # Mandatory note required for rejected => 400
    assert (
        client.post(f"/api/v1/gov/issues/{issue_id}/status", headers=sup_hdr, json={"to_status": "rejected"}).status_code
        == 400
    )

    # Operator cannot perform submitted -> under_review (supervisor/admin only) => 403
    assert (
        client.post(f"/api/v1/gov/issues/{issue_id}/status", headers=op_hdr, json={"to_status": "under_review"}).status_code
        == 403
    )

    # Supervisor moves submitted -> under_review -> assigned
    assert (
        client.post(
            f"/api/v1/gov/issues/{issue_id}/status",
            headers=sup_hdr,
            json={"to_status": "under_review", "public_note": "Reviewing report.", "internal_note": "Check crew"},
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/v1/gov/issues/{issue_id}/status",
            headers=sup_hdr,
            json={"to_status": "assigned", "public_note": "Assigned to roads team."},
        ).status_code
        == 200
    )

    # Assigned operator moves assigned -> in_progress
    assert (
        client.post(
            f"/api/v1/gov/issues/{issue_id}/status",
            headers=op_hdr,
            json={"to_status": "in_progress", "public_note": "Work started."},
        ).status_code
        == 200
    )

    # in_progress -> pending_verification WITHOUT resolution_evidence => 409
    assert (
        client.post(f"/api/v1/gov/issues/{issue_id}/status", headers=op_hdr, json={"to_status": "pending_verification"}).status_code
        == 409
    )

    # Add resolution evidence uploaded by supervisor to test self-verification guard
    session = get_session_factory()()
    try:
        ev = ResolutionEvidence(
            issue_id=uuid.UUID(issue_id),
            submitted_by=uuid.UUID(DEMO_ROADS_SUP_ID),
            storage_bucket=get_settings().storage_bucket_private,
            storage_path=f"resolution/{issue_id}/after.jpg",
            mime_type="image/jpeg",
            file_size_bytes=4096,
            sha256_hash="e" * 64,
            work_summary="Patched pothole.",
            is_public_permitted=False,
        )
        session.add(ev)
        session.commit()
        ev_id = ev.id
    finally:
        session.close()

    # Now in_progress -> pending_verification succeeds
    assert (
        client.post(f"/api/v1/gov/issues/{issue_id}/status", headers=op_hdr, json={"to_status": "pending_verification"}).status_code
        == 200
    )

    # Self-verification blocked: supervisor uploaded evidence so cannot resolve => 403
    assert (
        client.post(f"/api/v1/gov/issues/{issue_id}/status", headers=sup_hdr, json={"to_status": "resolved"}).status_code
        == 403
    )

    # District admin without approved VerificationRecord => 409
    dist_hdr = _demo_headers(client, "district.demo@janasetu.local")
    assert (
        client.post(f"/api/v1/gov/issues/{issue_id}/status", headers=dist_hdr, json={"to_status": "resolved"}).status_code
        == 409
    )

    # Add approved verification record by district admin -> resolve -> close
    session = get_session_factory()()
    try:
        session.add(
            VerificationRecord(
                issue_id=uuid.UUID(issue_id),
                evidence_id=ev_id,
                verifier_id=uuid.UUID("a0000000-0000-0000-0000-000000000004"),
                decision="approved",
                checklist_json={},
                remarks="Repair verified.",
            )
        )
        session.commit()
    finally:
        session.close()

    assert client.post(f"/api/v1/gov/issues/{issue_id}/status", headers=dist_hdr, json={"to_status": "resolved"}).status_code == 200
    assert client.post(f"/api/v1/gov/issues/{issue_id}/status", headers=dist_hdr, json={"to_status": "closed"}).status_code == 200

    # Terminal state closed -> in_progress => 409
    assert client.post(f"/api/v1/gov/issues/{issue_id}/status", headers=dist_hdr, json={"to_status": "in_progress"}).status_code == 409

    # Verify history & audit log consistency
    session = get_session_factory()()
    try:
        hist_count = session.query(IssueStatusHistory).filter(IssueStatusHistory.issue_id == uuid.UUID(issue_id)).count()
        audit_count = session.query(AuditLog).filter(AuditLog.entity_id == uuid.UUID(issue_id), AuditLog.action == "issue.status_updated").count()
        assert hist_count == 7  # 1 initial + 6 transitions
        assert audit_count == 6
    finally:
        session.close()
