"""Day 8 Task 3 tests: assignments, duplicate review, priority override, official messaging & analytics."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from app.core.database import get_session_factory
from app.models.entities import (
    AdministrativeRegion,
    AuditLog,
    CivicIssue,
    IssueAssignment,
    IssueCommunication,
    IssueLocation,
    IssueRelation,
    Role,
    User,
    UserProfile,
    UserRole,
)
from tests.conftest import make_test_jwt

# Seeded IDs
CAT_ROADS = "60000000-0000-0000-0000-000000000001"  # base_severity = 3
CAT_WATER = "60000000-0000-0000-0000-000000000003"
REGION_INDIA = "30000000-0000-0000-0000-000000000001"
REGION_CBE = "30000000-0000-0000-0000-000000000003"
REGION_WARD_W01 = "30000000-0000-0000-0000-000000000007"
DEPT_ROADS = "50000000-0000-0000-0000-000000000001"
DEPT_WATER = "50000000-0000-0000-0000-000000000004"
DEMO_CITIZEN_ID = "a0000000-0000-0000-0000-000000000001"
DEMO_ROADS_OP_ID = "a0000000-0000-0000-0000-000000000002"
DEMO_ROADS_SUP_ID = "a0000000-0000-0000-0000-000000000003"


def _demo_headers(client, email: str) -> dict:
    tok = client.post("/api/v1/auth/demo-token", json={"email": email}).json()["access_token"]
    return {"Authorization": f"Bearer {tok}"}


def _create_staff_user(
    role_code: str,
    *,
    email: str,
    department_id: str | None = None,
    region_id: str | None = None,
    is_active: bool = True,
) -> tuple[dict, uuid.UUID]:
    uid = uuid.uuid4()
    session = get_session_factory()()
    try:
        role = session.query(Role).filter(Role.code == role_code).one()
        session.add(User(id=uid, email=email, is_demo_account=True, is_active=is_active))
        session.flush()
        session.add(UserProfile(user_id=uid, full_name=f"Staff {email}", preferred_language="en"))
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
    tok = make_test_jwt(str(uid), email, full_name=f"Staff {email}")
    return {"Authorization": f"Bearer {tok}"}, uid


def _seed_issue(
    session,
    *,
    ref_code: str,
    title: str,
    department_id: str | None = DEPT_ROADS,
    region_id: str = REGION_WARD_W01,
    category_id: str = CAT_ROADS,
    assigned_operator_id: str | None = None,
    priority_level: str = "medium",
    priority_score: float = 45.0,
) -> CivicIssue:
    iss = CivicIssue(
        reference_code=ref_code,
        reporter_id=uuid.UUID(DEMO_CITIZEN_ID),
        category_id=uuid.UUID(category_id),
        region_id=uuid.UUID(region_id),
        current_department_id=uuid.UUID(department_id) if department_id else None,
        assigned_operator_id=uuid.UUID(assigned_operator_id) if assigned_operator_id else None,
        title=title,
        description="Detailed test issue for Task 3 workflow verification.",
        status="submitted",
        priority_level=priority_level,
        priority_score=priority_score,
        priority_breakdown={
            "formula_version": "v2",
            "base_severity": 3,
            "severity_points": 45.0,
            "safety_hazard_flag": False,
            "safety_hazard_points": 0.0,
            "linked_duplicate_count": 0,
            "duplicate_points": 0.0,
            "age_days": 0.0,
            "age_points": 0.0,
            "raw_total": 45.0,
            "total_score": 45.0,
        },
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
    session.commit()
    return iss


def test_assignment_reassignment_lookups_and_guards(client) -> None:
    session = get_session_factory()()
    try:
        iss_roads = _seed_issue(session, ref_code="JS-CBE-2026-400001", title="Pothole assign test")
        iss_id = str(iss_roads.id)
    finally:
        session.close()

    _, inactive_op_id = _create_staff_user(
        "dept_operator",
        email="inactive.op@janasetu.local",
        department_id=DEPT_ROADS,
        region_id=REGION_CBE,
        is_active=False,
    )
    _, water_op_id = _create_staff_user(
        "dept_operator",
        email="water.op@janasetu.local",
        department_id=DEPT_WATER,
        region_id=REGION_CBE,
    )

    op_hdr = _demo_headers(client, "operator.demo@janasetu.local")
    sup_hdr = _demo_headers(client, "supervisor.demo@janasetu.local")
    dist_hdr = _demo_headers(client, "district.demo@janasetu.local")
    plat_hdr = _demo_headers(client, "platform.demo@janasetu.local")

    # dept_operator and platform_admin CANNOT assign or list assignment lookups
    assert client.post(
        f"/api/v1/gov/issues/{iss_id}/assign",
        headers=op_hdr,
        json={"to_operator_id": DEMO_ROADS_OP_ID, "reason": "Trying to self-assign."},
    ).status_code == 403
    assert client.post(
        f"/api/v1/gov/issues/{iss_id}/assign",
        headers=plat_hdr,
        json={"to_operator_id": DEMO_ROADS_OP_ID, "reason": "Platform admin attempt."},
    ).status_code == 403
    assert client.get("/api/v1/gov/departments", headers=plat_hdr).status_code == 403
    assert client.get("/api/v1/gov/staff/operators", headers=plat_hdr).status_code == 403

    # Scoped lookup endpoints hide Water from Roads supervisor & never expose emails
    r_depts = client.get("/api/v1/gov/departments", headers=sup_hdr)
    assert r_depts.status_code == 200
    assert [d["id"] for d in r_depts.json()] == [DEPT_ROADS]
    r_ops = client.get("/api/v1/gov/staff/operators", headers=sup_hdr)
    assert r_ops.status_code == 200
    assert "email" not in r_ops.text
    assert all(o["department_id"] == DEPT_ROADS for o in r_ops.json())
    assert str(inactive_op_id) not in r_ops.text
    assert client.get(f"/api/v1/gov/staff/operators?department_id={DEPT_WATER}", headers=sup_hdr).status_code == 403

    # Missing/too-short reason rejected (422); injected actor rejected (422)
    assert client.post(
        f"/api/v1/gov/issues/{iss_id}/assign",
        headers=sup_hdr,
        json={"to_operator_id": DEMO_ROADS_OP_ID, "reason": "ok"},
    ).status_code == 422
    assert client.post(
        f"/api/v1/gov/issues/{iss_id}/assign",
        headers=sup_hdr,
        json={"to_operator_id": DEMO_ROADS_OP_ID, "reason": "Valid reason", "assigned_by": DEMO_ROADS_OP_ID},
    ).status_code == 422

    # Inactive operator rejected (400)
    assert client.post(
        f"/api/v1/gov/issues/{iss_id}/assign",
        headers=sup_hdr,
        json={"to_operator_id": str(inactive_op_id), "reason": "Assign to inactive operator."},
    ).status_code == 400

    # Cross-department operator rejected (400)
    assert client.post(
        f"/api/v1/gov/issues/{iss_id}/assign",
        headers=sup_hdr,
        json={"to_operator_id": str(water_op_id), "reason": "Cross-dept operator mismatch."},
    ).status_code == 400

    # Cross-department reassignment by Roads supervisor rejected (403)
    assert client.post(
        f"/api/v1/gov/issues/{iss_id}/assign",
        headers=sup_hdr,
        json={"to_department_id": DEPT_WATER, "reason": "Cross-dept transfer attempt."},
    ).status_code == 403

    # Valid assignment by Roads supervisor succeeds + creates history & audit log
    r_ok = client.post(
        f"/api/v1/gov/issues/{iss_id}/assign",
        headers=sup_hdr,
        json={"to_operator_id": DEMO_ROADS_OP_ID, "reason": "Assigned to zone field operator."},
    )
    assert r_ok.status_code == 200
    assert r_ok.json()["to_operator_id"] == DEMO_ROADS_OP_ID

    # District admin can reassign cross-department inside district (clears old dept operator)
    r_reassign = client.post(
        f"/api/v1/gov/issues/{iss_id}/assign",
        headers=dist_hdr,
        json={"to_department_id": DEPT_WATER, "reason": "Underground water pipe caused road cave-in."},
    )
    assert r_reassign.status_code == 200
    assert r_reassign.json()["assignment_type"] == "reassignment"
    assert r_reassign.json()["to_department_id"] == DEPT_WATER
    assert r_reassign.json()["to_operator_id"] is None

    session = get_session_factory()()
    try:
        assert session.query(IssueAssignment).filter(IssueAssignment.issue_id == uuid.UUID(iss_id)).count() == 2
        audits = session.query(AuditLog).filter(AuditLog.entity_id == uuid.UUID(iss_id), AuditLog.action == "issue.assigned").all()
        assert len(audits) == 2
        assert audits[0].actor_id == uuid.UUID(DEMO_ROADS_SUP_ID)
    finally:
        session.close()


def test_duplicate_review_scope_recalculation_and_conflict_guard(client) -> None:
    session = get_session_factory()()
    try:
        other_state = AdministrativeRegion(
            id=uuid.uuid4(),
            parent_region_id=uuid.UUID(REGION_INDIA),
            region_type="state",
            code="IN-KL",
            name_en="Kerala",
            is_pilot_region=False,
            is_simulated=True,
        )
        session.add(other_state)
        session.flush()

        canonical = _seed_issue(session, ref_code="JS-CBE-2026-500001", title="Canonical pothole")
        dup_same = _seed_issue(session, ref_code="JS-CBE-2026-500002", title="Duplicate pothole")
        dup_dismiss = _seed_issue(session, ref_code="JS-CBE-2026-500003", title="Dismissed candidate")
        dup_cross_dept = _seed_issue(
            session, ref_code="JS-CBE-2026-500004", title="Water issue cross dept", department_id=DEPT_WATER, category_id=CAT_WATER
        )
        dup_cross_region = _seed_issue(
            session, ref_code="JS-CBE-2026-500005", title="Kerala issue", region_id=str(other_state.id), department_id=None
        )

        rel_confirm = IssueRelation(
            source_issue_id=dup_same.id, related_issue_id=canonical.id, relation_type="duplicate_of", similarity_score=0.82, distance_meters=15.0, status="suggested"
        )
        rel_dismiss = IssueRelation(
            source_issue_id=dup_dismiss.id, related_issue_id=canonical.id, relation_type="duplicate_of", similarity_score=0.46, distance_meters=90.0, status="suggested"
        )
        rel_cross_dept = IssueRelation(
            source_issue_id=dup_cross_dept.id, related_issue_id=canonical.id, relation_type="related_to", similarity_score=0.30, distance_meters=20.0, status="suggested"
        )
        rel_cross_reg = IssueRelation(
            source_issue_id=dup_cross_region.id, related_issue_id=canonical.id, relation_type="duplicate_of", similarity_score=0.70, distance_meters=5.0, status="suggested"
        )
        session.add_all([rel_confirm, rel_dismiss, rel_cross_dept, rel_cross_reg])
        session.commit()
        ids = {
            "canonical": str(canonical.id),
            "rel_confirm": str(rel_confirm.id),
            "rel_dismiss": str(rel_dismiss.id),
            "rel_cross_dept": str(rel_cross_dept.id),
            "rel_cross_reg": str(rel_cross_reg.id),
        }
    finally:
        session.close()

    op_hdr = _demo_headers(client, "operator.demo@janasetu.local")
    sup_hdr = _demo_headers(client, "supervisor.demo@janasetu.local")
    dist_hdr = _demo_headers(client, "district.demo@janasetu.local")

    # Listing hides cross-dept and cross-region relations from Roads supervisor
    r_list = client.get(f"/api/v1/gov/issues/{ids['canonical']}/relations", headers=sup_hdr)
    assert r_list.status_code == 200
    assert {x["id"] for x in r_list.json()["items"]} == {ids["rel_confirm"], ids["rel_dismiss"]}

    # Operator cannot review relations (403)
    assert client.post(
        f"/api/v1/gov/issues/{ids['canonical']}/relations/{ids['rel_confirm']}/review",
        headers=op_hdr,
        json={"decision": "confirmed", "reason": "Operator attempting review."},
    ).status_code == 403

    # Out-of-scope counterparty rejected (403)
    assert client.post(
        f"/api/v1/gov/issues/{ids['canonical']}/relations/{ids['rel_cross_dept']}/review",
        headers=sup_hdr,
        json={"decision": "confirmed", "reason": "Cross department link attempt."},
    ).status_code == 403
    assert client.post(
        f"/api/v1/gov/issues/{ids['canonical']}/relations/{ids['rel_cross_reg']}/review",
        headers=dist_hdr,
        json={"decision": "confirmed", "reason": "Cross region link attempt."},
    ).status_code == 403

    # Dismissing does NOT increase priority (stays 45.0)
    r_dis = client.post(
        f"/api/v1/gov/issues/{ids['canonical']}/relations/{ids['rel_dismiss']}/review",
        headers=sup_hdr,
        json={"decision": "dismissed", "reason": "Separate pothole across junction."},
    )
    assert r_dis.status_code == 200
    assert r_dis.json()["priority_recalculated"] is False

    # Confirming duplicate_of recalculates canonical priority: 45 + 5 = 50.0 (medium)
    r_conf = client.post(
        f"/api/v1/gov/issues/{ids['canonical']}/relations/{ids['rel_confirm']}/review",
        headers=sup_hdr,
        json={"decision": "confirmed", "reason": "Same exact pothole confirmed by field team."},
    )
    assert r_conf.status_code == 200
    cb = r_conf.json()
    assert cb["priority_recalculated"] is True
    assert cb["canonical_priority_score"] == 50.0
    assert cb["canonical_priority_level"] == "medium"

    # Re-reviewing an already confirmed relation -> 409 Conflict
    assert client.post(
        f"/api/v1/gov/issues/{ids['canonical']}/relations/{ids['rel_confirm']}/review",
        headers=sup_hdr,
        json={"decision": "dismissed", "reason": "Trying to overwrite decision."},
    ).status_code == 409


def test_priority_override_preserves_original_and_enforces_permissions(client) -> None:
    session = get_session_factory()()
    try:
        iss = _seed_issue(session, ref_code="JS-CBE-2026-600001", title="Override priority test", priority_score=45.0)
        iss_id = str(iss.id)
    finally:
        session.close()

    op_hdr = _demo_headers(client, "operator.demo@janasetu.local")
    sup_hdr = _demo_headers(client, "supervisor.demo@janasetu.local")
    plat_hdr = _demo_headers(client, "platform.demo@janasetu.local")

    # Operator & platform_admin forbidden (403)
    assert client.post(
        f"/api/v1/gov/issues/{iss_id}/priority-override",
        headers=op_hdr,
        json={"priority_score": 90.0, "reason": "Operator cannot override."},
    ).status_code == 403
    assert client.post(
        f"/api/v1/gov/issues/{iss_id}/priority-override",
        headers=plat_hdr,
        json={"priority_score": 90.0, "reason": "Platform admin cannot override."},
    ).status_code == 403

    # Out-of-bounds score & short reason rejected (422)
    assert client.post(
        f"/api/v1/gov/issues/{iss_id}/priority-override",
        headers=sup_hdr,
        json={"priority_score": 120.0, "reason": "Out of range score."},
    ).status_code == 422
    assert client.post(
        f"/api/v1/gov/issues/{iss_id}/priority-override",
        headers=sup_hdr,
        json={"priority_score": 85.0, "reason": "no"},
    ).status_code == 422

    # First override preserves original_calculated (45.0)
    r1 = client.post(
        f"/api/v1/gov/issues/{iss_id}/priority-override",
        headers=sup_hdr,
        json={"priority_score": 85.0, "reason": "School bus route affected during peak hours."},
    )
    assert r1.status_code == 200
    b1 = r1.json()
    assert b1["new_score"] == 85.0 and b1["new_level"] == "critical"
    assert b1["original_calculated_score"] == 45.0
    assert b1["priority_breakdown"]["original_calculated"]["total_score"] == 45.0
    assert b1["priority_breakdown"]["manual_override"]["override_count"] == 1

    # Second override STILL preserves original_calculated (45.0), increments override_count
    r2 = client.post(
        f"/api/v1/gov/issues/{iss_id}/priority-override",
        headers=sup_hdr,
        json={"priority_score": 65.0, "reason": "Temporary barricades installed; downgraded to high."},
    )
    assert r2.status_code == 200
    b2 = r2.json()
    assert b2["new_score"] == 65.0 and b2["new_level"] == "high"
    assert b2["original_calculated_score"] == 45.0
    assert b2["priority_breakdown"]["manual_override"]["override_count"] == 2

    session = get_session_factory()()
    try:
        assert session.query(AuditLog).filter(AuditLog.entity_id == uuid.UUID(iss_id), AuditLog.action == "issue.priority_overridden").count() == 2
    finally:
        session.close()


def test_official_messaging_internal_separation_and_citizen_isolation(client) -> None:
    session = get_session_factory()()
    try:
        iss = _seed_issue(session, ref_code="JS-CBE-2026-700001", title="Messaging test")
        iss_id = str(iss.id)
    finally:
        session.close()

    sup_hdr = _demo_headers(client, "supervisor.demo@janasetu.local")
    cit_hdr = _demo_headers(client, "citizen.demo@janasetu.local")
    plat_hdr = _demo_headers(client, "platform.demo@janasetu.local")

    # Spoofed sender_id / sender_role_label rejected (422)
    assert client.post(
        f"/api/v1/gov/issues/{iss_id}/messages",
        headers=sup_hdr,
        json={"message_text": "Spoof attempt", "sender_id": DEMO_CITIZEN_ID},
    ).status_code == 422
    assert client.post(
        f"/api/v1/gov/issues/{iss_id}/messages",
        headers=sup_hdr,
        json={"message_text": "Spoof role", "sender_role_label": "Chief Secretary"},
    ).status_code == 422

    # platform_admin blocked from messages (403)
    assert client.get(f"/api/v1/gov/issues/{iss_id}/messages", headers=plat_hdr).status_code == 403

    # Supervisor posts public reply AND internal staff note
    assert client.post(
        f"/api/v1/gov/issues/{iss_id}/messages",
        headers=sup_hdr,
        json={"message_text": "Public update: crew assigned for Monday.", "is_internal": False},
    ).status_code == 201
    assert client.post(
        f"/api/v1/gov/issues/{iss_id}/messages",
        headers=sup_hdr,
        json={"message_text": "Internal note: order 4 bags of cold mix.", "is_internal": True},
    ).status_code == 201

    # Supervisor sees BOTH
    gov_msgs = client.get(f"/api/v1/gov/issues/{iss_id}/messages", headers=sup_hdr).json()["items"]
    assert len(gov_msgs) == 2

    # Citizen endpoint exposes ONLY public message, NEVER internal note
    cit_resp = client.get(f"/api/v1/issues/{iss_id}/messages", headers=cit_hdr)
    assert cit_resp.status_code == 200
    assert len(cit_resp.json()["items"]) == 1
    assert "cold mix" not in cit_resp.text

    # Audit log stores message_length, NOT raw message text
    session = get_session_factory()()
    try:
        audits = session.query(AuditLog).filter(AuditLog.action == "issue.staff_message_sent").all()
        assert len(audits) == 2
        for a in audits:
            assert "message_text" not in a.summary_json
            assert "cold mix" not in str(a.summary_json)
        assert session.query(IssueCommunication).filter(IssueCommunication.issue_id == uuid.UUID(iss_id)).count() == 2
    finally:
        session.close()


def test_scoped_analytics_isolation_and_platform_admin_redaction(client) -> None:
    session = get_session_factory()()
    try:
        _seed_issue(session, ref_code="JS-CBE-2026-800001", title="Roads 1", assigned_operator_id=DEMO_ROADS_OP_ID)
        _seed_issue(session, ref_code="JS-CBE-2026-800002", title="Water 1", department_id=DEPT_WATER, category_id=CAT_WATER)
        _seed_issue(session, ref_code="JS-CBE-2026-800003", title="Manual triage 1", department_id=None)
    finally:
        session.close()

    op_hdr = _demo_headers(client, "operator.demo@janasetu.local")
    sup_hdr = _demo_headers(client, "supervisor.demo@janasetu.local")
    dist_hdr = _demo_headers(client, "district.demo@janasetu.local")
    plat_hdr = _demo_headers(client, "platform.demo@janasetu.local")

    # dept_operator lacks analytics:view_scoped -> 403
    assert client.get("/api/v1/gov/analytics/summary", headers=op_hdr).status_code == 403

    # Roads supervisor sees ONLY 1 Roads issue, 0 unassigned, 1 operator workload row
    r_sup = client.get("/api/v1/gov/analytics/summary", headers=sup_hdr).json()
    assert r_sup["total_issues"] == 1
    assert r_sup["unassigned_manual_triage_count"] == 0
    assert len(r_sup["operator_workload"]) == 1

    # District admin sees all 3 CBE issues including 1 manual triage
    r_dist = client.get("/api/v1/gov/analytics/summary", headers=dist_hdr).json()
    assert r_dist["total_issues"] == 3
    assert r_dist["unassigned_manual_triage_count"] == 1

    # platform_admin receives safe aggregate counts ONLY (empty operator_workload!)
    r_plat = client.get("/api/v1/gov/analytics/summary", headers=plat_hdr).json()
    assert r_plat["is_platform_admin_redacted"] is True
    assert r_plat["total_issues"] == 3
    assert r_plat["operator_workload"] == []
