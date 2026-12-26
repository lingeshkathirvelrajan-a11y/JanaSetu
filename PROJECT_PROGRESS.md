# PROJECT PROGRESS — JANASETU (जनसेतु)

Living tracker of completed work, verification status, errors resolved, and upcoming tasks across the 15-day JanaSetu prototype schedule.

**Current Phase:** **15-Day Prototype Complete (Days 1–15 VERIFIED)** — `180 passed` Pytest (exit `0`), Playwright `12/12` E2E (exit `0`), `typecheck` & `build` pass, live dev smoke check (`HEALTH: ok`, `OPENAPI_OPS: 69`), `vercel.json` & `render.yaml` ready, `README.md` + 6 `docs/*.md` verified  
**Next Milestone:** Manual external steps only (Git init/push, Vercel/Render hosting setup, Supabase Redirect URLs & warm-up before live demo) *(STOP — all prototype development complete.)*

---

## Phase Summary Table

| Day | Phase | Status | Notes |
| :---: | :--- | :---: | :--- |
| **Day 1** | Project Foundation & Blueprint | `VERIFIED` | All 9 `.md` files present & internally consistent |
| **Day 2** | Project Structure & App Initialisation | `COMPLETED` | `frontend/` & `backend/` built, health check live, Pytest & Vite build pass |
| **Day 3** | Database Schema, Supabase & Seed Data | `VERIFIED` | Live `JanaSetu-India` check: 27/27 tables, 27/27 RLS enabled, 9/9 policies, 63 FKs, 71 indexes, 14/14 seed counts, `pgcrypto` in `extensions`, Haversine fallback |
| **Day 4** | Authentication, RBAC & Protected Routes | `VERIFIED` | Live ES256 JWKS (`200 OK`), real Supabase login, `sync-profile` → `/me` flow, session persistence after refresh, DB-backed RBAC (8 roles) |
| **Day 5** | Citizen Portal – Reporting & Uploads | `VERIFIED` | Tasks 1–3 complete: `POST /api/v1/issues`, `POST /api/v1/issues/{id}/attachments`, Leaflet Coimbatore map picker, `44 passed` Pytest, `npm run build` pass, 2 live issues & 1 private JPEG verified |
| **Day 6** | Intelligent Issue Management | `VERIFIED` | Tasks 1–4 complete: `duplicate_service.py`, `priority_service.py` (v2), `routing_service.py` (Option A), `/issues/duplicate-check`, `/routing/preview`, `77 passed` Pytest, `npm run build` pass, read-only live HTTP verified |
| **Day 7** | Citizen Dashboard, Tracking & Communication | `VERIFIED` | Tasks 1–4 complete: live `/citizen` KPIs & paginated My Reports, `/citizen/issues/:id`, chronological timeline, short-lived signed-URL evidence viewing (300s), public message thread, `82 passed` Pytest, `typecheck` & `build` pass, live read-only signed-URL + HTTP RBAC verified |
| **Day 8** | Government Operations Portal | `VERIFIED` | Tasks 1–5 complete: `scope_service.py`, `issue_state_service.py`, `gov_workflow_service.py`, 15 `/api/v1/gov/*` routes, `/gov`, `/gov/queue`, `/gov/analytics`, `/gov/issues/:id`, `91 passed` Pytest, `typecheck` & `build` pass, live GET-only RBAC & redaction verified |
| **Day 9** | Verification & Accountability (Evidence/OpenCV) | `VERIFIED` | Tasks 1–5 complete: private resolution evidence upload, SHA-256 reuse check, `cv_advisory_v1` OpenCV signals, independent human verification (`403` self-verify block), frontend `ResolutionEvidenceSection`, `107 passed` Pytest at Task 4/5 completion, `typecheck` & `build` pass |
| **Day 10** | Feedback, Disputes & Reopening | `VERIFIED` | Tasks 1–3 + Finalization complete: reporter feedback (`resolved -> closed` optional confirmation), disputes (`pending_verification`/`resolved -> disputed`), scoped gov review (`under_review`/`upheld_reopened`/`dismissed`), independent community feedback APIs, frontend citizen & gov dispute UIs (`/gov/disputes`), full `dispute -> reopen -> re-verify` loop verified (`114 passed` Pytest, `typecheck` & `build` pass, live OpenAPI verified) |
| **Day 11** | Public Transparency Portal | `VERIFIED` | Tasks 1–2 + Finalization complete: zero-PII `/api/v1/public/*` APIs (`stats`, `map`, `issues`, `issues/{id}`, `departments/summary`, reused `projects`), frontend `/transparency`, `/transparency/map`, `/transparency/issues`, `/transparency/issues/:id` (with non-reporter community feedback), `/transparency/projects`, `115 passed` Pytest, `typecheck` & `build` pass, live zero-PII GETs verified (`leaked_keys=[]`, `unrounded_coords=0`) |
| **Day 12** | Civic Intelligence & Admin Console | `VERIFIED` | Tasks 1–5 complete: read-only `/admin` oversight (scoped/redacted audit logs + read-only jurisdictions), `/gov/intelligence` (`summary`, `recurring` + rule-based recs, observed `hotspots`, `assets`), Recharts `3.11.3` charts, `119 passed` Pytest, `typecheck` & `build` pass, backend restarted (`task-1334`), all 6 routes verified in `/openapi.json` |
| **Day 13** | Accessibility, Notifications & i18n Scaffold | `VERIFIED` | Tasks 1–6 complete: `notification_service.py` + 4 `/api/v1/notifications` routes, 8 atomic PII-free workflow event triggers, `/notifications` + global `NotificationBell`, `en`/`ta` dictionary scaffold + `LanguageSwitcher` (`PATCH /api/v1/me` sync) + `name_ta` taxonomy helper, WCAG AA contrast/focus/skip-link fixes, `125 passed` Pytest, `typecheck` & `build` pass, backend restarted (`task-1633`, PID `36724`) |
| **Day 14** | QA Testing, Security Audit & Bug Fixes | `VERIFIED` | Tasks 1–5 complete: `179 passed` Pytest (7-role RBAC matrix, `PATCH /me` language security, production HTTPS config), Playwright `1.66.1` + Chromium `12/12` E2E passing (exit `0`), fixed Tamil `1280px` header overflow, `0` secrets found, `0` orphan E2E servers |
| **Day 15** | Deployment Prep, Docs & Demo Rehearsal | `VERIFIED` | Tasks 1–4 complete: audit, prod DB fail-fast, `frontend/vercel.json`, `backend/render.yaml`, `README.md` + 6 `docs/*.md`, `180 passed` Pytest, Playwright `12/12`, `typecheck` & `build` pass, live dev smoke check (`HEALTH: ok`, `OPENAPI_OPS: 69`) |

---

## Day 1 Verification (2026-12-24)
- Inspected `D:\JanaSetu` — confirmed all 9 foundation Markdown files exist (`PROJECT_OVERVIEW.md`, `REQUIREMENTS.md`, `SYSTEM_ARCHITECTURE.md`, `DATABASE_DESIGN.md`, `MODULE_SPECIFICATIONS.md`, `DEVELOPMENT_ROADMAP.md`, `DEVELOPMENT_RULES.md`, `PROJECT_PROGRESS.md`, `DECISION_LOG.md`).
- Day 2 folders (`frontend/`, `backend/`) did **not** exist prior to this execution.

## Day 2 Completion Log (2026-12-24)
- Created root `.gitignore` (blocks `.env`, `.venv/`, `node_modules/`, `dist/`, `*.db`, secrets) and `README.md` (with Windows PowerShell setup instructions).
- Initialised `backend/` with Python 3.12 virtual environment (`.venv`), `requirements.txt`, `.env.example`, `pytest.ini`, modular package structure (`api/v1`, `core`, `models`, `schemas`, `services`, `repositories`, `utils`, `tests`), structured error envelope (`errors.py`), logging (`logging_config.py`), CORS, and `GET /api/v1/health`.
- Initialised `frontend/` with React 18, TypeScript, Vite 6, Tailwind CSS 3.4, React Router 6, Lucide icons, Supabase JS client, JanaSetu civic design tokens (`navy`, `saffron`, `civicteal`), geometric `Logo` (no real government seal), `DemoBanner`, reusable `Button`/`Card`/`Badge`/`LoadingState`/`ErrorBanner`, `PublicLayout`, `DashboardLayout`, responsive navigation, and pages (`LandingPage`, `TransparencyPage`, `LoginPage`, `RegisterPage`, `CitizenDashboardPage`, `GovDashboardPage`, `AdminDashboardPage`, `NotFoundPage`).
- Verified live: `uvicorn` responded `200 OK` on `/api/v1/health`, Vite responded `200 OK` on `/`, and `npm run build` (`tsc -b && vite build`) succeeded with zero TypeScript errors.

