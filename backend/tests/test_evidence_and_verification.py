"""Day 9 Task 2 tests: resolution evidence upload, SHA-256 reuse check, storage rollback & signed URLs."""

from __future__ import annotations

import hashlib
import uuid
from datetime import datetime, timezone
from io import BytesIO

import pytest
from PIL import Image

from app.core.config import get_settings
from app.core.database import get_session_factory
from app.core.errors import AppError
from app.models.entities import (
    AuditLog,
    CivicIssue,
    IssueAttachment,
    IssueLocation,
    ResolutionEvidence,
)
from app.services import storage_service

CAT_ROADS = "60000000-0000-0000-0000-000000000001"
CAT_WATER = "60000000-0000-0000-0000-000000000003"
REGION_WARD_W01 = "30000000-0000-0000-0000-000000000007"
DEPT_ROADS = "50000000-0000-0000-0000-000000000001"
DEPT_WATER = "50000000-0000-0000-0000-000000000004"
DEMO_CITIZEN_ID = "a0000000-0000-0000-0000-000000000001"
DEMO_ROADS_OP_ID = "a0000000-0000-0000-0000-000000000002"
DEMO_ROADS_SUP_ID = "a0000000-0000-0000-0000-000000000003"


def _make_image_bytes(fmt: str = "JPEG", size: tuple[int, int] = (32, 24), color=(20, 140, 80)) -> bytes:
    buf = BytesIO()
    Image.new("RGB", size, color=color).save(buf, format=fmt)
    return buf.getvalue()


def _demo_headers(client, email: str) -> dict:
    tok = client.post("/api/v1/auth/demo-token", json={"email": email}).json()["access_token"]
    return {"Authorization": f"Bearer {tok}"}


