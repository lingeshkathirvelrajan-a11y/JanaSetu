# JanaSetu (जनसेतु) — Civic Issue Reporting & Government Operations Portal

**JanaSetu – Unified Citizen–Government Intelligence and Collaboration Platform**  
*People's Voice. Verified Action. Better Governance.*

> **Important Prototype Disclaimer:** JanaSetu is an independent academic and portfolio civic-technology prototype focused on **Coimbatore, Tamil Nadu, India**. It is **not** officially approved by, affiliated with, endorsed by, or integrated with any real government authority. All departments, accounts, civic issues, assets, projects, and metrics in the prototype are **simulated demonstration data**. Do **not** use JanaSetu for real emergencies.

---

## 1. Problem Statement

Civic issue reporting frequently breaks down between citizens and administrative agencies because reports lack accurate location data, route to the wrong department level (local body vs. state highway vs. national corridor), allow silent closures without independent proof, and provide limited public transparency without exposing private citizen data.

## 2. Project Objectives

- Enable structured, non-emergency civic issue reporting with map pinning and private photo evidence.
- Automatically route issues using database-driven jurisdiction rules across local, state, and central simulated authorities.
- Enforce separation of duties so operators cannot self-verify their own repair evidence.
- Preserve full auditability across disputes, reopenings, and re-verification cycles.
- Expose zero-PII public transparency aggregates, rounded maps, and source-attributed civic projects.
- Support accessible English (`en`) and core Tamil (`ta`) UI localization with database-backed preference persistence.

## 3. Proposed Solution

JanaSetu is a **4-layer modular monolith** (`api/v1` → `services` → `repositories` → `models`) powered by FastAPI, React + TypeScript + Vite, and Supabase (PostgreSQL + Auth + private Storage). It combines deterministic intelligence (duplicate detection, explainable priority v2, Option A safe routing, recurring issue detection, advisory OpenCV image checks) with human oversight and strict RBAC.

## 4. Main Features

### Citizen Portal (`/citizen`, `/citizen/report`, `/citizen/issues/:id`)
- Supabase Auth login/registration (plus development-only simulated demo login panel).
- Interactive Coimbatore Leaflet map pin picker, GPS option, and manual coordinate fallback.
- Real taxonomy category/region selectors with verified Tamil (`name_ta`) labels when Tamil is active.
- Private evidence photo upload (JPEG/PNG/WebP, max 5 MB, Pillow byte-decode validation, SHA-256 fingerprint).
- Reference code generation (`JS-CBE-YYYY-NNNNNN`), live KPI cards, paginated My Reports, chronological status timeline, short-lived signed-URL evidence viewing (max 300 s), public two-way messaging, reporter feedback (`resolved → closed`), and dispute raising (`pending_verification` / `resolved → disputed`).

### Government Operations Portal (`/gov`, `/gov/queue`, `/gov/issues/:id`, `/gov/disputes`, `/gov/analytics`)
- Fail-closed department and descendant-region queue scoping (`scope_service.py`).
- Supervisor assignment/reassignment (`issue_assignments`), canonical state-machine transitions (`409` on invalid jumps), duplicate/related review (`confirm`/`dismiss`), lossless priority override JSON, public replies & `notes:view_internal`-gated staff notes.
- Resolution evidence upload with exact SHA-256 reuse detection and advisory OpenCV signals (`cv_advisory_v1`: sharpness, brightness, contrast/blank flags, optional resized histogram/diff).
- Independent human verification checklist (`403` self-verification block) and scoped dispute review (`under_review`, `upheld_reopened`, `dismissed`).

### Administrator Capabilities (`/admin`)
- Read-only scoped Audit Log Viewer (`audit:view_scoped`) with recursive metadata redaction (omits `actor_id` and `request_id`).
- Read-only Jurisdiction Routing Rules table (omits internal `notes`).
- `platform_admin`-only technical governance redaction (blocks exact addresses, private coordinates, descriptions, and private evidence photos).