## Day 3 Implementation Log (2026-12-24)
- Created Supabase PostgreSQL scripts under `backend/database/`:
  - `001_check_postgis.sql` (PostGIS evaluation query + optional enablement instructions + Haversine fallback note)
  - `002_schema.sql` (all 24 core entities + 3 join tables = 27 tables, PK/FK/UNIQUE/CHECK constraints, indexes, `updated_at` triggers)
  - `003_rls_policies.sql` (RLS enabled on all 27 tables; public read-only taxonomy/projects; default-deny on private tables)
  - `004_seed_coimbatore.sql` (idempotent simulated Coimbatore data: 8 roles, 14 permissions, 8 gov levels, 10 regions, 4 local bodies, 8 simulated departments, 8 categories with Tamil labels, 10 jurisdiction rules covering local/state/central, 6 simulated assets, 4 source-attributed public projects, 6 simulated demo users)
- Created portable SQLAlchemy 2.0 ORM (`backend/app/models/entities.py`), engine/PostGIS check (`backend/app/core/database.py`), Haversine & public coordinate rounding helpers (`backend/app/utils/geo.py`), idempotent Python seed loader (`backend/app/services/seed_service.py`), and public taxonomy APIs (`backend/app/api/v1/taxonomy.py`).
- Verified via Pytest against isolated temporary SQLite DB: all 27 tables created, idempotent seed counts exact, CHECK/FK constraints enforced, Haversine distance verified (~1.9–2.1 km Gandhipuram→RS Puram), SQL DDL/RLS files contain all 27 tables, taxonomy endpoints return real DB records.
- **External Blocker (honestly recorded):** Live Supabase PostgreSQL connection and live PostGIS check have **not** been executed because Supabase credentials (`DATABASE_URL`) are not yet configured.

## Day 4 Implementation Log (2026-12-24)
- Created `backend/app/core/security.py` (HS256 JWT verification requiring `sub` & `exp`, audience check, DB-backed roles/permissions/scopes, `get_current_user`, `require_roles`, `require_permission`), `backend/app/schemas/auth.py`, `backend/app/api/v1/auth.py` (`/me`, `PATCH /me`, `POST /auth/sync-profile` citizen-only, dev-gated `GET /auth/demo-accounts` & `POST /auth/demo-token`), and `backend/app/api/v1/portals.py` (`/citizen/overview`, `/gov/overview`, `/admin/overview`).
- Wired frontend `AuthContext.tsx` (supports real Supabase Auth when keys exist + dev-only signed demo JWT login helper), `ProtectedRoute.tsx`, `LoginPage.tsx`, `RegisterPage.tsx`, and live backend overview calls in `CitizenDashboardPage`, `GovDashboardPage`, and `AdminDashboardPage`.
- Verified via Pytest (`14 passed in 3.27s`) + live HTTP smoke test: unauthenticated returns `401`, wrong/expired tokens return `401`, new user sync strictly grants `citizen` role only, RBAC matrix blocks cross-role access with `403`, and dev demo endpoints return `404` when `APP_ENV=production`.
- **External Blocker (honestly recorded):** Live Supabase Auth email/password signup & login have **not** been tested against a real Supabase project yet.

## Bugs Found & Fixed During Testing
1. **Frontend TS import paths:** `AuthContext.tsx` imported `../services/*` instead of `../../services/*` and needed explicit callback types. Fixed and verified via `npm run build`.
2. **Pydantic `EmailStr` rejecting `.local` demo addresses:** `DemoTokenRequest` rejected `citizen.demo@janasetu.local` with HTTP `422`. Fixed with explicit non-RFC demo email regex validation in `backend/app/schemas/auth.py`.
3. **Starlette 404 exception handler mismatch:** Router-level 404 raises `StarletteHTTPException`, bypassing `fastapi.HTTPException` handler. Registered handler for `StarletteHTTPException` in `backend/app/core/errors.py`.

