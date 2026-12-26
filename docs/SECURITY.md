# JanaSetu — Security Architecture & Controls

## 1. Authentication & JWT Verification (`backend/app/core/security.py`)

- **Algorithm-routed verification (no confusion/fallback):**
  - `ES256` (Supabase active `ECC P-256` signing key) → verified via `PyJWKClient` against `<SUPABASE_URL>/auth/v1/.well-known/jwks.json`. Requires `kid`, validates `iss`, `aud="authenticated"`, `sub`, `exp`, `iat`, and `role == "authenticated"`. Fails closed (`503 AUTH_PROVIDER_UNAVAILABLE`) on JWKS outage.
  - `HS256` (`iss == "janasetu-local-demo"`) → accepted **only** when `APP_ENV != "production"`, `DEMO_AUTH_ENABLED=true`, and `len(DEMO_JWT_SECRET) >= 32`.
  - `HS256` (other issuers) → gated legacy Supabase compatibility only when `SUPABASE_ALLOW_LEGACY_HS256=true` and `SUPABASE_JWT_SECRET` is set (never reuses `DEMO_JWT_SECRET`).
  - Any other algorithm (`none`, `HS512`, etc.) → `401 UNSUPPORTED_ALGORITHM`.
- **Self-registration safety:** `POST /api/v1/auth/sync-profile` unconditionally assigns `citizen` only; elevated government/admin roles cannot be self-requested.

## 2. Authorization, RBAC & Isolation

- **8 canonical roles:** `public_visitor`, `citizen`, `dept_operator`, `dept_supervisor`, `district_admin`, `state_admin`, `central_admin`, `platform_admin`.
- **Backend-enforced permissions:** Every protected endpoint uses `get_current_user`, `require_roles`, or `require_permission` backed by authoritative DB role assignments (never trusts client-supplied roles or user IDs).
- **Ownership anti-enumeration:** Non-owned citizen issues, attachments, and notifications return unified `404 NOT_FOUND`.
- **Fail-closed government scoping (`scope_service.py`):** Empty or invalid department/region assignments evaluate to `false()` (zero rows). Regional subtrees use cycle-safe BFS expansion.
- **`platform_admin` redaction:** Technical admins without operational gov roles are blocked from private evidence photos (`403`), dispute queues (`403`), status updates (`403`), and exact addresses/coordinates/descriptions.
- **Separation of duties:** `verification_service.py` blocks self-verification (`403 FORBIDDEN_SELF_VERIFICATION`). `feedback_dispute_service.py` blocks self-community-feedback (`403 FORBIDDEN_SELF_COMMUNITY_FEEDBACK`).

## 3. Production Fail-Fast Guards

- **Database (`database.py`):** When `APP_ENV=production`, missing/empty/whitespace `DATABASE_URL` or any `sqlite:*` URL raises `RuntimeError` immediately (no silent SQLite fallback).
- **Supabase URL (`config.py`):** `is_supabase_url_valid` enforces `https://` when `APP_ENV=production` (allows `http://` only in dev/test).
- **Demo Auth (`config.py` / `auth.py`):** `demo-accounts` and `demo-token` return `404` in production, and previously issued demo JWTs return `401 DEMO_AUTH_DISABLED`.

## 4. CORS, Headers & Error Handling

- **CORS (`main.py`):** Explicit `CORS_ORIGINS` allowlist — no wildcard `*`.
- **Vercel Headers (`frontend/vercel.json`):** `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, `X-Frame-Options: DENY`, `Permissions-Policy: camera=(), microphone=(), geolocation=(self)`, and `Strict-Transport-Security`.
- **Error Envelope (`errors.py`):** Unexpected `500` errors log tracebacks strictly server-side and return generic structured JSON to clients.

## 5. Private Evidence Upload & Storage Security

- Allows only **JPEG, PNG, WebP** up to **5 MB** (bounded stream read prevents memory exhaustion).
- Validates extension, declared MIME type, actual byte decode via Pillow, dimensions, and decompression-bomb protections.
- Computes **SHA-256** from original uploaded bytes; extracts available EXIF without inventing values.
- Stored under random UUID paths inside private bucket `janasetu-evidence-private` (`x-upsert: false`); zero permanent public URLs exposed.
- Downloads use backend-generated short-lived signed URLs clamped to **60–300 seconds**.
- Failed DB writes execute best-effort Storage cleanup to avoid orphaned objects.
- Exact SHA-256 reuse checks and OpenCV `cv_advisory_v1` signals are strictly **advisory** (never auto-approve/auto-reject or leak cross-issue details).

## 6. Privacy, Notifications & Audit Redaction

- **Public APIs (`public_service.py`):** Strictly query `is_public == True`, use rounded `public_lat`/`public_lng` (~110 m grid), omit all PII/titles/descriptions/addresses/internal notes/comments/storage paths.
- **Notifications (`notification_service.py`):** Omit `user_id`, filter strictly by caller `user_id`, exclude `is_internal=True` staff notes, omit raw descriptions/messages/reasons/remarks/filenames/URLs, and scope reviewer alerts without cross-department broadcasting.
- **Audit Logs (`admin_service.py`):** Standard timestamped relational PostgreSQL records (not claimed as blockchain). Recursively redact sensitive keys (`email`, `phone`, `token`, `signed_url`, etc.) and omit `actor_id` / `request_id`.

## 7. Environment Variable Separation & Hygiene

- `.gitignore` excludes `.env`, `.env.*` (except `.env.example`), `*.sqlite`/`*.db`, `node_modules/`, `.venv/`, `dist/`, `playwright-report/`, and `test-results/`.
- Backend secrets (`DATABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_JWT_SECRET`, `DEMO_JWT_SECRET`) never enter frontend `VITE_*` files.
- Secret scan in Day 14 Task 4 found **`0`** secret keys, hardcoded JWTs, credentialed DB URLs, or private key blocks across source, test, config, SQL, and documentation files.

## 8. Security Test Coverage

- `test_auth_rbac.py` (ES256/HS256, alg confusion, expired/missing claims, JWKS outage, prod demo-auth block).
- `test_security_matrix.py` (49-case 7-role RBAC GET matrix, `PATCH /me` language security & mass-assignment safety, prod HTTPS check, prod DB fail-fast).
- `test_public_transparency.py` (zero-PII sentinel sweep, non-public exclusion, SQLi-like filters, malformed UUIDs).
- `test_admin_oversight.py` & `test_civic_intelligence.py` (cross-scope probes, recursive redaction, parameter bounds).
- `test_attachments.py`, `test_evidence_and_verification.py`, `test_independent_verification.py` (upload validation, reuse flags, anti-self-verify).
- `test_notifications.py` & `test_notification_events.py` (ownership isolation, internal-note exclusion, atomic rollback).
- **Automated suite status:** `180 passed, 0 failed` Pytest + `12/12` Playwright E2E (exit `0`).

## 9. Manual Deployment Prerequisites & Open Risks

- Configure exact HTTPS `CORS_ORIGINS` and Supabase Auth Redirect URLs after deploying Vercel/Render.
- Add edge/app HTTP rate limiting before untrusted public production traffic (currently absent).
- Evaluate upgrading `react-router-dom` `6.x` → `7.x` (`npm audit --omit=dev` reports 2 advisories; SSR-only advisory does not apply to this client SPA).
- Disable `SUPABASE_ALLOW_LEGACY_HS256` (`false`) once legacy HS256 tokens are no longer required.
- Initialize Git before pushing to GitHub and verify no `.env` files are staged.