### Civic Intelligence & Advisory Predictive Intelligence (`/gov/intelligence`, `/gov/ai`)
- Scoped performance metrics, resolution rates, and monthly/status/category/region breakdowns with `"Not available"` for null values.
- Deterministic 60-day recurring issue detection (asset-linked or rounded ~110 m grid cells) and rule-based preventive maintenance recommendations.
- Observed civic hotspot counts (`is_predictive_risk_score: false` for the descriptive hotspot table).
- **Module 18 advisory predictions (`CivicPredictionSection.tsx`):** Historical weekly UTC trends, short-horizon volume projection bands with honest `insufficient_data` withholding, explainable 0–100 heuristic hotspot/category/asset risk scores (`civic_prediction_v1`), read-only preventive priorities, and opt-in bilingual AI/fallback summaries.
- Infrastructure asset registry with public/recurring counts and zero exact coordinates.
- Responsive Recharts (`3.11.3`) visualizations.

### AI-Powered Capabilities (Modules 15–18) & Unified AI Dashboard (`/gov/ai`)
- **Module 15 — AI Smart Civic Assistant (`POST /api/v1/ai/assistant/chat`):** Stateless bilingual (`en`/`ta`) advisory chat using the globally mounted `CivicAssistantWidget` (`openCivicAssistant()`). Authenticated (`get_current_user`), no database session attached, bounded history (max `6` turns, `1,000` chars/message), per-user rate limit (`assistant` scope), and verified knowledge-base fallback (`knowledge_base_fallback`).
- **Module 16 — AI Complaint Analysis (`POST /api/v1/ai/complaints/analyze`):** Read-only draft-complaint analyzer mounted inside `/citizen/report` (`require_permission("issue:create")`, citizen only). Returns structured category, `asset_class_hint`, safety flag, priority `v2`, routing preview, missing-information checklist, and privacy-safe duplicate warnings. Citizens must explicitly click apply controls — complaints are never auto-submitted. Never sends private `address_text` or exact GPS coordinates to Gemini.
- **Module 17 — AI Visual Civic Issue Detection (`POST /api/v1/ai/visual/analyze`):** Read-only multipart image analyzer mounted inside `/citizen/report` (`require_permission("issue:create")`, citizen only). Validates JPEG/PNG/WebP up to `5 MB` via bounded stream read, strips EXIF/GPS metadata in memory, performs OpenCV image-quality checks, guarantees `file.close()`, and makes zero disk writes, zero Storage uploads, and zero DB writes. Falls back to offline quality-only mode (`rule_based_fallback`) when Gemini is unavailable.
- **Module 18 — AI Civic Prediction & Hotspot Intelligence (`GET /api/v1/gov/intelligence/predictions/overview`, `POST /api/v1/gov/intelligence/predictions/explain`):** Read-only scoped prediction engine (`require_permission("analytics:view_scoped")`) separating observed weekly trends from conservative volume projection bands (`null` when `insufficient_data`), transparent 0–100 heuristic scoring, `platform_admin` redaction, and opt-in EN/TA AI narrative generation (never auto-called; independent `civic_prediction` rate limit on `/explain` only).
- **Unified AI Dashboard (`/gov/ai`):** Government-facing AI Hub (`GovAIDashboardPage.tsx`, accessible to all 6 government roles via `GovPortalNav`) providing honest API reachability via `GET /api/v1/health` (never inferring live Gemini uptime), launching the global Module 15 assistant, documenting Modules 16–17 honestly as citizen-intake-only (`issue:create`), and embedding Module 18 strictly for roles holding `analytics:view_scoped` (permission-required notice with zero API calls for `dept_operator`).

> **Note on Live Gemini Integration:** All four AI modules share `llm_provider.py` (`GEMINI_API_KEY` backend-only). When `GEMINI_API_KEY` is unset or `AI_ENABLED=false`, each module returns an honest deterministic fallback (`source_mode`: `knowledge_base_fallback` or `rule_based_fallback`). Live external Gemini API execution has **not** been tested locally because no key is configured in the local development environment.

