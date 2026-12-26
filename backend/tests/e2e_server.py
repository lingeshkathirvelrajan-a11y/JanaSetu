"""Isolated local E2E backend server for Playwright browser tests (Day 14 Task 3).

Safety Guarantees:
- Runs strictly on `127.0.0.1:8001` with a fresh temporary SQLite database.
- Never reads or connects to `backend/.env`, live Supabase PostgreSQL, or live Storage.
- Monkeypatches `storage_service` to an in-memory store strictly inside this process.
- Uses an offline throwaway `DEMO_JWT_SECRET` generated only for this local E2E run.
"""

from __future__ import annotations

import atexit
import os
import signal
import sys
import tempfile
from pathlib import Path

# Ensure `app` package is importable when executed directly as a script
BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

# Override environment strictly BEFORE importing app settings/database
TMP_DIR = Path(tempfile.gettempdir()) / "janasetu_playwright_e2e"
TMP_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = TMP_DIR / "janasetu_e2e.sqlite"
if DB_PATH.exists():
    DB_PATH.unlink()

os.environ["APP_ENV"] = "development"
os.environ["DEBUG"] = "false"
os.environ["DATABASE_URL"] = f"sqlite:///{DB_PATH.as_posix()}"
os.environ["SUPABASE_URL"] = ""
os.environ["SUPABASE_ANON_KEY"] = ""
os.environ["SUPABASE_SERVICE_ROLE_KEY"] = ""
os.environ["SUPABASE_JWT_SECRET"] = ""
os.environ["SUPABASE_ALLOW_LEGACY_HS256"] = "false"
os.environ["DEMO_AUTH_ENABLED"] = "true"
os.environ["DEMO_JWT_SECRET"] = "playwright-e2e-offline-only-demo-secret-32chars"
os.environ["DEMO_ADMIN_EMAIL"] = "admin@janasetu.demo"
os.environ["DEMO_ADMIN_PASSWORD"] = "JanaSetu@Admin2027"
os.environ["DEMO_ADMIN_TARGET_EMAIL"] = "platform.demo@janasetu.local"
os.environ["CORS_ORIGINS"] = "http://127.0.0.1:4173,http://localhost:4173"

import uvicorn  # noqa: E402
from fastapi.responses import Response  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.services import storage_service  # noqa: E402

get_settings.cache_clear()

# In-memory private storage mock (zero external network or Supabase calls)
_MOCK_OBJECTS: dict[tuple[str, str], tuple[bytes, str]] = {}


def _mock_upload(bucket: str, object_path: str, content: bytes, content_type: str) -> None:
    _MOCK_OBJECTS[(bucket, object_path)] = (content, content_type)


def _mock_delete(bucket: str, object_path: str) -> bool:
    return _MOCK_OBJECTS.pop((bucket, object_path), None) is not None


def _mock_download(bucket: str, object_path: str, max_bytes: int = 5 * 1024 * 1024) -> bytes | None:
    entry = _MOCK_OBJECTS.get((bucket, object_path))
    if not entry:
        return None
    data, _ = entry
    return data if len(data) <= max_bytes else None


def _mock_sign(bucket: str, object_path: str, expires_in_seconds: int = 300) -> tuple[str, int]:
    safe_expiry = max(60, min(int(expires_in_seconds), 300))
    return f"http://127.0.0.1:8001/api/v1/__e2e_mock_storage__/{bucket}/{object_path}", safe_expiry


storage_service.upload_private_object = _mock_upload  # type: ignore[assignment]
storage_service.delete_private_object = _mock_delete  # type: ignore[assignment]
storage_service.download_private_object = _mock_download  # type: ignore[assignment]
storage_service.create_signed_download_url = _mock_sign  # type: ignore[assignment]

from app.core.database import get_engine  # noqa: E402
from app.main import app  # noqa: E402


def _cleanup_temp_db() -> None:
    try:
        get_engine().dispose()
    except Exception:
        pass
    try:
        if DB_PATH.exists():
            DB_PATH.unlink()
    except Exception:
        pass


atexit.register(_cleanup_temp_db)


@app.get("/api/v1/__e2e_mock_storage__/{bucket}/{object_path:path}", include_in_schema=False)
def _serve_mock_storage(bucket: str, object_path: str) -> Response:
    entry = _MOCK_OBJECTS.get((bucket, object_path))
    if entry is None:
        return Response(status_code=404)
    data, mime = entry
    return Response(content=data, media_type=mime)


if __name__ == "__main__":
    config = uvicorn.Config(app, host="127.0.0.1", port=8001, log_level="warning")
    server = uvicorn.Server(config)

    def _request_exit(_signum, _frame) -> None:
        server.should_exit = True

    signal.signal(signal.SIGINT, _request_exit)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, _request_exit)

    try:
        server.run()
    finally:
        _cleanup_temp_db()
