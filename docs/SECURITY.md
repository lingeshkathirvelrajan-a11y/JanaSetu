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
- **Demo Auth & Demo Admin (`config.py` / `auth.py`):** `demo-accounts` and `demo-token` return `404` in production, `DEMO_ADMIN_PASSWORD` is blank in production, and previously issued demo HS256 JWTs return `401 DEMO_AUTH_DISABLED`.
- **Public OpenAPI Docs (`main.py`):** When `settings.is_production` is `true`, `/docs`, `/redoc`, and `/openapi.json` are disabled (`404`). `GET /api/v1/health` remains available.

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
- Backend secrets (`DATABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_JWT_SECRET`, `DEMO_JWT_SECRET`, `GEMINI_API_KEY`) never enter frontend `VITE_*` files.
- Secret scans of frontend source and production bundles (`dist/assets/*.js`) in Day 5 Task 3 found **`0`** secret keys or service-role key leaks.

## 8. AI Module Security Controls (Modules 15–18 & `/gov/ai`)

- **Shared Safety (`ai_safety.py`):** Untrusted input sanitization (strips null bytes and common role/prompt delimiters) and defense-in-depth scrubbing of configured backend secrets (`GEMINI_API_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_JWT_SECRET`, `DEMO_JWT_SECRET`, `DEMO_ADMIN_PASSWORD`).
- **Module 15 (Assistant):** Requires authenticated user (`get_current_user`); passes **no DB session**; independent `assistant` rate-limit scope; pure React rendering (no `dangerouslySetInnerHTML`).
- **Module 16 (Complaint Analyzer):** Requires `issue:create` (citizen only); read-only; never auto-submits; omits private `address_text` and exact GPS coordinates from Gemini prompts; independent `complaint_analyzer` scope.
- **Module 17 (Visual Analyzer):** Requires `issue:create` (citizen only); bounded stream read (`max_upload_mb + 1`, default `5 MB`); guaranteed `file.close()`; Pillow decode + in-memory EXIF/GPS stripping; zero disk writes, zero Storage uploads, zero DB writes; independent `visual_analyzer` scope.
- **Module 18 (Civic Prediction):** Requires `analytics:view_scoped` (`dept_supervisor`, district/state/central/platform admins); fail-closed SQL scoping; zero PII, descriptions, private addresses, or exact coordinates in responses or AI prompts; `platform_admin` redaction preserved; read-only (zero DB writes); independent `civic_prediction` scope on `/explain` only.
- **Unified AI Hub (`/gov/ai`):** Protected by `ProtectedRoute` for the 6 government roles only; does not mount unauthorized M16/M17 analyzers; does not mount M18 or call prediction endpoints for `dept_operator`; reports API reachability only via `/api/v1/health`.

## 9. Security Test Coverage

- `test_auth_rbac.py` (`21` tests — ES256/HS256, alg confusion, expired/missing claims, JWKS outage, prod demo-auth block).
- `test_security_matrix.py` (`53` tests — 7-role RBAC matrix, `PATCH /me` mass-assignment safety, prod HTTPS & DB fail-fast checks).
- `test_health.py` (`6` tests — health payload hygiene, dev docs `200`, prod docs `404` + health `200`, `render.yaml` validation).
- `test_ai_assistant.py` & `test_ai_assistant_service.py` (`40` tests — auth, fallbacks, prompt safety, rate limits).
- `test_ai_complaint_analyzer.py` & `test_ai_complaint_analyzer_api.py` (`50` tests — citizen-only RBAC, PII exclusion, rate limits, fallbacks).
- `test_ai_visual_analyzer.py` & `test_ai_visual_analyzer_api.py` (`25` tests — bounded upload, EXIF strip, `400`/`413`/`429`, zero writes).
- `test_civic_prediction_service.py` & `test_civic_prediction_api.py` (`11` tests — scoping, redaction, insufficient data, anonymized prompt, `429`, zero writes).
- `test_public_transparency.py`, `test_admin_oversight.py`, `test_civic_intelligence.py`, `test_attachments.py`, `test_evidence_and_verification.py`, `test_independent_verification.py`, `test_notifications.py`, `test_notification_events.py`.
- **Test inventory & status (Day 6 Task 4 completed regression):** `30` Pytest files (**`313 passed, 0 failed, 0 skipped`**, `2` warnings), `11` Playwright specs (**`41 passed, 0 failed, 0 skipped`**), frontend TypeScript typecheck **passed**, and frontend production build **passed** (with the previously documented large-bundle warning).

## 10. Known Limitations & Open Risks

1. **In-memory AI rate limiting:** `SlidingWindowRateLimiter` stores buckets per Python worker process and is **not** distributed across multiple workers or replicas. Multi-worker deployments should enforce limits via Redis or an edge/API gateway.
2. **No global HTTP rate-limiting middleware:** Non-AI endpoints currently lack global HTTP rate limiting (recommended before untrusted public production traffic).
3. **`SUPABASE_ALLOW_LEGACY_HS256` compatibility flag:** Defaults to `"true"` in `config.py` and `render.yaml` (inactive unless `SUPABASE_JWT_SECRET` is configured). HS256 legacy support has **not** been universally disabled; set `SUPABASE_ALLOW_LEGACY_HS256=false` in Render Dashboard if the deployed Supabase project exclusively issues ES256 tokens.
4. **Frontend dependency advisories:** `npm audit --omit=dev` (Day 6 Task 2) reported **`2` vulnerabilities (`1` high transitive `react-router`, `1` moderate direct `react-router-dom`)**. SSR-only advisories do not apply to this client-only SPA; the breaking React Router v7 upgrade remains deferred.
5. **Backend dependency audit pending:** `pip-audit` is not installed in `backend/.venv`, so automated backend CVE scanning has not been completed.
6. **Live Gemini integration untested locally:** No `GEMINI_API_KEY` is configured in the local environment; external Gemini calls have not been verified live.
7. **Deployment prerequisites:** Configure exact HTTPS `CORS_ORIGINS`, Supabase Auth Redirect URLs, and optional `sync: false` secrets manually in Render/Vercel dashboards before going live.