### Public Transparency & Community Feedback (`/transparency`, `/transparency/map`, `/transparency/issues`, `/transparency/issues/:id`, `/transparency/projects`)
- Unauthenticated zero-PII endpoints strictly filtered to `is_public == True`.
- Leaflet map plotting only rounded `public_lat` / `public_lng` (~110 m grid) with XSS-safe DOM popups.
- Independent community feedback (`POST/GET /api/v1/issues/{id}/community-feedback`) for non-reporter citizens on publicly `resolved`/`closed` issues (`403` self-community-feedback block).
- Source-attributed simulated public projects directory.

### Notifications & Multilingual Support (`/notifications`)
- Owner-scoped in-app notifications (`GET /notifications`, `/unread-count`, `POST /{id}/read`, `/read-all`) — omits `user_id`.
- Eight atomic, PII-free workflow triggers (`issue_created`, `issue_assigned`, `status_updated`, `public_message` excluding `is_internal=True`, `evidence_submitted`, `verification_decision`, `dispute_created`, `dispute_reviewed`).
- Global `NotificationBell` badge (`99+` cap, hidden at `0`) and clickable citizen dashboard KPI card.
- Zero-dependency `en`/`ta` dictionary scaffold (`LanguageContext`, `LanguageSwitcher`) with visitor `localStorage` persistence and authoritative authenticated `PATCH /api/v1/me` synchronization.

## 5. Security Mechanisms

- **ES256/JWKS JWT Verification** (`PyJWKClient`) with strict algorithm routing, issuer/audience/subject/role checks, and gated legacy HS256 compatibility.
- **Database-backed RBAC** across 8 canonical roles (`public_visitor`, `citizen`, `dept_operator`, `dept_supervisor`, `district_admin`, `state_admin`, `central_admin`, `platform_admin`).
- **Fail-closed Scoping & Ownership Checks** (`404` anti-enumeration for non-owned resources, `403` cross-role/scope).
- **Production Fail-Fast Guards:** `APP_ENV=production` disables demo auth/admin login, disables public `/docs`, `/redoc`, and `/openapi.json` routes (keeping `/api/v1/health` available), requires HTTPS `SUPABASE_URL`, and refuses missing/empty/SQLite `DATABASE_URL`.
- **Upload & Storage Privacy:** magic-byte/Pillow verification, random UUID object paths, private bucket (`janasetu-evidence-private`), short-lived signed URLs (`60–300 s`), SHA-256 hashing, and in-memory EXIF/GPS stripping on Module 17 visual analysis.
- **AI Safety & Per-User Rate Limiting:** Independent in-memory `SlidingWindowRateLimiter` scopes (`assistant`, `complaint_analyzer`, `visual_analyzer`, `civic_prediction`) returning `429 RATE_LIMITED` + `Retry-After`, secret scrubbing, untrusted-input sanitization, and anonymized aggregate prompts for Module 18.
- **Explicit CORS** (no `*` wildcard), safe error envelopes (no client stack traces), recursive audit-log redaction, and WCAG AA `accent` button contrast (`5.48:1`).

## 6. Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend** | React `18.3.1`, TypeScript `5.9.3`, Vite `6.4.6`, Tailwind CSS `3.4.17`, React Router `6.28.0`, Lucide React, Leaflet `1.9.4`, Recharts `3.11.3`, `@supabase/supabase-js` |
| **Backend** | Python `3.12.10`, FastAPI, Uvicorn, Pydantic v2, SQLAlchemy 2.0, `psycopg2-binary`, `PyJWT[crypto]`, `httpx`, `python-multipart`, Pillow, `opencv-python-headless` |
| **Database & Storage** | PostgreSQL via Supabase (27 tables, RLS enabled on all 27), private Supabase Storage (`janasetu-evidence-private`), portable SQLite fallback for dev/tests |
| **Testing** | Pytest (`30` test files, `313 passed, 0 failed, 0 skipped`, `2` warnings in Day 6 Task 4), Playwright `1.66.1` + Chromium (`11` specs, `41 passed, 0 failed, 0 skipped` in Day 6 Task 4), TypeScript typecheck passed, production build passed (with existing large-bundle warning) |
| **Deployment Targets** | Vercel (`frontend/vercel.json`), Render (`backend/render.yaml`), Supabase |