def _seed_issue(
    session,
    *,
    ref_code: str,
    department_id: str | None = DEPT_ROADS,
    assigned_operator_id: str | None = DEMO_ROADS_OP_ID,
    status: str = "in_progress",
    category_id: str = CAT_ROADS,
) -> CivicIssue:
    iss = CivicIssue(
        reference_code=ref_code,
        reporter_id=uuid.UUID(DEMO_CITIZEN_ID),
        category_id=uuid.UUID(category_id),
        region_id=uuid.UUID(REGION_WARD_W01),
        current_department_id=uuid.UUID(department_id) if department_id else None,
        assigned_operator_id=uuid.UUID(assigned_operator_id) if assigned_operator_id else None,
        title="Repair road surface",
        description="Road repair issue ready for resolution evidence testing.",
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
    session.commit()
    return iss


def _mock_storage(monkeypatch: pytest.MonkeyPatch):
    uploads: list[tuple[str, str, int, str]] = []
    deletes: list[tuple[str, str]] = []

    def fake_upload(bucket: str, object_path: str, content: bytes, content_type: str) -> None:
        uploads.append((bucket, object_path, len(content), content_type))

    def fake_delete(bucket: str, object_path: str) -> bool:
        deletes.append((bucket, object_path))
        return True

    def fake_sign(bucket: str, object_path: str, expires_in_seconds: int = 300) -> tuple[str, int]:
        safe_exp = max(60, min(int(expires_in_seconds), 300))
        return f"https://mock.supabase.co/storage/v1/object/sign/{bucket}/signed?token=ok", safe_exp

    monkeypatch.setattr(storage_service, "upload_private_object", fake_upload)
    monkeypatch.setattr(storage_service, "delete_private_object", fake_delete)
    monkeypatch.setattr(storage_service, "create_signed_download_url", fake_sign)
    return uploads, deletes


def test_supervisor_and_assigned_operator_submit_evidence_with_audit(
    client, monkeypatch: pytest.MonkeyPatch
) -> None:
    uploads, _ = _mock_storage(monkeypatch)
    session = get_session_factory()()
    try:
        iss_a = _seed_issue(session, ref_code="JS-CBE-2026-900001", status="in_progress")
        iss_b = _seed_issue(session, ref_code="JS-CBE-2026-900002", status="assigned", assigned_operator_id=None)
        id_a, id_b = str(iss_a.id), str(iss_b.id)
    finally:
        session.close()

    sup_hdr = _demo_headers(client, "supervisor.demo@janasetu.local")
    op_hdr = _demo_headers(client, "operator.demo@janasetu.local")

    jpeg_bytes = _make_image_bytes("JPEG", color=(10, 90, 200))
    expected_sha = hashlib.sha256(jpeg_bytes).hexdigest()

    # 1. Assigned operator submits evidence on in_progress issue
    r_op = client.post(
        f"/api/v1/gov/issues/{id_a}/evidence",
        headers=op_hdr,
        files={"file": ("after_patch.jpg", jpeg_bytes, "image/jpeg")},
        data={
            "work_summary": "Cold-mix asphalt patch completed and compacted.",
            "captured_at_declared": "2026-12-26T00:00:00Z",
        },
    )
    assert r_op.status_code == 201
    b_op = r_op.json()
    assert b_op["sha256_hash"] == expected_sha
    assert b_op["mime_type"] == "image/jpeg"
    assert b_op["submitted_by"] == DEMO_ROADS_OP_ID
    assert b_op["cv_signals"]["any_hash_reuse_detected"] is False
    assert b_op["cv_signals"]["before_evidence_hash_match"] is False
    assert b_op["cv_signals"]["previous_resolution_evidence_hash_match"] is False
    assert "storage_path" not in b_op and "storage_bucket" not in b_op
    assert uploads[0][1].startswith(f"resolution/{id_a}/")
    assert uploads[0][0] == get_settings().storage_bucket_private

    # 2. Supervisor submits evidence on assigned issue (same dept)
    png_bytes = _make_image_bytes("PNG", color=(200, 30, 30))
    r_sup = client.post(
        f"/api/v1/gov/issues/{id_b}/evidence",
        headers=sup_hdr,
        files={"file": ("after_fix.png", png_bytes, "image/png")},
        data={"work_summary": "Supervisor uploaded inspection repair photo."},
    )
    assert r_sup.status_code == 201
    assert r_sup.json()["submitted_by"] == DEMO_ROADS_SUP_ID
    assert r_sup.json()["mime_type"] == "image/png"

    # Operator CANNOT submit for an issue NOT assigned to them (403)
    assert (
        client.post(
            f"/api/v1/gov/issues/{id_b}/evidence",
            headers=op_hdr,
            files={"file": ("unauth.png", png_bytes, "image/png")},
            data={"work_summary": "Operator trying unassigned issue."},
        ).status_code
        == 403
    )

    # Audit log written without raw storage_path, credentials, or bytes
    session = get_session_factory()()
    try:
        ev_id = uuid.UUID(b_op["id"])
        audit = (
            session.query(AuditLog)
            .filter(
                AuditLog.entity_id == ev_id,
                AuditLog.action == "issue.resolution_evidence_submitted",
            )
            .one()
        )
        assert audit.actor_id == uuid.UUID(DEMO_ROADS_OP_ID)
        assert audit.summary_json["sha256_hash"] == expected_sha
        assert audit.summary_json["any_hash_reuse_detected"] is False
        assert "storage_path" not in audit.summary_json
        assert "storage_bucket" not in audit.summary_json
        assert uploads[0][1] not in str(audit.summary_json)
    finally:
        session.close()


def test_rbac_scope_and_status_rejections(client, monkeypatch: pytest.MonkeyPatch) -> None:
    uploads, _ = _mock_storage(monkeypatch)
    session = get_session_factory()()
    try:
        iss_submitted = _seed_issue(session, ref_code="JS-CBE-2026-900010", status="submitted")
        iss_water = _seed_issue(
            session,
            ref_code="JS-CBE-2026-900011",
            department_id=DEPT_WATER,
            category_id=CAT_WATER,
            assigned_operator_id=None,
            status="in_progress",
        )
        iss_ok = _seed_issue(session, ref_code="JS-CBE-2026-900012", status="in_progress")
        id_sub, id_water, id_ok = str(iss_submitted.id), str(iss_water.id), str(iss_ok.id)
    finally:
        session.close()

    img = _make_image_bytes("WEBP")
    files = {"file": ("photo.webp", img, "image/webp")}
    data = {"work_summary": "Completed repair photo."}

    # Unauthenticated -> 401
    assert client.post(f"/api/v1/gov/issues/{id_ok}/evidence", files=files, data=data).status_code == 401

    # Citizen & platform_admin -> 403
    cit_hdr = _demo_headers(client, "citizen.demo@janasetu.local")
    plat_hdr = _demo_headers(client, "platform.demo@janasetu.local")
    sup_hdr = _demo_headers(client, "supervisor.demo@janasetu.local")
    assert client.post(f"/api/v1/gov/issues/{id_ok}/evidence", headers=cit_hdr, files=files, data=data).status_code == 403
    assert client.post(f"/api/v1/gov/issues/{id_ok}/evidence", headers=plat_hdr, files=files, data=data).status_code == 403

    # Cross-department -> 404
    assert client.post(f"/api/v1/gov/issues/{id_water}/evidence", headers=sup_hdr, files=files, data=data).status_code == 404

    # Ineligible status (submitted) -> 409
    assert client.post(f"/api/v1/gov/issues/{id_sub}/evidence", headers=sup_hdr, files=files, data=data).status_code == 409

    # Zero Storage uploads happened across all rejected requests
    assert uploads == []


def test_file_validation_rejects_bad_mime_corrupt_and_oversized(
    client, monkeypatch: pytest.MonkeyPatch
) -> None:
    uploads, _ = _mock_storage(monkeypatch)
    session = get_session_factory()()
    try:
        iss = _seed_issue(session, ref_code="JS-CBE-2026-900020", status="in_progress")
        iss_id = str(iss.id)
    finally:
        session.close()

    sup_hdr = _demo_headers(client, "supervisor.demo@janasetu.local")
    data = {"work_summary": "Testing strict image validation."}

    # Bad MIME / extension -> 400
    assert (
        client.post(
            f"/api/v1/gov/issues/{iss_id}/evidence",
            headers=sup_hdr,
            files={"file": ("doc.pdf", b"%PDF-1.4", "application/pdf")},
            data=data,
        ).status_code
        == 400
    )

    # Corrupted image bytes -> 400
    assert (
        client.post(
            f"/api/v1/gov/issues/{iss_id}/evidence",
            headers=sup_hdr,
            files={"file": ("bad.jpg", b"not-a-real-jpeg", "image/jpeg")},
            data=data,
        ).status_code
        == 400
    )

    # Oversized (> 5 MB) -> 413
    oversized = b"\xff" * (5 * 1024 * 1024 + 10)
    assert (
        client.post(
            f"/api/v1/gov/issues/{iss_id}/evidence",
            headers=sup_hdr,
            files={"file": ("huge.jpg", oversized, "image/jpeg")},
            data=data,
        ).status_code
        == 413
    )

    # Invalid captured_at_declared -> 400
    assert (
        client.post(
            f"/api/v1/gov/issues/{iss_id}/evidence",
            headers=sup_hdr,
            files={"file": ("ok.jpg", _make_image_bytes(), "image/jpeg")},
            data={"work_summary": "Valid summary", "captured_at_declared": "not-a-date"},
        ).status_code
        == 400
    )
    assert uploads == []


def test_sha256_hash_reuse_detection_without_cross_issue_metadata_leak(
    client, monkeypatch: pytest.MonkeyPatch
) -> None:
    _mock_storage(monkeypatch)
    before_bytes = _make_image_bytes("JPEG", color=(11, 22, 33))
    before_hash = hashlib.sha256(before_bytes).hexdigest()
    res_bytes = _make_image_bytes("PNG", color=(44, 55, 66))
    res_hash = hashlib.sha256(res_bytes).hexdigest()

    session = get_session_factory()()
    try:
        other_issue = _seed_issue(
            session,
            ref_code="JS-CBE-2026-SECRET-REF",
            department_id=DEPT_WATER,
            category_id=CAT_WATER,
            assigned_operator_id=None,
            status="in_progress",
        )
        session.add(
            IssueAttachment(
                issue_id=other_issue.id,
                uploaded_by=uuid.UUID(DEMO_CITIZEN_ID),
                storage_bucket=get_settings().storage_bucket_private,
                storage_path=f"issues/{other_issue.id}/private-before.jpg",
                mime_type="image/jpeg",
                file_size_bytes=len(before_bytes),
                sha256_hash=before_hash,
                exif_metadata={"exif_present": False},
                is_public_permitted=False,
            )
        )
        session.add(
            ResolutionEvidence(
                issue_id=other_issue.id,
                submitted_by=uuid.UUID(DEMO_ROADS_SUP_ID),
                storage_bucket=get_settings().storage_bucket_private,
                storage_path=f"resolution/{other_issue.id}/private-res.png",
                mime_type="image/png",
                file_size_bytes=len(res_bytes),
                sha256_hash=res_hash,
                exif_metadata={"exif_present": False},
                work_summary="Secret work summary from Water dept",
                is_public_permitted=False,
            )
        )
        target_issue = _seed_issue(session, ref_code="JS-CBE-2026-900030", status="in_progress")
        target_id = str(target_issue.id)
        secret_other_id = str(other_issue.id)
    finally:
        session.close()

    sup_hdr = _demo_headers(client, "supervisor.demo@janasetu.local")

    # Match against issue_attachments
    r1 = client.post(
        f"/api/v1/gov/issues/{target_id}/evidence",
        headers=sup_hdr,
        files={"file": ("reused_before.jpg", before_bytes, "image/jpeg")},
        data={"work_summary": "Uploading image matching an earlier citizen attachment."},
    )
    assert r1.status_code == 201
    sig1 = r1.json()["cv_signals"]
    assert sig1["before_evidence_hash_match"] is True
    assert sig1["previous_resolution_evidence_hash_match"] is False
    assert sig1["any_hash_reuse_detected"] is True
    assert "human review" in sig1["advisory_note"].lower()
    # Zero cross-issue private metadata leaked
    assert secret_other_id not in r1.text
    assert "JS-CBE-2026-SECRET-REF" not in r1.text
    assert "private-before.jpg" not in r1.text

    # Match against previous resolution_evidence
    r2 = client.post(
        f"/api/v1/gov/issues/{target_id}/evidence",
        headers=sup_hdr,
        files={"file": ("reused_res.png", res_bytes, "image/png")},
        data={"work_summary": "Uploading image matching prior resolution evidence."},
    )
    assert r2.status_code == 201
    sig2 = r2.json()["cv_signals"]
    assert sig2["before_evidence_hash_match"] is False
    assert sig2["previous_resolution_evidence_hash_match"] is True
    assert sig2["any_hash_reuse_detected"] is True
    assert secret_other_id not in r2.text
    assert "Secret work summary" not in r2.text
    assert "private-res.png" not in r2.text


def test_storage_failure_and_db_failure_rollback_cleanup(
    client, monkeypatch: pytest.MonkeyPatch
) -> None:
    session = get_session_factory()()
    try:
        iss = _seed_issue(session, ref_code="JS-CBE-2026-900040", status="in_progress")
        iss_id = str(iss.id)
    finally:
        session.close()

    sup_hdr = _demo_headers(client, "supervisor.demo@janasetu.local")
    img = _make_image_bytes("JPEG")

    # 1. Storage upload failure creates zero DB records
    def fail_upload(bucket: str, object_path: str, content: bytes, content_type: str) -> None:
        raise AppError(code="STORAGE_UPLOAD_FAILED", message="Storage down", status_code=502)

    monkeypatch.setattr(storage_service, "upload_private_object", fail_upload)
    r_fail = client.post(
        f"/api/v1/gov/issues/{iss_id}/evidence",
        headers=sup_hdr,
        files={"file": ("fail.jpg", img, "image/jpeg")},
        data={"work_summary": "Upload fails before DB insert."},
    )
    assert r_fail.status_code == 502
    session = get_session_factory()()
    try:
        assert session.query(ResolutionEvidence).count() == 0
    finally:
        session.close()

    # 2. DB commit failure triggers best-effort delete of newly uploaded object
    uploads, deletes = _mock_storage(monkeypatch)
    from sqlalchemy.orm import Session as SqlSession

    real_commit = SqlSession.commit

    def fail_commit(self):
        # Fail only the evidence commit (not demo-token or auth lookups)
        if any(isinstance(obj, ResolutionEvidence) for obj in self.new) or any(
            isinstance(obj, ResolutionEvidence) for obj in self.identity_map.values()
        ):
            raise RuntimeError("Simulated DB commit failure")
        return real_commit(self)

    monkeypatch.setattr(SqlSession, "commit", fail_commit)
    r_db_fail = client.post(
        f"/api/v1/gov/issues/{iss_id}/evidence",
        headers=sup_hdr,
        files={"file": ("cleanup.jpg", img, "image/jpeg")},
        data={"work_summary": "DB fails after Storage upload."},
    )
    assert r_db_fail.status_code == 500
    assert len(uploads) == 1
    assert len(deletes) == 1
    assert deletes[0] == (uploads[0][0], uploads[0][1])

    monkeypatch.setattr(SqlSession, "commit", real_commit)
    session = get_session_factory()()
    try:
        assert session.query(ResolutionEvidence).count() == 0
    finally:
        session.close()


def test_list_signed_url_isolation_expiry_and_platform_admin_blocked(
    client, monkeypatch: pytest.MonkeyPatch
) -> None:
    _mock_storage(monkeypatch)
    session = get_session_factory()()
    try:
        iss_1 = _seed_issue(session, ref_code="JS-CBE-2026-900050", status="in_progress")
        iss_2 = _seed_issue(session, ref_code="JS-CBE-2026-900051", status="in_progress")
        bucket = get_settings().storage_bucket_private
        ev_1 = ResolutionEvidence(
            issue_id=iss_1.id,
            submitted_by=uuid.UUID(DEMO_ROADS_OP_ID),
            storage_bucket=bucket,
            storage_path=f"resolution/{iss_1.id}/secret-ev-1.jpg",
            mime_type="image/jpeg",
            file_size_bytes=2000,
            sha256_hash="1" * 64,
            exif_metadata={"exif_present": False},
            work_summary="Evidence 1",
            is_public_permitted=False,
        )
        ev_2 = ResolutionEvidence(
            issue_id=iss_2.id,
            submitted_by=uuid.UUID(DEMO_ROADS_OP_ID),
            storage_bucket=bucket,
            storage_path=f"resolution/{iss_2.id}/secret-ev-2.jpg",
            mime_type="image/jpeg",
            file_size_bytes=2000,
            sha256_hash="2" * 64,
            exif_metadata={"exif_present": False},
            work_summary="Evidence 2",
            is_public_permitted=False,
        )
        session.add_all([ev_1, ev_2])
        session.commit()
        id_1, ev1_id, ev2_id = str(iss_1.id), str(ev_1.id), str(ev_2.id)
    finally:
        session.close()

    sup_hdr = _demo_headers(client, "supervisor.demo@janasetu.local")
    plat_hdr = _demo_headers(client, "platform.demo@janasetu.local")

    # List returns ONLY records for requested issue & hides raw paths/buckets
    r_list = client.get(f"/api/v1/gov/issues/{id_1}/evidence", headers=sup_hdr)
    assert r_list.status_code == 200
    assert len(r_list.json()["items"]) == 1
    assert r_list.json()["items"][0]["id"] == ev1_id
    assert "secret-ev-1.jpg" not in r_list.text
    assert "storage_path" not in r_list.text
    assert "storage_bucket" not in r_list.text

    # Signed URL succeeds with expiry <= 300s & no raw path/bucket
    r_sign = client.get(f"/api/v1/gov/issues/{id_1}/evidence/{ev1_id}/signed-url", headers=sup_hdr)
    assert r_sign.status_code == 200
    assert r_sign.json()["expires_in_seconds"] == 300
    assert "secret-ev-1.jpg" not in r_sign.text
    assert "storage_path" not in r_sign.text
    assert "storage_bucket" not in r_sign.text

    # Evidence belonging to another issue -> 404
    assert client.get(f"/api/v1/gov/issues/{id_1}/evidence/{ev2_id}/signed-url", headers=sup_hdr).status_code == 404

    # platform_admin blocked (403) on both list and signed-url
    assert client.get(f"/api/v1/gov/issues/{id_1}/evidence", headers=plat_hdr).status_code == 403
    assert client.get(f"/api/v1/gov/issues/{id_1}/evidence/{ev1_id}/signed-url", headers=plat_hdr).status_code == 403
