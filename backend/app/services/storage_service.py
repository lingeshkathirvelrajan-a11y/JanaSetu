"""Backend-only Supabase Private Storage client using httpx.

Security Guarantees:
- Uses `SUPABASE_SERVICE_ROLE_KEY` exclusively server-side (never exposed to clients).
- Uploads ONLY to the private bucket (`janasetu-evidence-private`) with `x-upsert: false`.
- Never creates public URLs and never logs secrets or file contents.
"""

from __future__ import annotations

import logging

import httpx

from app.core.config import get_settings
from app.core.errors import AppError

logger = logging.getLogger("janasetu.storage")

DEFAULT_TIMEOUT_SECONDS = 15.0
DEFAULT_SIGNED_URL_EXPIRES_SECONDS = 300


def _resolve_signed_url(base_url: str, raw_signed_path: str) -> str:
    """Normalize Supabase Storage's returned `signedURL` into an absolute HTTPS URL."""
    cleaned = raw_signed_path.strip()
    if cleaned.startswith("https://") or cleaned.startswith("http://"):
        return cleaned
    if cleaned.startswith("/storage/v1/"):
        return f"{base_url}{cleaned}"
    if cleaned.startswith("/"):
        return f"{base_url}/storage/v1{cleaned}"
    return f"{base_url}/storage/v1/{cleaned}"


def create_signed_download_url(
    bucket: str,
    object_path: str,
    expires_in_seconds: int = DEFAULT_SIGNED_URL_EXPIRES_SECONDS,
) -> tuple[str, int]:
    """Generate a short-lived signed download URL for a private Supabase Storage object.

    Security Guarantees:
    - Uses server-side `SUPABASE_SERVICE_ROLE_KEY` exclusively.
    - Never logs signed URLs, query tokens, or credentials.
    - Clamps expiry strictly to `[60, 300]` seconds.
    """
    settings = get_settings()
    safe_expiry = max(60, min(int(expires_in_seconds), DEFAULT_SIGNED_URL_EXPIRES_SECONDS))
    headers = _storage_headers(content_type="application/json")
    url = f"{settings.normalized_supabase_url}/storage/v1/object/sign/{bucket}/{object_path}"

    try:
        with httpx.Client(timeout=DEFAULT_TIMEOUT_SECONDS) as client:
            response = client.post(url, json={"expiresIn": safe_expiry}, headers=headers)
    except httpx.HTTPError as exc:
        logger.warning("Storage sign-url network error (%s)", type(exc).__name__)
        raise AppError(
            code="STORAGE_SIGN_FAILED",
            message="Could not generate a temporary view link for this evidence file.",
            status_code=502,
        ) from exc

    if response.status_code == 404:
        raise AppError(
            code="STORAGE_OBJECT_NOT_FOUND",
            message="Evidence file could not be found in private storage.",
            status_code=404,
        )

    if response.status_code not in (200, 201):
        logger.warning("Storage sign-url rejected (status=%s)", response.status_code)
        raise AppError(
            code="STORAGE_SIGN_FAILED",
            message="Private storage could not generate a temporary view link.",
            status_code=502,
        )

    try:
        payload = response.json()
        raw_signed = payload.get("signedURL") or payload.get("signedUrl")
    except ValueError:
        raw_signed = None

    if not isinstance(raw_signed, str) or not raw_signed.strip():
        logger.warning("Storage sign-url response missing signedURL field")
        raise AppError(
            code="STORAGE_SIGN_FAILED",
            message="Private storage returned an invalid temporary link response.",
            status_code=502,
        )

    signed_url = _resolve_signed_url(settings.normalized_supabase_url, raw_signed)
    return signed_url, safe_expiry


def _storage_headers(content_type: str | None = None) -> dict[str, str]:
    settings = get_settings()
    secret_key = settings.supabase_service_role_key.strip()
    if not settings.is_supabase_url_valid or not secret_key:
        raise AppError(
            code="STORAGE_NOT_CONFIGURED",
            message="Private evidence storage is not configured on the backend.",
            status_code=503,
        )
    headers = {
        "apikey": secret_key,
        "Authorization": f"Bearer {secret_key}",
    }
    if content_type:
        headers["Content-Type"] = content_type
    return headers


def upload_private_object(
    bucket: str,
    object_path: str,
    content: bytes,
    content_type: str,
) -> None:
    """Upload bytes to a private Supabase Storage bucket without overwriting existing objects."""
    settings = get_settings()
    headers = _storage_headers(content_type=content_type)
    headers["x-upsert"] = "false"

    url = f"{settings.normalized_supabase_url}/storage/v1/object/{bucket}/{object_path}"
    try:
        with httpx.Client(timeout=DEFAULT_TIMEOUT_SECONDS) as client:
            response = client.post(url, content=content, headers=headers)
    except httpx.HTTPError as exc:
        logger.warning("Storage upload network error (%s) for path=%s", type(exc).__name__, object_path)
        raise AppError(
            code="STORAGE_UPLOAD_FAILED",
            message="Could not upload evidence file to private storage. Please try again.",
            status_code=502,
        ) from exc

    if response.status_code not in (200, 201):
        logger.warning("Storage upload rejected (status=%s) for path=%s", response.status_code, object_path)
        raise AppError(
            code="STORAGE_UPLOAD_FAILED",
            message="Private storage rejected the evidence upload.",
            status_code=502,
        )


def delete_private_object(bucket: str, object_path: str) -> bool:
    """Best-effort deletion of an uploaded private object (used on DB rollback cleanup)."""
    settings = get_settings()
    try:
        headers = _storage_headers(content_type="application/json")
        url = f"{settings.normalized_supabase_url}/storage/v1/object/{bucket}"
        with httpx.Client(timeout=DEFAULT_TIMEOUT_SECONDS) as client:
            response = client.request("DELETE", url, json={"prefixes": [object_path]}, headers=headers)
        if response.status_code in (200, 204):
            return True
        logger.warning("Storage cleanup returned status=%s for path=%s", response.status_code, object_path)
        return False
    except Exception as exc:
        logger.warning("Storage cleanup failed (%s) for path=%s", type(exc).__name__, object_path)
        return False


def download_private_object(
    bucket: str,
    object_path: str,
    max_bytes: int = 5 * 1024 * 1024,
) -> bytes | None:
    """Best-effort bounded in-memory download for authorized server-side CV comparison.

    Returns `None` on network error, missing object, or oversized payload without
    exposing credentials, paths, or bytes in logs.
    """
    settings = get_settings()
    try:
        headers = _storage_headers()
        url = f"{settings.normalized_supabase_url}/storage/v1/object/authenticated/{bucket}/{object_path}"
        with httpx.Client(timeout=DEFAULT_TIMEOUT_SECONDS) as client:
            with client.stream("GET", url, headers=headers) as response:
                if response.status_code != 200:
                    logger.warning("Storage download skipped (status=%s)", response.status_code)
                    return None
                chunks: list[bytes] = []
                total = 0
                for chunk in response.iter_bytes():
                    total += len(chunk)
                    if total > max_bytes:
                        logger.warning("Storage download exceeded bounded limit")
                        return None
                    chunks.append(chunk)
                return b"".join(chunks)
    except Exception as exc:
        logger.warning("Storage download failed (%s)", type(exc).__name__)
        return None