## 7. Project Folder Structure

```text
D:\JanaSetu\
├── backend/
│   ├── app/
│   │   ├── api/v1/          # FastAPI routers (auth, taxonomy, portals, issues, gov, admin, intelligence, prediction, public, notifications, routing, assistant, complaint_analyzer, visual_analyzer, health)
│   │   ├── core/            # config, database, errors, logging_config, security
│   │   ├── models/          # SQLAlchemy 2.0 ORM entities (27 tables)
│   │   ├── repositories/    # Data access layer
│   │   ├── schemas/         # Pydantic v2 request/response DTOs (incl. assistant, complaint_analyzer, visual_analyzer, prediction)
│   │   ├── services/        # Business logic (routing, duplicate, priority, state, scope, evidence, cv_advisory, verification, feedback_dispute, public, admin, intelligence, prediction, notification, storage, seed, llm_provider, ai_safety, ai_knowledge_base, ai_assistant, complaint_analyzer, visual_analyzer)
│   │   ├── utils/           # geo.py, file_validation.py
│   │   └── main.py          # FastAPI entry point
│   ├── database/            # 001_check_postgis.sql .. 004_seed_coimbatore.sql
│   ├── tests/               # 30 Pytest modules (313 tests) + conftest.py + isolated e2e_server.py
│   ├── render.yaml          # Render Blueprint template (incl. AI env templates)
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── e2e/                 # 11 Playwright E2E specs (41 tests) + fixtures
│   ├── src/
│   │   ├── components/      # Reusable UI, NotificationBell, LanguageSwitcher, CivicAssistantWidget, ComplaintAnalyzerPanel, VisualAnalyzerPanel, CivicPredictionSection, maps, sections
│   │   ├── contexts/        # LanguageContext
│   │   ├── features/        # auth/ (AuthContext, ProtectedRoute), notifications/ (NotificationContext)
│   │   ├── i18n/            # types.ts, en.ts, ta.ts
│   │   ├── layouts/         # PublicLayout, DashboardLayout
│   │   ├── pages/           # Public, Citizen, Gov (incl. GovIntelligencePage, GovAIDashboardPage), Admin, Notifications, Auth pages
│   │   ├── services/        # Native fetch() API client wrappers
│   │   ├── styles/          # index.css (Tailwind + Noto Sans Tamil stack)
│   │   ├── types/           # Strict TypeScript DTO interfaces
│   │   └── utils/           # constants, issueDisplay, taxonomyDisplay, cn
│   ├── playwright.config.ts
│   ├── vercel.json          # SPA fallback rewrite + security headers
│   ├── package.json
│   └── .env.example
├── docs/                    # ARCHITECTURE, API_DOCUMENTATION, SECURITY, DATABASE, DEMO_SCRIPT, INTERVIEW_PREPARATION
├── .gitignore
├── README.md
└── *.md                     # Foundation docs (ROADMAP, PROGRESS, RULES, DECISIONS, OVERVIEW, REQUIREMENTS, SYSTEM_ARCHITECTURE, DATABASE_DESIGN, MODULE_SPECIFICATIONS)
```

## 8. System Requirements

- Windows / macOS / Linux with PowerShell or Bash.
- Python `3.12.x` (`backend/.venv`).
- Node.js `18+` and `npm`.
- Optional for live mode: Supabase project with PostgreSQL, Auth, and private Storage bucket `janasetu-evidence-private`.

## 9. Local Development Setup (Windows PowerShell)

