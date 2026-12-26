"""Day 5 Task 2 tests: private evidence image validation, Storage mocking, SHA-256 & cleanup."""

from __future__ import annotations

import hashlib
import uuid
from io import BytesIO

import pytest
from PIL import Image

from app.core.database import get_session_factory
from app.core.errors import AppError
from app.models.entities import AuditLog, IssueAttachment
from tests.conftest import make_test_jwt

CAT_ROADS = "60000000-0000-0000-0000-000000000001"
WARD_W01 = "30000000-0000-0000-0000-000000000007"


def _make_image_bytes(fmt: str, size: tuple[int, int] = (64, 48), color: tuple[int, int, int] = (20, 80, 140)) -> bytes:
    buf = BytesIO()
    img = Image.new("RGB", size, color=color)
    img.save(buf, format=fmt)
    return buf.getvalue()


def _setup_citizen_and_issue(client, email: str) -> tuple[dict, str, str]:
    uid = str(uuid.uuid4())
    tok = make_test_jwt(uid, email, full_name="Evidence Citizen")
    headers = {"Authorization": f"Bearer {tok}"}
    assert client.post("/api/v1/auth/sync-profile", headers=headers, json={}).status_code == 200
    created = client.post(
        "/api/v1/issues",
        headers=headers,
        json={
            "title": "Damaged kerb at corner",
            "description": "Broken footpath kerb stones creating hazard for pedestrians near junction.",
            "category_id": CAT_ROADS,
            "region_id": WARD_W01,
            "latitude": 11.0168,
            "longitude": 76.9674,
            "asset_class_hint": "local_road",
        },
    )
    assert created.status_code == 201
    return headers, uid, created.json()["id"]


@pytest.fixture()
def mock_storage(monkeypatch: pytest.MonkeyPatch):
    """Capture Storage calls completely offline — never touch real Supabase bucket."""
    calls = {"uploads": [], "deletes": []}

    def fake_upload(bucket: str, object_path: str, content: bytes, content_type: str) -> None:
        calls["uploads"].append(
            {"bucket": bucket, "object_path": object_path, "size": len(content), "content_type": content_type}
        )

    def fake_delete(bucket: str, object_path: str) -> bool:
        calls["deletes"].append({"bucket": bucket, "object_path": object_path})
        return True

    monkeypatch.setattr("app.services.storage_service.upload_private_object", fake_upload)
    monkeypatch.setattr("app.services.storage_service.delete_private_object", fake_delete)
    return calls


@pytest.mark.parametrize(
    "pil_fmt,filename,mime,expected_mime,expected_ext",
    [
        ("JPEG", "pothole.jpg", "image/jpeg", "image/jpeg", "jpg"),
        ("PNG", "drain.png", "image/png", "image/png", "png"),
        ("WEBP", "lamp.webp", "image/webp", "image/webp", "webp"),
    ],
)
def test_valid_jpeg_png_webp_upload_and_metadata(
    client, mock_storage, pil_fmt, filename, mime, expected_mime, expected_ext
) -> None:
    headers, uid, issue_id = _setup_citizen_and_issue(client, f"{expected_ext}@example.com")
    raw = _make_image_bytes(pil_fmt, size=(80, 60))
    expected_sha = hashlib.sha256(raw).hexdigest()

    resp = client.post(
        f"/api/v1/issues/{issue_id}/attachments",
        headers=headers,
        files={"file": (filename, raw, mime)},
    )
    assert resp.status_code == 201
    body = resp.json()

    assert body["issue_id"] == issue_id
    assert body["storage_bucket"] == "janasetu-evidence-private"
    assert body["storage_path"].startswith(f"issues/{issue_id}/")
    assert body["storage_path"].endswith(f".{expected_ext}")
    assert filename not in body["storage_path"]  # unpredictable UUID filename
    assert body["mime_type"] == expected_mime
    assert body["file_size_bytes"] == len(raw)
    assert body["sha256_hash"] == expected_sha
    assert body["width_px"] == 80
    assert body["height_px"] == 60
    assert body["exif_metadata"] == {"exif_present": False}
    assert body["is_public_permitted"] is False
    assert "public_url" not in body and "service_role" not in resp.text.lower()

    assert len(mock_storage["uploads"]) == 1
    session = get_session_factory()()
    try:
        row = session.get(IssueAttachment, uuid.UUID(body["id"]))
        assert row is not None and row.uploaded_by == uuid.UUID(uid)
        assert session.query(AuditLog).filter(AuditLog.entity_id == row.id, AuditLog.action == "issue.attachment_uploaded").count() == 1
    finally:
        session.close()


def test_file_larger_than_5mb_rejected_413(client, mock_storage) -> None:
    headers, _, issue_id = _setup_citizen_and_issue(client, "big@example.com")
    oversized = b"\xff\xd8\xff\xe0" + (b"A" * (5 * 1024 * 1024 + 10))
    resp = client.post(
        f"/api/v1/issues/{issue_id}/attachments",
        headers=headers,
        files={"file": ("huge.jpg", oversized, "image/jpeg")},
    )
    assert resp.status_code == 413
    assert resp.json()["error"]["code"] == "FILE_TOO_LARGE"
    assert mock_storage["uploads"] == []


def test_unsupported_format_rejected_400(client, mock_storage) -> None:
    headers, _, issue_id = _setup_citizen_and_issue(client, "unsup@example.com")
    resp = client.post(
        f"/api/v1/issues/{issue_id}/attachments",
        headers=headers,
        files={"file": ("doc.pdf", b"%PDF-1.4 fake", "application/pdf")},
    )
    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "UNSUPPORTED_FILE_TYPE"
    assert mock_storage["uploads"] == []