## Not Yet Run / Deferred Checks
- **Playwright E2E tests:** `NOT RUN` (not yet installed; scheduled for Day 14 or after Supabase keys are wired).
- **Live Supabase PostgreSQL schema apply (`002_schema.sql`, `003_rls_policies.sql`, `004_seed_coimbatore.sql`):** `NOT RUN` (awaiting user approval after PostGIS/RLS investigation below).
- **Live Supabase Auth signup/signin:** `NOT RUN` (waiting for user's Supabase URL/anon key/JWT secret).
- **Git commit/push & deployment:** Not performed (per instructions).

---

## Supabase PostGIS & RLS Investigation Log (2026-12-24)

### Error Encountered
- `ERROR: 42501: must be owner of table spatial_ref_sys`
- Context: `SQL statement "alter table if exists public.spatial_ref_sys enable row level security"` in `PL/pgSQL function public.rls_auto_enable() line 13 at EXECUTE`.
- PostGIS availability result reported by user: `postgis` available version `3.3.7`, installed version `NULL`.

### Confirmed Root Cause
- Searched entire `D:\JanaSetu` workspace: **`rls_auto_enable()`, `spatial_ref_sys`, and `CREATE EVENT TRIGGER` do NOT exist anywhere in JanaSetu's project files.**
- `backend/database/003_rls_policies.sql` uses explicit `ALTER TABLE` statements for only the 27 JanaSetu tables (no dynamic table-discovery loop).
- The failing `public.rls_auto_enable()` function lives **inside the Supabase project itself** (typically a project-level DDL event trigger created by Supabase template/starter auto-RLS). When PostGIS is enabled in schema `public` (instead of `extensions`), PostGIS creates extension-owned table `public.spatial_ref_sys` (not owned by role `postgres`), so the event trigger crashes attempting to enable RLS on it.

### Minimal Safe Corrections Applied
1. `backend/database/001_check_postgis.sql` — Expanded as strictly **read-only** diagnostic SQL checking installed extension schemas (`pg_extension` + `pg_namespace`), PostGIS availability, `pg_event_trigger`, and `pg_proc` definition of `rls_auto_enable`. Documents optional future PostGIS enablement via Supabase Dashboard in schema `extensions` (never `public`).
2. `backend/database/002_schema.sql` — Changed `CREATE EXTENSION IF NOT EXISTS pgcrypto;` to `WITH SCHEMA extensions` (keeps extensions isolated from `public` DDL triggers) and pinned `SET search_path = pg_catalog, public` on `public.set_updated_at()`.
3. `backend/database/003_rls_policies.sql` — Added explicit safety header and `self_update_user_profile` note confirming FastAPI-allowlisted updates. All 27 explicit `ENABLE ROW LEVEL SECURITY` statements and all 9 policies preserved unchanged.
4. `backend/tests/test_database_schema.py` — Added regression assertions verifying zero destructive SQL (`DROP TABLE`, `TRUNCATE`), zero executable `spatial_ref_sys` or `CREATE EVENT TRIGGER` statements, `pgcrypto` in `extensions`, pinned `search_path`, and exact RLS/policy parity (`27` tables, `9` idempotent policies).
5. `DECISION_LOG.md` — Recorded `ADR-013`.

### Live Supabase Setup Reported by User (2026-12-25)
- Project `JanaSetu-India` (South Asia / Mumbai) created; `001`–`004` SQL scripts executed (`003_rls_policies.sql` returned `Success. No rows returned`); sample counts verified by user (`departments=8`, `issue_categories=8`, `administrative_regions=10`, `local_bodies=4`, `user_roles=6`); private Storage bucket `janasetu-evidence-private` created (Public = OFF).
- JWT signing keys confirmed by user: Active = `ECC (P-256)` (`ES256`), Previous = `HS256 (Shared Secret)`.

---

## ES256 Supabase JWT Authentication Upgrade (2026-12-25)

### Why Needed
- `JanaSetu-India` signs current Supabase access tokens with **ES256 (`ECC P-256`)** via public JWKS rather than only legacy HS256 shared secret.

### Changes Implemented
1. `backend/app/core/config.py` — Added optional `SUPABASE_JWKS_URL`, `SUPABASE_JWKS_CACHE_TTL_SECONDS` (default 3600), `SUPABASE_JWKS_TIMEOUT_SECONDS` (default 5), `SUPABASE_ALLOW_LEGACY_HS256` (default `true`), plus `expected_supabase_issuer`, `resolved_jwks_url`, `is_supabase_jwks_configured`, and `is_supabase_legacy_hs256_configured`.
2. `backend/app/core/security.py` — Upgraded to strict algorithm-routed verification (no fallback/confusion):
   - `ES256` → `PyJWKClient` fetching `<SUPABASE_URL>/auth/v1/.well-known/jwks.json`, `kid` required, one guarded refresh on unknown `kid` (30s cooldown), verifies `ES256`, `iss`, `aud`, `sub`, `exp`, `iat`, `role == "authenticated"`. Fails closed (`503 AUTH_PROVIDER_UNAVAILABLE`) on JWKS outage.
   - `HS256` (`iss == "janasetu-local-demo"`) → local dev demo JWT path only (`APP_ENV != production` + `DEMO_AUTH_ENABLED=true` + 32+ char `DEMO_JWT_SECRET`).
   - `HS256` (any other `iss`) → gated legacy Supabase compatibility path only when `SUPABASE_ALLOW_LEGACY_HS256=true` and `SUPABASE_JWT_SECRET` is configured. Never uses `DEMO_JWT_SECRET`.
   - Any other algorithm (`none`, `HS512`, etc.) → `401 UNSUPPORTED_ALGORITHM`.
3. `backend/app/api/v1/health.py` & `backend/.env.example` — Added non-secret integration flags (`supabase_es256_jwks_configured`, `supabase_legacy_hs256_configured`) and documented optional env vars without real secrets.
4. `frontend/src/types/auth.ts` & `frontend/src/types/api.ts` — Updated TypeScript types to match `auth_source` (`supabase_es256` / `supabase_hs256_legacy` / `demo_local`) and health flags.
5. `backend/tests/conftest.py` & `backend/tests/test_auth_rbac.py` — Added offline ECC P-256 test key fixtures and mocked JWKS client covering all 16 required test scenarios.
6. `DECISION_LOG.md` — Recorded `ADR-014`.

### Verification Status
- Backend Pytest: **`24 passed, 2 warnings in 11.65s`** — **PASS** (local offline verification with generated EC P-256 & HS256 test keys).
- Frontend build (`npm run build`): **`✓ 1649 modules transformed. ✓ built in 9.92s`** — **PASS** (zero TypeScript errors).
- Live Supabase JWT / JWKS / DB / Storage verification: **NOT TESTED** (pending manual `.env` configuration in `backend/.env` and `frontend/.env`).

---

## Phase 1 Completion & Final Verification (2026-12-25)

### Live Database & Storage Verification (`JanaSetu-India`, read-only)
- **27 / 27** public tables have RLS enabled (`public_tables_with_rls_disabled = 0`).
- **Issue #1 (`JS-CBE-2026-000001`):** `roads_potholes`, region `IN-TN-CBE-W02` (RS Puram Ward), `asset_class_hint=local_road` → auto-routed to `SIM-CBE-ROADS` (priority 100), `status_history=1`, `assignments=1`, `audit_created=1`, rounded public coords `(11.006, 76.955)`.
- **Issue #2 (`JS-CBE-2026-000002`):** `roads_potholes`, region **`IN-TN` (Tamil Nadu state level)**, `asset_class_hint=None` → correctly fell back to manual district triage (`assignments=0`, `has_rule=False`), because all 10 seeded rules are scoped to `IN-TN-CBE` (child of `IN-TN`), not `IN-TN`. **Expected behavior, not a bug.**
- **Private Attachment (`JS-CBE-2026-000002`):** Bucket `janasetu-evidence-private` (`public=False`, `objects_in_private_bucket=1`), verified `image/jpeg`, `209714` bytes, `1600x1197`, valid 64-char SHA-256 hex digest, `exif_present=false`, `is_public_permitted=False`, `audit_att=1`.

### Security & Regression Verification
- **Frontend secret scan:** Zero secret keys or private storage URLs in `frontend/src`; single `sb_secret_` string in minified `dist/assets/*.js` confirmed to be `@supabase/supabase-js` SDK's own prefix-check literal (`s.startsWith("sb_publishable_")||s.startsWith("sb_secret_")`).
- **Backend Pytest:** **`44 passed, 2 warnings in 23.45s`**.
- **Frontend build (`npm run build`):** **`✓ 1657 modules transformed. ✓ built in 7.77s`** (zero TypeScript errors).
- **Phase 1 Status:** **COMPLETE & VERIFIED.**

---

## Day 6 Completion & Final Verification (2026-12-25)

### Task 1 — Intelligent Duplicate Issue Detection
- Added [duplicate_service.py](file:///D:/JanaSetu/backend/app/services/duplicate_service.py) (pure Python, zero new dependencies) reusing `bounding_box()` and `haversine_distance_meters()` from `geo.py`.
- Added `find_duplicate_candidates()`, `persist_issue_relations()`, and `count_confirmed_duplicates()` in `issue_repository.py`.
- Thresholds: same category, within `30` days, excluding `rejected`/`duplicate` issues, hard cap `25` candidates; strong proximity `duplicate_of` (`≤ 50 m`, similarity `≥ 0.25`), standard `duplicate_of` (`≤ 150 m`, similarity `≥ 0.45`), `related_to` (`≤ 150 m`, below duplicate thresholds).
- Text similarity uses a `50/50` blend of Jaccard and term-frequency cosine similarity over lowercase alphanumeric tokens (basic English stopword removal).
- Persists `issue_relations` rows strictly as `status='suggested'` (`source_issue_id = new_issue`, `related_issue_id = existing_issue`) inside the atomic issue creation transaction. Idempotent (`uq_issue_relation`) with self-relation prevention.
- Never auto-merges, auto-deletes, rejects, modifies existing reports, or boosts priority from suggestions.
- Added read-only, privacy-safe endpoint `POST /api/v1/issues/duplicate-check` (`issue:create`, zero PII/exact coordinates/addresses/attachments/internal notes).

### Task 2 — Enhanced Priority Calculation (`v2`)
- Added [priority_service.py](file:///D:/JanaSetu/backend/app/services/priority_service.py) implementing `classify_priority_level()`, `compute_priority()`, and side-effect-free `recalculate_issue_priority()`.
- Formula `v2`: `clamp((base_severity * 15) + (25 if safety_hazard_flag else 0) + min(confirmed_linked_duplicates * 5, 15) + min(age_days * 0.5, 10), 0, 100)`.
- Priority bands: `< 35` = `low`, `35 to < 60` = `medium`, `60 to < 80` = `high`, `80–100` = `critical`.
- Breakdown JSON keys: `formula_version`, `base_severity`, `severity_points`, `safety_hazard_flag`, `safety_hazard_points`, `linked_duplicate_count`, `duplicate_points`, `age_days`, `age_points`, `raw_total`, `total_score`.
- Only incoming `confirmed` `duplicate_of` relations count (no double-counting under `uq_issue_relation`); `suggested`, `dismissed`, and `related_to` contribute `0`. Negative inputs clamped to `0`.
- Delegated `issue_service.compute_initial_priority()` to `priority_service.compute_priority()` with `linked_duplicate_count=0`, `age_days=0.0` at submission.

### Task 3 — Department Routing Refinement (Strict Safety Option A)
- Added [routing_service.py](file:///D:/JanaSetu/backend/app/services/routing_service.py) with `RoutingDecision`, `resolve_department()`, and `preview_routing()`.
- Precedence across cycle-safe ancestor walk (max depth `8`): `exact_asset` → `wildcard_region` (`asset_class IS NULL`) → `manual_triage`.
- **Option A enforced (`ADR-015`):** Removed the unsafe `match_priority DESC` catch-all fallback from `find_routing_rule_for_region()`. Unspecified (`None` / `"unknown"`) or unmatched specific asset hints never fall back to unrelated rules such as `national_highway` (priority `300`).
- Skips inactive rules and inactive departments; never exposes internal `DepartmentJurisdiction.notes`.
- Added read-only endpoint `POST /api/v1/routing/preview` (`issue:create`, `extra="forbid"` rejects injected `department_id` / `routing_rule_id` with `422`).
- Preserved `IN-TN` state-level fallback to `manual_triage`; no seed or wildcard rules added.

### Task 4 — Integration, Testing & Read-Only Live Verification
- Removed unused `DepartmentJurisdiction` import from `issue_service.py`; verified all 3 services integrated cleanly in `create_citizen_issue()`.
- **Backend Pytest (isolated SQLite):** **`77 passed, 2 warnings in 41.81s`** (`test_attachments`: 11, `test_auth_rbac`: 17, `test_database_schema`: 6, `test_duplicate_detection`: 9, `test_health`: 3, `test_issues`: 7, `test_priority_service`: 16, `test_routing_service`: 8). Two pre-existing harmless warnings only (`StarletteDeprecationWarning`, `InsecureKeyLengthWarning` for rejected `HS512` test token).
- **Frontend production build (`npm run build`):** **`✓ 1657 modules transformed. ✓ built in 7.92s`** (zero TypeScript errors; pre-existing Leaflet chunk-size warning).
- **Backend server restarted** on `http://127.0.0.1:8000` and verified read-only (zero live writes, zero secrets/tokens logged):
  - `GET /api/v1/health` → `200 OK`
  - Unauthenticated `401` on `/api/v1/issues/duplicate-check`, `/api/v1/routing/preview`, `/api/v1/issues/my`
  - Authenticated read-only `GET /api/v1/issues/my` → `200` (`total=0` for demo citizen, confirming ownership isolation)
  - `POST /api/v1/routing/preview`: `local_road` → `exact_asset`, `unknown` → `manual_triage`, `IN-TN` → `manual_triage`, `civic_disruptions` → `wildcard_region`, injected `department_id` → `422`
  - `POST /api/v1/issues/duplicate-check` → `200`, `read_only=True`, `candidates=1`, `pii_leaked=False`

### Known Limitations & Next Steps
- **Frontend integration deferred:** `/citizen/report` does not yet call `/api/v1/issues/duplicate-check` or `/api/v1/routing/preview`.
- **Supervisor workflows pending:** Confirming/dismissing suggested duplicates, triggering `recalculate_issue_priority()`, and manual priority overrides (with mandatory reason + audit log) are planned for Day 8.
- **Language/hotspot nuances:** Duplicate text tokenizer targets English alphanumeric words; SQL pre-filter caps at `25` most-recent bounding-box rows before Haversine check.
- **No live issue creation write-test executed during Task 4** (by design, to avoid polluting `JanaSetu-India` with test records).
- **Next step:** Day 7 — Citizen Dashboard, Tracking & Communication.

---

## Day 7 Completion & Final Verification (2026-12-25)

### Task 1 — Architecture Audit (Read-Only)
- Confirmed all required database tables (`civic_issues`, `issue_locations`, `issue_status_history`, `issue_attachments`, `issue_communications`, `notifications`) already existed in `entities.py` and live `JanaSetu-India` with zero schema changes needed.
- Identified missing pieces: `/citizen` placeholders, `listMyIssues`/`getMyIssueById`, `/citizen/issues/:id`, timeline endpoint, signed-URL download helper, public messaging endpoints, and `platform_admin` lacking `issue:view_own` on `/citizen`.

### Task 2 — Citizen Dashboard, My Reports & Issue Details
- Added `PriorityBreakdown` and `CitizenIssueListResponse` in `frontend/src/types/issue.ts`.
- Added `listMyIssues(limit, offset)` and `getMyIssueById(issueId)` in `frontend/src/services/issueService.ts`.
- Created shared display helpers in `frontend/src/utils/issueDisplay.ts` (`getStatusDisplay`, `getPriorityDisplay`, date formatting, asset-class & location-source labels).
- Upgraded `frontend/src/pages/CitizenDashboardPage.tsx` with 4 real KPI cards (Total, Open, Resolved, Unread Notifications), Refresh & **Report an Issue** actions, backend-paginated **My Recent Reports** (desktop table + mobile cards), empty/loading/error states, and `issue:view_own` permission guard (prevents `403` for `platform_admin`).
- Created `frontend/src/pages/citizen/IssueDetailPage.tsx` (`/citizen/issues/:id`, protected for `citizen`) showing full report details, department routing note, priority `v2` breakdown, exact + rounded public coordinates, and unified `404` anti-enumeration state.

### Task 3 — Timeline, Private Evidence Viewing & Public Communication
- Extended `backend/app/services/storage_service.py` with `create_signed_download_url()` (server-side `SUPABASE_SERVICE_ROLE_KEY`, expiry clamped `[60, 300]`s, never logs signed URLs/tokens).
- Added citizen-safe schemas in `backend/app/schemas/issue.py`, repository helpers in `backend/app/repositories/issue_repository.py`, service methods in `backend/app/services/issue_service.py`, and 5 endpoints in `backend/app/api/v1/issues.py`:
  - `GET /api/v1/issues/{issue_id}/timeline` (`internal_note` and `changed_by` stripped; oldest first)
  - `GET /api/v1/issues/{issue_id}/attachments` (raw `storage_path` and `storage_bucket` stripped; honest `exif_available`)
  - `GET /api/v1/issues/{issue_id}/attachments/{attachment_id}/signed-url` (verifies ownership, attachment parent issue, and private bucket before returning 300s signed URL)
  - `GET /api/v1/issues/{issue_id}/messages` (`is_internal = False` only; oldest first)
  - `POST /api/v1/issues/{issue_id}/messages` (`extra="forbid"`, rejects injected `sender_id`/`sender_role_label`/`is_internal`, trims & bounds `1–5000` chars, forces `sender_role_label="Citizen"` & `is_internal=False`, writes `audit_logs`)
- Built `IssueTimeline.tsx`, `PrivateEvidenceSection.tsx` (on-demand signed URL modal, never stored in `localStorage`/`sessionStorage`, copy full SHA-256, expired-link refresh), and `IssueMessagesSection.tsx` (duplicate-submit guard, character counter, thread refresh).
- Added `backend/tests/test_issue_tracking.py` (5 comprehensive tests; fixed 1 fixture timestamp order bug on initial run).

### Task 4 — Integration, Restart & Verification
- **Backend restarted** safely on `http://127.0.0.1:8000` (`task-731`, PID `21584`). Frontend Vite server remains running on `http://localhost:5173/`.
- **Backend Pytest (isolated SQLite + mocked Storage):** **`82 passed, 0 failed, 2 warnings in 45.62s`** (two pre-existing harmless warnings only).
- **Frontend checks:** `npm run typecheck` **PASS (`0` errors)**; `npm run build` **PASS (`✓ 1662 modules transformed. ✓ built in 7.66s`; pre-existing Leaflet chunk-size notice)**.
- **Live read-only verification against `JanaSetu-India` (zero writes, zero URLs/tokens/secrets printed):**
  - `GET /api/v1/health` → `200 OK`; all Day 7 routes registered in `/openapi.json`.
  - Unauthenticated `timeline`, `attachments`, `signed-url`, `GET/POST messages` → `401`.
  - Non-owner demo citizen on `JS-CBE-2026-000002` across `issue`, `timeline`, `attachments`, `signed-url`, `GET/POST messages` → `404`.
  - `POST /messages` validation (empty whitespace, injected `is_internal`, injected `sender_id`) → `422` (before any DB write).
  - Read-only owner service-layer checks on `JS-CBE-2026-000001` (`timeline=1`, `att=0`, `msg=0`) and `JS-CBE-2026-000002` (`timeline=1`, `att=1`, `msg=0`) confirmed zero `internal_note`, `storage_path`, `storage_bucket`, or `is_internal` keys.
  - **Live Supabase Storage signed URL (`JS-CBE-2026-000002`):** HTTPS URL generated with `/object/sign/`, `expires_in_seconds = 300`, no raw path/bucket keys exposed.

### Known Limitations & Next Steps
- **Owner-authenticated browser walkthrough** of timeline, private photo modal preview, and message form was not automated (assistant does not hold the user's Supabase password); ready for manual browser check at `http://localhost:5173/citizen`.
- **No live message sent** during Task 4 (by design, to avoid inserting test data into `JanaSetu-India`).
- **Stale `next_milestone` string** remains in `backend/app/api/v1/portals.py:38` (minor text cleanup).
- **Official replies & full notification centre** are scheduled for Day 8 (Gov Ops Portal) and Day 13 (Notifications & i18n).
- **Next step:** Day 8 — Government Operations Portal.

---

## Day 8 Completion & Final Verification (2026-12-25)

### Summary of Tasks 1–4
- **Task 1 (Audit):** Mapped all 8 roles & 14 permissions, identified fail-open department scope and missing region-subtree check in `/gov/overview`, and recommended strict `platform_admin` redaction (`ADR-017`).
- **Task 2 (Backend Foundation):** Built `scope_service.py` (fail-closed SQL scoping, cycle-safe BFS region descendants, manual-triage visibility, `platform_admin` redaction), `issue_state_service.py` (canonical state machine, `409` invalid jumps, Day 9 evidence/verification gates, anti-self-verification), `gov_issue_service.py`, `gov_issues.py`, and fixed `GET /api/v1/gov/overview`.
- **Task 3 (Supervisor Workflows):** Built `gov_workflow_service.py` and `gov_ops.py` covering scoped department/operator lookups, transactional assignment/reassignment, duplicate review (recalculating canonical priority strictly on confirmed `duplicate_of`), lossless priority override (`ADR-018`), public/internal official messaging, and scoped analytics.
- **Task 4 (Frontend Portal):** Built `types/issueStatus.ts`, `types/gov.ts`, `services/govService.ts` (native `fetch` wrapper), `GovPortalNav.tsx`, upgraded `GovDashboardPage.tsx`, `GovQueuePage.tsx` (`/gov/queue`), `GovAnalyticsPage.tsx` (`/gov/analytics`), `GovIssueDetailPage.tsx` (`/gov/issues/:id`), and enhanced `IssueTimeline.tsx` (optional `internal_note`) & `PrivateEvidenceSection.tsx` (optional `fetchSignedUrl`).

### Task 5 — Restart, Regression & Live GET-Only Verification
- **Backend restarted** safely on `http://127.0.0.1:8000` (`task-852`, PID `13616`). Frontend Vite server (`task-352`) remains running on `http://localhost:5173/`.
- **Backend Pytest (isolated SQLite):** **`91 passed, 0 failed, 2 warnings in 53.39s`** (`test_attachments`: 11, `test_auth_rbac`: 17, `test_database_schema`: 6, `test_duplicate_detection`: 9, `test_gov_scope_and_state`: 4, `test_gov_workflows`: 5, `test_health`: 3, `test_issue_tracking`: 5, `test_issues`: 7, `test_priority_service`: 16, `test_routing_service`: 8). Two pre-existing harmless warnings only.
- **Frontend checks:** `npm run typecheck` **PASS (`0` errors)**; `npm run build` **PASS (`✓ 1668 modules transformed. ✓ built in 7.72s`; pre-existing Leaflet chunk-size notice)**.
- **Live GET-only verification against `JanaSetu-India` (zero POST/PATCH/PUT/DELETE HTTP calls, zero DB writes, zero tokens printed):**
  - `GET /api/v1/health` → `200 ok`; all 15 `/api/v1/gov/*` routes registered in `/openapi.json`.
  - Unauthenticated GETs (`/overview`, `/issues`, `/departments`, `/staff/operators`, `/analytics/summary`) → all **`401`**.
  - Citizen GETs to `/gov/overview`, `/gov/issues`, `/gov/analytics/summary` → all **`403`**.
  - Roads `dept_operator`: `open=1`, `total=1`, Water filter `403`, out-of-scope `IN-TN` `JS-CBE-2026-000002` `404`, analytics `403`, departments `403`.
  - Roads `dept_supervisor`: `open=1`, `depts=1`, `ops=2`, analytics `total=1`.
  - Coimbatore `district_admin`: `total=1`, out-of-scope `IN-TN` `JS-CBE-2026-000002` **`404`**, analytics `total=1`.
  - Tamil Nadu `state_admin`: `total=2`, analytics `total=2`.
  - `platform_admin`: `overview redacted=True`, `detail redacted=True` (`lat=None`, `addr=None`, description redacted), `attachments=403`, `messages=403`, `analytics redacted=True` (`workload_len=0`).

### Known Limitations & Next Steps
- **Browser walkthrough** of `/gov`, `/gov/queue`, `/gov/analytics`, and `/gov/issues/:id` was not automated; ready for manual demo inspection using simulated local dev accounts (e.g., `supervisor.demo@janasetu.local`, `district.demo@janasetu.local`, `platform.demo@janasetu.local`).
- **Write endpoints** (`status`, `assign`, `relations/review`, `priority-override`, `POST messages`) were verified in isolated SQLite Pytest only — **NOT** executed against live `JanaSetu-India` (by safety rule).
- **Assignment history list** (`GET /assignments`) and Recharts visualizations are deferred (Day 12 analytics).
- **Next step:** Day 9 — Verification & Accountability (Evidence & OpenCV) (awaiting user instruction).

---

## Day 9 Completion & Final Verification (2026-12-25 / 2026-12-26)

### Summary of Tasks 1–5
- **Task 1 (Read-Only Audit):** Confirmed `resolution_evidence`, `verification_records`, `citizen_feedback`, and `disputes` already existed in `entities.py` and live `JanaSetu-India` (zero schema changes required).
- **Task 2 (Resolution Evidence & SHA-256 Reuse):** Added `backend/app/schemas/verification.py`, `backend/app/services/evidence_service.py`, `backend/app/api/v1/gov_verification.py`, and `backend/tests/test_evidence_and_verification.py` (`97 passed`). Enforces `evidence:submit`, scope checks, private bucket storage, short-lived signed URLs, rollback cleanup, and exact SHA-256 reuse detection across `issue_attachments` & `resolution_evidence` with zero cross-issue leakage.
- **Task 3 (OpenCV Advisory Analysis):** Installed `opencv-python-headless 5.1.0.95` in `backend/.venv`, created `backend/app/services/cv_advisory_service.py` (`cv_advisory_v1`: Laplacian sharpness, luminance/brightness, contrast/blank flags, optional resized `256x256` 64-bin histogram correlation & grayscale diff), added `storage_service.download_private_object()`, integrated non-destructively into `evidence_service.py`, and added `backend/tests/test_cv_advisory_service.py` (`104 passed`).
- **Task 4 (Independent Human Verification):** Added `commit: bool = True` to `issue_state_service.transition_issue_status()`, created `backend/app/services/verification_service.py`, added `POST /{issue_id}/verify` & `GET /{issue_id}/verifications`, and added `backend/tests/test_independent_verification.py` (`107 passed`). Enforces `verification:approve`, blocks `dept_operator`/`platform_admin`/citizens, and blocks self-verification (`403 FORBIDDEN_SELF_VERIFICATION`).
- **Task 5 (Frontend Integration):** Created `frontend/src/components/ResolutionEvidenceSection.tsx`, updated `types/gov.ts`, `services/govService.ts` (native `fetch` wrapper `apiRequest`), and `GovIssueDetailPage.tsx`. Verified `npm run typecheck` **PASS**, `npm run build` **PASS** (`vite v6.4.6`, `1669` modules), and full backend `pytest` **`107 passed, 0 failed, 2 warnings`**.

---

## Day 10 Completion & Finalization (2026-12-26)

### Summary of Tasks 1–3
- **Task 1 (Feedback & Dispute Backend Foundation):** Added `backend/app/schemas/feedback_dispute.py`, `backend/app/services/feedback_dispute_service.py`, `backend/app/api/v1/feedback_disputes.py`, `issue_state_service.transition_issue_status_by_reporter()`, and `backend/tests/test_feedback_and_disputes.py` (`110 passed`). Supports reporter feedback (`feedback_type='reporter'`, optional explicit `confirm_closure` on `resolved -> closed`), citizen disputes (`pending_verification`/`resolved -> disputed`, `409 ACTIVE_DISPUTE_EXISTS`), and scoped government queue/review (`under_review`, `upheld_reopened`, `dismissed`). Audit logs omit raw comments and descriptions.
- **Task 2 (Independent Community Feedback Backend):** Extracted shared `_BaseFeedbackRequest`, added `POST` & `GET /api/v1/issues/{issue_id}/community-feedback` (`feedback_type='community'`, public `resolved`/`closed` issues only, `403 FORBIDDEN_SELF_COMMUNITY_FEEDBACK` blocking original reporter, zero `user_id`/PII exposure, real community-only summary aggregates), and added `backend/tests/test_community_feedback.py` (`113 passed`).
- **Task 3 (Frontend Integration):** Created `CitizenFeedbackDisputeSection.tsx`, `GovDisputesSection.tsx`, and `GovDisputesPage.tsx` (`/gov/disputes`); updated `types/issue.ts`, `services/issueService.ts`, `types/gov.ts`, `services/govService.ts`, `IssueDetailPage.tsx`, `GovIssueDetailPage.tsx`, `GovPortalNav.tsx`, and `App.tsx`. Verified `npm run typecheck` **PASS** and `npm run build` **PASS** (`vite v6.4.6`, `1672` modules, pre-existing Leaflet >500 kB chunk warning).

### Day 10 Finalization Verification
- **Note on Task 4:** `DEVELOPMENT_ROADMAP.md` defines Day 10 as a single phase row with no numbered Task 4; finalization covered the roadmap verification gate, server restart, and documentation sync.
- **Full Dispute → Reopen → Re-Verify Gate Test:** Added `test_full_dispute_reopen_and_reverify_preserves_history` in `test_feedback_and_disputes.py` proving `resolved → disputed → upheld_reopened (reopened) → in_progress → new resolution evidence (mocked private Storage) → pending_verification → self-verify blocked (403) → independent re-verify (approved) → resolved`, with both old and new evidence/verification records and original dispute history preserved intact.
- **Backend Pytest (isolated SQLite + mocked Storage):** **`114 passed, 0 failed, 2 warnings in 69.11s (0:01:09)`** (up from `113` baseline; two pre-existing harmless warnings only).
- **Backend Restart & Read-Only OpenAPI Check:** Stopped stale Day 8 daemon (`task-852`), restarted FastAPI (`task-1120`) on `http://127.0.0.1:8000`, verified `HEALTH: ok` and all 10 Day 9 & Day 10 paths registered in `/openapi.json` (`POST/GET /gov/issues/{id}/evidence`, `GET .../signed-url`, `POST .../verify`, `GET .../verifications`, `POST/GET /issues/{id}/feedback`, `POST/GET /issues/{id}/community-feedback`, `POST/GET /issues/{id}/disputes`, `GET /gov/disputes`, `GET /gov/issues/{id}/disputes`, `POST .../disputes/{dispute_id}/review`). Zero live citizen data or Storage objects modified.

### Remaining Limitations
- **Community feedback UI** is deferred to Day 11 Public Transparency public-issue views (since `/citizen/issues/:id` is owner-only and self-community-feedback is forbidden by backend policy).
- **In-app notifications (`notification_service.py`)** are deferred to Day 13.
- **Frontend unit test runner** is not configured in `frontend/package.json`; E2E testing with Playwright is scheduled for Day 14.
- **Live manual browser walkthrough** of Day 9–10 write workflows was not automated against `JanaSetu-India` (to avoid creating test records in live Supabase).
- **Next step:** Day 11 — Public Transparency Portal (awaiting user instruction).

---

## Day 11 Completion & Finalization (2026-12-26)

### Summary of Tasks 1–2
- **Task 1 (Zero-PII Public Transparency Backend APIs):** Created `backend/app/schemas/public.py`, `backend/app/services/public_service.py`, `backend/app/api/v1/public.py`, and `backend/tests/test_public_transparency.py`; mounted in `router.py`. Added 5 unauthenticated read-only endpoints strictly scoped to `CivicIssue.is_public == True`: `GET /api/v1/public/stats`, `GET /api/v1/public/map`, `GET /api/v1/public/issues`, `GET /api/v1/public/issues/{issue_id}`, and `GET /api/v1/public/departments/summary`, reusing existing `GET /api/v1/public/projects`. Automated sentinel test proved zero PII/internal keys (`email`, `phone`, `user_id`, `reporter_id`, exact coordinates, `address_text`, `title`, `description`, `internal_note`, `is_internal`, `storage_path`, `signed_url`, raw comments).
- **Task 2 (Public Transparency Frontend Integration):** Created `frontend/src/types/public.ts`, `frontend/src/services/publicService.ts` (native `fetch` wrapper `apiRequest`, `skipAuth: true` for public GETs), `TransparencyNav.tsx`, `PublicMapPage.tsx` (Leaflet + OpenStreetMap plotting only rounded `public_lat`/`public_lng` with XSS-safe DOM popups and `map.remove()` cleanup), `PublicIssuesPage.tsx`, `PublicIssueDetailPage.tsx` (includes authenticated non-reporter community feedback form calling `POST /issues/{id}/community-feedback` without sending `user_id`/`feedback_type`), and `PublicProjectsPage.tsx`. Upgraded `TransparencyPage.tsx` (`/transparency`) with 6 live KPI cards, CSS distribution bar charts (status/priority/category), and department activity summary table. Wired all routes in `App.tsx`.

### Day 11 Finalization Verification
- **Backend Restart & OpenAPI Check:** Stopped stale Day 10 daemon (`task-1120`) and restarted FastAPI (`task-1220`) on `http://127.0.0.1:8000` (Vite server `task-352` preserved). Verified `HEALTH: ok` and all 6 `/api/v1/public/*` routes registered as `GET`.
- **Live Read-Only GET Verification against `JanaSetu-India` (zero writes):**
  - `GET /api/v1/public/stats` → `leaked_keys=[]` (`total=2, open=2, in_progress=0, pending_ver=0, resolved=0, closed=0`)
  - `GET /api/v1/public/map` → `leaked_keys=[]` (`total=2, unrounded_coords=0`)
  - `GET /api/v1/public/issues` → `leaked_keys=[]` (`total=2, returned=2`)
  - `GET /api/v1/public/issues/30990118-cddc-4621-893f-e9c8f66e9c83` → `leaked_keys=[]` (`status=submitted, timeline_len=1`)
  - `GET /api/v1/public/departments/summary` → `leaked_keys=[]` (`total=8`)
  - `GET /api/v1/public/projects` → `leaked_keys=[]` (`total=4`)
  - Unauthenticated `POST /api/v1/issues/{id}/community-feedback` → `HTTP 401`
- **Backend Pytest (isolated SQLite):** **`115 passed, 0 failed, 2 warnings in 67.96s (0:01:07)`** (two pre-existing harmless warnings only).
- **Frontend Verification (`D:\JanaSetu\frontend`):** `npm run typecheck` **PASS (`0` errors)**; `npm run build` **PASS** (`vite v6.4.6`, `1678` modules transformed in `7.64s`, pre-existing Leaflet >500 kB chunk warning).

### Remaining Limitations
- **No automated browser E2E run executed** in this finalization pass (Playwright E2E tests are scheduled for Day 14); pages are ready for manual browser inspection at `http://localhost:5173/transparency`.
- **Live community feedback write test** was not executed against `JanaSetu-India` (by safety rule; verified in isolated SQLite Pytest).
- **In-app notifications (`notification_service.py`)** and **Tamil/English i18n** remain deferred to Day 13.
- **No frontend unit test runner** in `frontend/package.json`.
- **Next step:** Day 12 — Civic Intelligence & Admin Console (awaiting user instruction).

---

## Day 12 Completion & Final Verification (2026-12-26)

### Summary of Tasks 1–4
- **Task 1 (Architecture Audit & Planning):** Read-only audit confirmed all required tables (`audit_logs`, `department_jurisdictions`, `infrastructure_assets`, `civic_issues`, `issue_locations`, `disputes`, `issue_status_history`) already existed with zero schema changes required, and identified `recharts` as missing from `frontend/package.json`.
- **Task 2 (Backend Admin Oversight APIs):** Created `backend/app/schemas/admin.py`, `backend/app/services/admin_service.py`, `backend/app/api/v1/admin.py`, and `backend/tests/test_admin_oversight.py`; mounted in `router.py` (`117 passed`). Added read-only `GET /api/v1/admin/audit-logs` (`audit:view_scoped`, fail-closed scoping, recursive metadata redaction, omits `actor_id` & `request_id`) and `GET /api/v1/admin/jurisdictions` (`district_admin`/`state_admin`/`central_admin`/`platform_admin`, omits internal `notes`).
- **Task 3 (Backend Civic Intelligence APIs):** Created `backend/app/schemas/intelligence.py`, `backend/app/services/intelligence_service.py`, `backend/app/api/v1/intelligence.py`, and `backend/tests/test_civic_intelligence.py`; mounted in `router.py` (`119 passed`). Added SQL-scoped, UTC-consistent, deterministic `GET /api/v1/gov/intelligence/summary`, `/recurring` (60-day `>= 2` same-category asset or rounded ~110 m grid cell + rule-based preventive recommendations), `/hotspots` (observed issue counts only, `is_predictive_risk_score: false`), and `/assets` (safe metadata + public & recurring counts, zero exact coordinates).
- **Task 4 (Frontend Dashboards & Recharts):** Installed `recharts` (`3.11.3` locked in `package-lock.json`); created `frontend/src/types/admin.ts`, `frontend/src/services/adminService.ts`, and `frontend/src/pages/gov/GovIntelligencePage.tsx` (10 KPIs with `"Not available"` for nulls, expandable metric definitions, 4 responsive Recharts charts, recurring clusters, rule-based recommendations, observed hotspots, asset registry); upgraded `AdminDashboardPage.tsx` (`/admin`) with read-only Audit Log Viewer & Jurisdiction Rules tables; wired `GovPortalNav.tsx` & `/gov/intelligence` route in `App.tsx`.

### Task 5 — Final Integration, Restart & Verification
- **Backend Restart:** Stopped stale Day 11 daemon (`task-1220`); Vite dev server (`task-352`) preserved. Started FastAPI (`task-1334`, PID `34272`) on `http://127.0.0.1:8000` with zero startup errors.
- **Health, OpenAPI & Unauthenticated Auth Checks (strictly read-only GETs, zero POSTs):**
  - `GET /api/v1/health` → `HEALTH: ok`
  - `GET /api/v1/admin/audit-logs` (`page,page_size,action,entity_type,entity_id,date_from,date_to`) → `HTTP 401`
  - `GET /api/v1/admin/jurisdictions` (`page,page_size,is_active`) → `HTTP 401`
  - `GET /api/v1/gov/intelligence/summary` → `HTTP 401`
  - `GET /api/v1/gov/intelligence/recurring` (`window_days,min_issues`) → `HTTP 401`
  - `GET /api/v1/gov/intelligence/hotspots` (`period_days`) → `HTTP 401`
  - `GET /api/v1/gov/intelligence/assets` → `HTTP 401`
- **Backend Pytest (isolated SQLite):** **`119 passed, 0 failed, 2 warnings in 47.81s`** (two pre-existing harmless warnings only).
- **Frontend Verification (`D:\JanaSetu\frontend`):** `npm run typecheck` **PASS (`0` errors)**; `npm run build` **PASS** (`vite v6.4.6`, `2289` modules transformed in `10.53s`; main bundle `1,315.43 kB`, gzipped `360.63 kB`, non-blocking chunk-size warning from Leaflet + Recharts).

### Remaining Limitations
- **Authenticated live API GETs** were intentionally not invoked during Task 5 to obey the strict zero-POST restriction (no `/auth/demo-token` call); full authenticated RBAC, scope, redaction, and privacy checks passed in isolated SQLite Pytest.
- **Browser automation** was not executed in Task 5; `/admin` and `/gov/intelligence` are ready for manual inspection at `http://localhost:5173`.
- **Geographic risk scoring (`FR-INT-06`)** remains explicitly deferred post-Day 15.
- **Large JS bundle warning** (~1.3 MB / ~360 kB gzipped) may be addressed with route-level code splitting during Day 14–15 polish.
- **Next step:** Day 13 — Accessibility, Notifications & Tamil/English Planning (awaiting user instruction).

---

## Day 13 Completion & Final Verification (2026-12-26)

### Summary of Tasks 1–5
- **Task 1 (Read-Only Audit):** Confirmed `Notification` model (`notifications` table), `user_profiles.preferred_language`, Tamil `name_ta` taxonomy fields, and `Noto Sans Tamil` font stack already existed with zero schema changes required.
- **Task 2 (Backend Notification Service & APIs):** Created `backend/app/schemas/notification.py` (omitting `user_id`), `backend/app/services/notification_service.py` (owner-scoped SQL queries, `commit=False` transaction support, `ExternalNotificationAdapter` seam for deferred `FR-ACC-05`), `backend/app/api/v1/notifications.py` (`GET /notifications`, `GET /notifications/unread-count`, `POST /notifications/{notification_id}/read`, `POST /notifications/read-all`), and `backend/tests/test_notifications.py` (`122 passed`).
- **Task 3 (Eight Workflow Event Integrations):** Added cycle-safe `_ancestor_region_ids()` and `resolve_scoped_reviewer_ids()` (no cross-department/region broadcast; manual-triage falls back strictly to active `district_admin`/`state_admin` in ancestor regions). Wired `create_notification(..., commit=False)` into all 8 events (`issue_created`, `issue_assigned`, `status_updated`, `public_message` excluding `is_internal=True`, `evidence_submitted`, `verification_decision`, `dispute_created`, `dispute_reviewed`) with deduplication, no-op skipping, and zero raw private text/PII. Added `backend/tests/test_notification_events.py` (`125 passed`).
- **Task 4 (Frontend Notification Centre & Unread Badge):** Created `frontend/src/types/notification.ts`, `frontend/src/services/notificationService.ts` (`apiRequest` wrapper), `frontend/src/features/notifications/NotificationContext.tsx` (no polling/WebSockets), `frontend/src/components/NotificationBell.tsx` (`99+` cap, hidden at `0`), and `frontend/src/pages/NotificationsPage.tsx` (`/notifications`, all 7 authenticated roles, filter, Load More, escaped text, rapid-click guards). Wired bell in `PublicLayout.tsx` (desktop + mobile) and clickable unread KPI card on `CitizenDashboardPage.tsx`.
- **Task 5 (Tamil/English i18n, Language Switcher & Accessibility Audit):** Created zero-dependency `frontend/src/i18n/{types,en,ta}.ts`, `frontend/src/contexts/LanguageContext.tsx` (visitor `localStorage` + authoritative backend `PATCH /api/v1/me` sync with revert-on-error and no visitor overwrite on login), `frontend/src/components/LanguageSwitcher.tsx`, and `frontend/src/utils/taxonomyDisplay.ts` (`name_ta` with `name_en` fallback in `ReportIssuePage`). Upgraded `Button` `accent` contrast from `3.64:1` (`#c96f10`) to `5.48:1` (`#a3540a`, WCAG AA), added skip-to-content link + `id="main-content"` in `PublicLayout`, upgraded desktop navbar breakpoint to `lg:` for Tamil label width, fixed suppressed keyboard focus rings, and linked form errors via `aria-describedby` + `role="alert"`.

### Task 6 — Final Integration, Restart & Verification
- **Backend Restart:** Stopped stale Day 12 daemon (`task-1334`, PID `34272`); Vite dev server (`task-352`) preserved. Started updated FastAPI server (`task-1633`, PID `36724`) on `http://127.0.0.1:8000` with zero startup or import errors.
- **Health, OpenAPI & Unauthenticated Live Checks:**
  - `GET /api/v1/health` → `HEALTH: ok | version=0.3.0`
  - Live `/openapi.json`: `GET /api/v1/notifications`, `GET /api/v1/notifications/unread-count`, `POST /api/v1/notifications/{notification_id}/read`, `POST /api/v1/notifications/read-all`, `GET /api/v1/me`, `PATCH /api/v1/me` → all `PRESENT`
  - Unauthenticated calls to all 6 routes → all `HTTP 401`
- **Backend Pytest (isolated SQLite):** **`125 passed, 0 failed, 2 warnings in 80.37s (0:01:20)`** (two pre-existing harmless warnings unchanged: `StarletteDeprecationWarning` on `httpx`/`testclient`, `InsecureKeyLengthWarning` for 46-byte `HS512` test key).
- **Frontend Verification (`D:\JanaSetu\frontend`):** `npm run typecheck` **PASS (`0` errors)**; `npm run build` **PASS** (`vite v6.4.6`, `2298` modules transformed in `13.32s`; `dist/assets/index-Di7BVry8.js 1,353.28 kB`, gzip `370.06 kB`, pre-existing >500 kB chunk warning).
- **Static Responsive & A11y Audit:** `0` large fixed-width overflow classes; `10/10` tables wrapped in `overflow-x-auto` (`11` containers); `14` WCAG 2.1 color pairs computed programmatically.

### Remaining Limitations
- **Authenticated live notification & `PATCH /api/v1/me` checks** were not executed against `JanaSetu-India` (to avoid creating fake notifications or altering a real account's language preference); full behavior is verified in isolated SQLite Pytest.
- **Playwright E2E & live browser viewport tests (`360px`/`768px`/`1280px`)** were not run (Playwright is not installed; scheduled for Day 14).
- **Tamil (`ta`) coverage** is a core navigation/workflow scaffold; longer gov/admin analytics prose and inline form validation strings remain in English. User-generated content is intentionally never translated.
- **External notification channels (`FR-ACC-05`: email/SMS/push)** remain deferred post-Day 15 via `ExternalNotificationAdapter`.
- **No frontend unit test runner** in `frontend/package.json`; pre-existing Vite >500 kB bundle warning remains.
- **Next step:** Day 14 — QA Testing, Security Audit & Bug Fixes (awaiting user instruction).

---

## Day 14 Completion & Final Verification (2026-12-26) *(VERIFIED)*

- **Task 1 (Read-Only QA Readiness Audit & Testing Plan):** Audited all 21 backend test modules (`125` passing), confirmed no frontend unit test runner or Playwright installed, verified live backend (`task-1633`, PID `36724`) & frontend (`task-352`) health, scanned frontend/backend for XSS/SQLi/secret/unsafe-exec sinks (`0` hits), noted `.git` not yet initialized, no rate limiting middleware, `supabase_allow_legacy_hs256=True` default, and `is_supabase_url_valid` accepting `http://`.
- **Task 2 (Backend Security & Edge-Case Pytest Expansion):**
  - Hardened `Settings.is_supabase_url_valid` in `backend/app/core/config.py` to require `https://` when `is_production` is `True` (while preserving `http://` in development/test). `supabase_allow_legacy_hs256` left unchanged.
  - Expanded `backend/tests/test_public_transparency.py` (`test_public_transparency_negative_inputs_and_edge_cases`): non-public exclusion vs. `is_public=True` unassigned/disputed zero-PII checks, malformed UUID (`422`, no traceback), pagination/enum bounds (`422`), SQLi-like filter strings (`200`, `0` rows).
  - Expanded `backend/tests/test_admin_oversight.py` (`test_admin_oversight_negative_filters_and_scope_bypass_resistance`): cross-department/region `entity_id` probes (`200`, `0` rows), malformed UUID/date/pagination (`422`), SQLi-like filters (`200`, `0` rows).
  - Expanded `backend/tests/test_civic_intelligence.py`: `window_days`, `min_issues`, and `period_days` out-of-range/non-numeric checks (`422`) and valid boundary edges (`200`).
  - Created `backend/tests/test_security_matrix.py`: `PATCH /api/v1/me` language security (8 scenarios including `en`/`ta`, invalid `fr`/empty/malformed → `422`, unrelated field preservation, unauth `401`, injected protected fields ignored & other user untouched), 49-case parametrized RBAC GET matrix across all 7 roles (including seeded local `central_admin`), public endpoint unauth `200` sweep, and production HTTPS config tests.
  - **Targeted Pytest:** `59 passed, 1 warning in 46.69s`.
  - **Full Backend Pytest (isolated SQLite):** **`179 passed, 0 failed, 0 skipped, 2 warnings in 122.74s (0:02:02)`** (up from `125` baseline; `+54` new tests; 2 pre-existing harmless warnings unchanged).
- **Task 3 (Playwright E2E Setup & Core Workflow Testing):**
  - Installed `@playwright/test` (`1.66.1`) as a frontend dev dependency and downloaded Chromium (`161.0.8219.4`, v1260). Added npm scripts `test:e2e`, `test:e2e:headed`, `test:e2e:report` in `frontend/package.json`.
  - Created isolated local E2E backend runner `backend/tests/e2e_server.py` (port `8001`, fresh temp SQLite DB, offline throwaway demo secret, in-memory Storage mock — zero `.env` or live Supabase/Storage access) and `frontend/playwright.config.ts` (ports `8001` & `4173`, `workers: 1`, `trace: 'retain-on-failure'`, `screenshot: 'only-on-failure'`). Live dev servers (`task-1633` on `8000`, `task-352` on `5173`) left untouched.
  - Created `frontend/e2e/fixtures/test-helpers.ts` and 6 specs (`auth.spec.ts`, `citizen-report.spec.ts`, `government-workflow.spec.ts`, `evidence-verification.spec.ts`, `notifications.spec.ts`, `language-responsive.spec.ts`) covering `12` end-to-end scenarios.
  - **Real UI Defect Caught & Fixed:** Playwright caught a real horizontal overflow at `1280px` with Tamil active (`scrollWidth=1336 > clientWidth=1280` on `/notifications`). Tightened desktop header spacing in `frontend/src/layouts/PublicLayout.tsx` (`text-xs xl:text-sm`, `px-2 xl:px-3`, `whitespace-nowrap`, user pill `hidden xl:inline-flex`), resolving overflow cleanly across `360px`, `768px`, and `1280px`.
  - **Test Selector Fixes:** Updated strict-mode locators in `evidence-verification.spec.ts`, `government-workflow.spec.ts`, `language-responsive.spec.ts`, `citizen-report.spec.ts`, and `notifications.spec.ts` (plus English reset in `notifications.spec.ts` for order independence).
  - **Playwright Run Result:** **12/12 tests printed `ok`** (~23s execution time across all 6 specs & `360px`/`768px`/`1280px` viewports). *Note:* Playwright's `webServer` teardown hung inside the Windows sandbox after printing `ok 12`; verify clean CLI exit outside sandbox during Task 4/5.
- **Task 4 (Bug Fixes, Security Hygiene & E2E Process Cleanup):**
  - **Playwright Teardown Root Cause & Resolution:** Added `gracefulShutdown: { signal: 'SIGTERM', timeout: 5_000 }` to `frontend/playwright.config.ts` and `atexit` engine disposal + `SIGINT`/`SIGTERM` handlers to `backend/tests/e2e_server.py`. Verified that the hang occurs **only** inside the Windows sandbox (blocking child-process cleanup). Outside the sandbox, `npm run test:e2e` ran all **12 passed (42.1s)** and exited cleanly with **exit code `0`** and **zero lingering processes** on ports `8001`/`4173`. Note: Windows hard termination of Python after `SIGTERM` left the OS temp SQLite file present (`Test-Path` = `True`); next run deletes & recreates it cleanly.
  - **Additional Selector Bug Caught & Fixed:** Fixed timing-dependent strict-mode collision in `frontend/e2e/notifications.spec.ts` (scoping the bell link to `page.getByRole('banner')` so it never collides with the dashboard's clickable `Unread Notifications` KPI card).
  - **Secret & Repository Hygiene Audit:** Zero potential secrets found across source, test, config, SQL, and documentation files (excluding `.env` contents and generated/dependency dirs). Confirmed `.gitignore` covers `.env`, `.env.*`, `*.sqlite`, `playwright-report/`, `test-results/`, `dist/`, `node_modules/`, and `.venv/`. `.git` is not initialized (no Git-history scan performed).
  - **Dependency & Bundle Hygiene:** Verified `@playwright/test` (`1.66.1`) matches across `package.json` & `package-lock.json` (`devDependencies`), with `react` `18.3.1`, `vite` `6.4.6`, `typescript` `5.9.3`, and `recharts` `3.11.3` unchanged. Pre-existing Vite >500 kB bundle chunk warning left documented (no speculative route splitting).
  - **Regression Results:** Backend Pytest **`179 passed, 0 failed, 0 skipped, 2 warnings in 119.61s (0:01:59)`** (exit `0`); Frontend `npm run typecheck` **PASS (`0` errors)**; `npm run build` **PASS** (`2298` modules, `13.17s`); Playwright **`12 passed (42.1s)`** (exit `0` outside sandbox).
- **Task 5 (Final Regression, Security Verification & Phase Completion):**
  - Caught & fixed one timing-dependent strict-mode selector in `frontend/e2e/evidence-verification.spec.ts` (line 130: verification remark matched both timeline entry and verification record card once `/timeline` finished loading — tightened to `{ exact: true }`).
  - **Final Backend Pytest (`D:\JanaSetu\backend`):** **`179 passed, 0 failed, 0 skipped, 2 warnings in 122.39s (0:02:02)`** (**exit code `0`**). Two pre-existing harmless warnings unchanged (`StarletteDeprecationWarning` on `httpx`/`testclient`, `InsecureKeyLengthWarning` for 46-byte `HS512` test key).
  - **Final Frontend Verification (`D:\JanaSetu\frontend`):** `npm run typecheck` **PASS (`0` errors, exit `0`)**; `npm run build` **PASS** (`vite v6.4.6`, `2298` modules, `13.43s`, `dist/assets/index-7ThpUzX_.js 1,353.40 kB`, gzip `370.11 kB`, pre-existing >500 kB chunk warning, **exit code `0`**).
  - **Final Playwright E2E (`D:\JanaSetu\frontend`, outside sandbox):** **`12 passed (43.4s)`**, **`0` failed**, **`0` skipped**, **exit code `0`**. Verified zero orphan processes listening on `8001` and `4173`.
  - **Remaining Limitations:** `.git` not yet initialized (no Git-history scan performed); Playwright `webServer` teardown requires running outside the Windows sandbox; no HTTP rate-limiting middleware (documented for Day 15); pre-existing Vite >500 kB bundle chunk warning; temp E2E SQLite file in `%TEMP%\janasetu_playwright_e2e\` may persist until wiped on the next E2E startup; core Tamil scaffold leaves longer gov/admin prose in English; external email/SMS/push (`FR-ACC-05`) and geographic risk scoring (`FR-INT-06`) remain deferred post-Day 15.
  - **Next step:** Day 15 — Deployment Prep, Docs & Demo Rehearsal (awaiting user instruction).

---

## Day 15 Completion & Final Handover (2026-12-26) *(VERIFIED)*

- **Task 1 (Read-Only Deployment Readiness Audit):** Confirmed `pip check` clean, single `VITE_API_BASE_URL` fallback in `constants.ts`, no deployment configs yet, empty `DATABASE_URL` silent SQLite fallback in prod (`P1`), no rate-limiting middleware (`P1`/`P2`), `react-router-dom` `6.x` npm audit advisories (`P2`; SSR advisory not applicable to client SPA), `.git` not initialized, and `DEMO_AUTH_ENABLED` auto-blocked in prod.
- **Task 2 (Production Configuration Preparation):**
  - Fixed `backend/app/core/database.py` (`init_engine`): fails fast with `RuntimeError` when `APP_ENV=production` and `DATABASE_URL` is missing, empty/whitespace, or `sqlite:*` (preserving existing SQLite dev/test fallback and PostgreSQL pool config). Added `test_production_database_url_fail_fast` in `backend/tests/test_security_matrix.py`.
  - Created `frontend/vercel.json` (SPA fallback rewrite excluding `assets/`, `favicon.ico`, `robots.txt`, `sitemap.xml`, plus `X-Content-Type-Options`, `Referrer-Policy`, `X-Frame-Options: DENY`, `Permissions-Policy` allowing `geolocation=(self)`, and HSTS).
  - Created `backend/render.yaml` (`rootDir: backend`, `PYTHON_VERSION=3.12.10`, `uvicorn app.main:app --host 0.0.0.0 --port $PORT`, `healthCheckPath: /api/v1/health`, `APP_ENV=production`, `DEBUG=false`, `DEMO_AUTH_ENABLED=false`, all secrets/URLs marked `sync: false`, `SUPABASE_ALLOW_LEGACY_HS256` kept `"true"`).
  - Updated `backend/.env.example` and `frontend/.env.example` comments clearly separating backend-only secrets from browser-visible `VITE_*` variables.
  - **Verification:** `VERCEL_JSON: VALID | headers=5`, `RENDER_YAML: VALID_STRUCTURE` (no PyYAML installed), zero secrets/localhost URLs in either deployment file; **Backend Pytest `180 passed, 0 failed, 0 skipped, 2 warnings in 115.78s (0:01:55)`** (exit `0`); **Frontend `npm run typecheck` PASS (`0` errors)**; **`npm run build` PASS (`2298` modules, `13.55s`)**.
- **Task 3 (Documentation, Architecture Notes & Demo Prep):**
  - Rewrote root `README.md` (14 comprehensive sections covering problem/solution, all portals, security, stack, structure, Windows setup, env vars, testing, deployment targets, doc index & honest limitations).
  - Created 6 repository-verified docs under `docs/`: `ARCHITECTURE.md` (5 Mermaid diagrams A–E), `API_DOCUMENTATION.md` (all implemented `/api/v1/*` routes extracted verbatim from `app.openapi()`), `SECURITY.md`, `DATABASE.md` (all 27 tables + 9 RLS policies), `DEMO_SCRIPT.md` (15-section 8–10 min walkthrough + honest disclaimers), and `INTERVIEW_PREPARATION.md` (32 technical Q&As).
  - Validated zero suspicious secrets/fictional URLs, balanced Markdown fences, 5 Mermaid diagrams, 100% OpenAPI route coverage, and `32` interview Q&As.
- **Task 4 (Final Verification, Dry-Run Smoke Check & Handover):**
  - **Structure & Doc Link Audit:** `STRUCTURE_AUDIT: PASS | readme_doc_links=6 | critical_files=11 | git_exists=False`.
  - **Local Read-Only Dev Smoke Check:** `BACKEND_HEALTH: ok | version=0.3.0 | env=development | demo_auth=True`, `OPENAPI_OPS: 69`, `FRONTEND_HOME: HTTP 200 | bytes=1255`, `FRONTEND_TRANSPARENCY: HTTP 200`, `FRONTEND_NOTIFICATIONS: HTTP 200`.
  - **Final Backend Pytest:** **`180 passed, 0 failed, 0 skipped, 2 warnings in 123.77s (0:02:03)`** (**exit code `0`**).
  - **Final Frontend Verification:** `npm run typecheck` **PASS (`0` errors, exit `0`)**; `npm run build` **PASS** (`2298` modules, `13.91s`, `dist/assets/index-7ThpUzX_.js 1,353.40 kB`, gzip `370.11 kB`, pre-existing >500 kB chunk warning, **exit code `0`**).
  - **Final Playwright E2E (isolated `8001`/`4173`, outside sandbox):** **`12 passed (47.0s)`**, **`0` failed**, **`0` skipped**, **exit code `0`**.
  - **Status:** **Day 15 & full 15-day JanaSetu prototype officially COMPLETE and VERIFIED.** Live deployment, Git init/push, and cloud secrets remain manual owner actions.