### Terminal 1 — Backend (FastAPI)

```powershell
Set-Location D:\JanaSetu\backend

# First time only
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env

# Start FastAPI dev server (falls back to local SQLite if DATABASE_URL is blank in development)
.\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000
```

- Health check: `http://127.0.0.1:8000/api/v1/health`
- Interactive OpenAPI docs: `http://127.0.0.1:8000/docs`

### Terminal 2 — Frontend (React + Vite)

```powershell
Set-Location D:\JanaSetu\frontend

# First time only
npm install
Copy-Item .env.example .env

# Start Vite dev server
npm run dev -- --port 5173
```

- Application URL: `http://localhost:5173`

## 10. Environment Variable Configuration

### Backend (`backend/.env` — server-side only, never expose)
- `APP_ENV` (`development` | `staging` | `production`), `DEBUG`, `CORS_ORIGINS` (explicit comma-separated origins).
- `DATABASE_URL` (PostgreSQL `postgresql+psycopg2://...?sslmode=require`; **required** in production, refuses SQLite).
- `SUPABASE_URL` (**HTTPS required** in production), `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY` (**backend only!**), `SUPABASE_JWT_AUDIENCE` (`authenticated`).
- Optional: `SUPABASE_JWKS_URL`, `SUPABASE_JWKS_CACHE_TTL_SECONDS`, `SUPABASE_JWKS_TIMEOUT_SECONDS`, `SUPABASE_ALLOW_LEGACY_HS256`, `SUPABASE_JWT_SECRET`.
- Storage: `STORAGE_BUCKET_PRIVATE` (`janasetu-evidence-private`), `STORAGE_BUCKET_PUBLIC`, `MAX_UPLOAD_MB` (`5`).
- Dev only: `DEMO_AUTH_ENABLED` (**must be `false` in production**), `DEMO_JWT_SECRET` (32+ chars), `DEMO_ADMIN_EMAIL`, `DEMO_ADMIN_PASSWORD` (blank in production), `DEMO_ADMIN_TARGET_EMAIL`.
- Shared AI provider (backend only — never expose to frontend): `AI_ENABLED` (`true`), `AI_PROVIDER` (`gemini`), `GEMINI_API_KEY` (optional secret; leave blank for deterministic fallback), `AI_MODEL` (`gemini-3.5-flash-lite`), `AI_REQUEST_TIMEOUT_SECONDS` (`15`), `AI_MAX_OUTPUT_TOKENS` (`512`), `AI_RATE_LIMIT_MAX_REQUESTS` (`15`), `AI_RATE_LIMIT_WINDOW_SECONDS` (`60`).

### Frontend (`frontend/.env` — embedded in public browser bundle!)
- `VITE_APP_ENV`, `VITE_API_BASE_URL` (e.g., `http://127.0.0.1:8000/api/v1` locally), `VITE_DEMO_MODE`.
- `VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY` (public anon key only — never put `SUPABASE_SERVICE_ROLE_KEY` or `DATABASE_URL` here).

## 11. Testing Instructions & Current Inventory

> **Test Status Note:** Completed **Day 6, Task 4** final regression results: backend Pytest **`313 passed, 0 failed, 0 skipped`** (`2` warnings), frontend Playwright E2E **`41 passed, 0 failed, 0 skipped`** across `11` specifications, frontend TypeScript typecheck **passed**, and frontend production build **passed** (with the previously documented large-bundle warning).

```powershell
# Backend test suite (30 files, 313 collected tests; isolated temp SQLite + offline keys + mocked Storage/AI)
Set-Location D:\JanaSetu\backend
.\.venv\Scripts\pytest.exe -v

# Frontend TypeScript check & production build
Set-Location D:\JanaSetu\frontend
npm run typecheck
npm run build

# Playwright E2E suite (11 specs, 41 tests; isolated 127.0.0.1:8001 backend + 127.0.0.1:4173 Vite server)
Set-Location D:\JanaSetu\frontend
npm run test:e2e
```