def test_mime_and_actual_format_mismatch_rejected(client, mock_storage) -> None:
    headers, _, issue_id = _setup_citizen_and_issue(client, "mismatch@example.com")
    png_bytes = _make_image_bytes("PNG")
    # Real bytes are PNG, but filename & declared MIME lie and say JPEG
    resp = client.post(
        f"/api/v1/issues/{issue_id}/attachments",
        headers=headers,
        files={"file": ("fake.jpg", png_bytes, "image/jpeg")},
    )
    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "FILE_FORMAT_MISMATCH"
    assert mock_storage["uploads"] == []


def test_corrupted_image_rejected(client, mock_storage) -> None:
    headers, _, issue_id = _setup_citizen_and_issue(client, "corrupt@example.com")
    resp = client.post(
        f"/api/v1/issues/{issue_id}/attachments",
        headers=headers,
        files={"file": ("broken.png", b"not actually a png image stream", "image/png")},
    )
    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "INVALID_IMAGE"
    assert mock_storage["uploads"] == []


def test_unauthorized_and_non_owner_rejected(client, mock_storage) -> None:
    _headers_a, _, issue_id = _setup_citizen_and_issue(client, "own.att@example.com")
    raw = _make_image_bytes("PNG")

    # Unauthenticated -> 401
    r_unauth = client.post(
        f"/api/v1/issues/{issue_id}/attachments",
        files={"file": ("x.png", raw, "image/png")},
    )
    assert r_unauth.status_code == 401

    # Different citizen -> 404 (cannot attach evidence to someone else's issue)
    other_uid = str(uuid.uuid4())
    other_tok = make_test_jwt(other_uid, "other.att@example.com")
    other_hdr = {"Authorization": f"Bearer {other_tok}"}
    assert client.post("/api/v1/auth/sync-profile", headers=other_hdr, json={}).status_code == 200
    r_other = client.post(
        f"/api/v1/issues/{issue_id}/attachments",
        headers=other_hdr,
        files={"file": ("x.png", raw, "image/png")},
    )
    assert r_other.status_code == 404
    assert mock_storage["uploads"] == []

    # Government operator (no issue:create permission) -> 403
    op_tok = client.post("/api/v1/auth/demo-token", json={"email": "operator.demo@janasetu.local"}).json()["access_token"]
    r_op = client.post(
        f"/api/v1/issues/{issue_id}/attachments",
        headers={"Authorization": f"Bearer {op_tok}"},
        files={"file": ("x.png", raw, "image/png")},
    )
    assert r_op.status_code == 403
    assert mock_storage["uploads"] == []


def test_storage_upload_failure_returns_502_and_writes_no_db_row(client, monkeypatch: pytest.MonkeyPatch) -> None:
    headers, _, issue_id = _setup_citizen_and_issue(client, "storfail@example.com")

    def boom(*_args, **_kwargs):
        raise AppError(code="STORAGE_UPLOAD_FAILED", message="Private storage rejected the evidence upload.", status_code=502)

    monkeypatch.setattr("app.services.storage_service.upload_private_object", boom)

    resp = client.post(
        f"/api/v1/issues/{issue_id}/attachments",
        headers=headers,
        files={"file": ("ok.png", _make_image_bytes("PNG"), "image/png")},
    )
    assert resp.status_code == 502
    assert resp.json()["error"]["code"] == "STORAGE_UPLOAD_FAILED"

    session = get_session_factory()()
    try:
        assert session.query(IssueAttachment).count() == 0
    finally:
        session.close()


def test_db_failure_after_upload_triggers_storage_cleanup(client, mock_storage, monkeypatch: pytest.MonkeyPatch) -> None:
    headers, _, issue_id = _setup_citizen_and_issue(client, "cleanup@example.com")

    def fail_persist(*_args, **_kwargs):
        raise RuntimeError("Simulated DB failure after Storage upload")

    monkeypatch.setattr("app.repositories.issue_repository.persist_attachment", fail_persist)

    resp = client.post(
        f"/api/v1/issues/{issue_id}/attachments",
        headers=headers,
        files={"file": ("ok.jpg", _make_image_bytes("JPEG"), "image/jpeg")},
    )
    assert resp.status_code == 500
    assert resp.json()["error"]["code"] == "ATTACHMENT_PERSIST_FAILED"

    # Exactly one upload followed by cleanup delete of the same object path
    assert len(mock_storage["uploads"]) == 1
    assert len(mock_storage["deletes"]) == 1
    assert mock_storage["deletes"][0]["object_path"] == mock_storage["uploads"][0]["object_path"]
    assert mock_storage["deletes"][0]["bucket"] == "janasetu-evidence-private"

    session = get_session_factory()()
    try:
        assert session.query(IssueAttachment).count() == 0
    finally:
        session.close()


def test_cleanup_failure_does_not_mask_original_db_error(client, mock_storage, monkeypatch: pytest.MonkeyPatch) -> None:
    headers, _, issue_id = _setup_citizen_and_issue(client, "cleanfail@example.com")

    def fail_persist(*_args, **_kwargs):
        raise RuntimeError("DB failure")

    def fail_delete(*_args, **_kwargs):
        raise RuntimeError("Storage delete failed too")

    monkeypatch.setattr("app.repositories.issue_repository.persist_attachment", fail_persist)
    monkeypatch.setattr("app.services.storage_service.delete_private_object", fail_delete)

    resp = client.post(
        f"/api/v1/issues/{issue_id}/attachments",
        headers=headers,
        files={"file": ("ok.webp", _make_image_bytes("WEBP"), "image/webp")},
    )
    assert resp.status_code == 500
    assert resp.json()["error"]["code"] == "ATTACHMENT_PERSIST_FAILED"