## 12. Deployment Architecture & Prerequisites

- **Frontend:** Vercel (`frontend/vercel.json` — SPA rewrite excluding static assets + 5 security headers).
- **Backend:** Render (`backend/render.yaml` — Python `3.12.10`, `rootDir: backend`, `uvicorn app.main:app --host 0.0.0.0 --port $PORT`, health check `/api/v1/health`, all secrets `sync: false`).
- **Database & Storage:** Existing Supabase project (`JanaSetu-India`).

**Manual prerequisites (cloud provisioning not yet executed):**
1. Review working tree, confirm `.gitignore` excludes `.env*`/DB files, commit updates to the existing `main` branch (`origin`: GitHub repository), and push when ready.
2. Create Render Web Service and configure all `sync: false` dashboard variables (using exact deployed Vercel HTTPS origin in `CORS_ORIGINS`; set `GEMINI_API_KEY` only if enabling live Gemini).
3. Create Vercel project (Root Directory `frontend`, Build `npm run build`, Output `dist`) and set `VITE_*` production variables (`VITE_DEMO_MODE=false`).
4. Update Supabase Auth Site URL & Redirect URLs to the deployed Vercel HTTPS origin and ensure the project is active (not paused).

## 13. Documentation Index

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — System architecture & 5 Mermaid diagrams.
- [docs/API_DOCUMENTATION.md](docs/API_DOCUMENTATION.md) — Complete implemented FastAPI endpoint reference.
- [docs/SECURITY.md](docs/SECURITY.md) — Auth, JWT, RBAC, storage privacy, fail-fast guards & audit controls.
- [docs/DATABASE.md](docs/DATABASE.md) — All 27 tables, relationships, constraints, RLS policies & migrations.
- [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md) — 8–10 minute professional multi-role demonstration script.
- [docs/INTERVIEW_PREPARATION.md](docs/INTERVIEW_PREPARATION.md) — 32 technical Q&As grounded in actual implementation.

## 14. Current Limitations & Future Enhancements

- **No live Gemini API key configured locally:** Modules 15–18 have been verified with mocked LLM responses and deterministic fallbacks; live external Gemini integration remains untested locally.
- **In-memory AI rate limiting only:** Per-worker `SlidingWindowRateLimiter` instances are not shared across multiple workers or replicas; multi-worker production should add Redis or edge rate limiting.
- **No global HTTP rate-limiting middleware** for non-AI endpoints (recommended before untrusted public traffic).
- **`react-router-dom` `6.x` / `react-router` advisories:** Fresh `npm audit --omit=dev` (Day 6 Task 2) reported **`2` vulnerabilities (`1` high transitive, `1` moderate direct)**; SSR-only advisories do not apply to this client SPA, and breaking v7 upgrade remains deferred.
- **Backend `pip-audit` pending:** `pip-audit` is not installed in `backend/.venv`.
- **Bundle size warning:** Vite main JS chunk is ~1.52 MB (~402 kB gzipped due to Leaflet + Recharts); route-level code splitting is a future optimization.
- **Legacy HS256 compatibility flag:** `SUPABASE_ALLOW_LEGACY_HS256` defaults to `"true"` in `config.py` / `render.yaml` (inactive unless `SUPABASE_JWT_SECRET` is set); disable in production if only ES256 JWKS tokens are issued.
- **Sparse local live DB data:** Live `district_admin` prediction overview returns `insufficient_data` honestly (`total_issues = 1`).
- **Tamil (`ta`) localization:** All core navigation, notification, and AI module namespaces (`nav`, `aiHub`, `prediction`, `assistant`, `analyzer`, `visual`) have 100% EN/TA key parity; longer legacy gov/admin analytics prose remains in English. User-generated content is never translated.
- **Deferred future enhancements:** External email/SMS/push notifications (`FR-ACC-05`), voice-assisted reporting, multi-district datasets, and formal DPDP Act 2023 retention workflows.
