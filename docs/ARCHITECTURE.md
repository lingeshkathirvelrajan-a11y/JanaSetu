# JanaSetu — System Architecture Documentation

## 1. Overall System Architecture

JanaSetu follows a **modular monolith** architecture separating presentation (`frontend/`), HTTP/API routing & domain logic (`backend/app/`), and managed persistence/auth/storage (Supabase PostgreSQL, Auth, and private Storage).

### Diagram A — High-Level System Architecture

```mermaid
flowchart LR
    Citizen["Citizen / Visitor / Staff Browser"]
    subgraph FE["Frontend (React + TypeScript + Vite)"]
        UI["Pages & Components\n(Tailwind, Leaflet, Recharts, AI Hub)"]
        Ctx["AuthContext · LanguageContext\nNotificationContext"]
        API["services/* (native fetch wrapper)"]
    end

    subgraph BE["Backend (Python + FastAPI — /api/v1)"]
        Routers["api/v1/* Routers (19 sub-routers)\n(Auth, Pydantic v2 DTOs)"]
        Services["services/* Business Logic\n(Scope, State, Routing, Priority, CV, Notif, AI)"]
        Repos["repositories/* SQL/ORM"]
        Models["models/entities.py (27 tables)"]
    end

    subgraph AI["Optional External LLM (Backend Only)"]
        Gem["Google Gemini Interactions API\n(fallback when unset/unavailable)"]
    end

    subgraph SB["Supabase (Managed Services)"]
        PG["PostgreSQL\n(27 tables, 27 RLS flags, 9 policies)"]
        Auth["Supabase Auth\n(ES256 JWKS / Legacy HS256)"]
        Store["Private Storage Bucket\n(janasetu-evidence-private)"]
    end

    Citizen --> UI
    UI --> Ctx
    UI --> API
    API -->|HTTPS + Bearer JWT| Routers
    Routers --> Services
    Services --> Repos
    Repos --> Models
    Models -->|SQLAlchemy psycopg2 + SSL| PG
    Ctx -->|Sign in / getSession| Auth
    Routers -.->|Fetch public JWKS| Auth
    Services -->|Service-role backend only| Store
    Services -.->|HTTPS when GEMINI_API_KEY set| Gem
```

## 2. Frontend Architecture

- **Framework:** React `18.3.1`, TypeScript, Vite `6.4.6`, Tailwind CSS `3.4.17`, React Router `6.28.0`.
- **Provider Hierarchy** (`frontend/src/App.tsx`): `AuthProvider` → `LanguageProvider` → `NotificationProvider` → `BrowserRouter` → `PublicLayout` (globally mounts a single `<CivicAssistantWidget />`) → routes.
- **API Layer:** Centralized `apiRequest()` in `frontend/src/services/api.ts` using native `fetch()` (no Axios), attaching the active Bearer JWT automatically and normalizing backend error envelopes into `ApiClientError`.
- **Key Domain Services:** `authService`, `issueService`, `govService`, `publicService`, `adminService`, `notificationService`, `taxonomyService`, `assistantService`, `complaintAnalyzerService`, `visualAnalyzerService`, `predictionService`.
- **Maps & Analytics:** Leaflet `1.9.4` + OpenStreetMap (XSS-safe DOM node popups) and Recharts `3.11.3`.
- **i18n:** Zero-dependency `en`/`ta` dictionaries (`src/i18n/`: `nav`, `aiHub`, `prediction`, `assistant`, `analyzer`, `visual` at 100% key parity) with `Noto Sans Tamil` web font stack, `document.documentElement.lang` syncing, visitor `localStorage`, and authoritative backend `PATCH /api/v1/me` persistence.
- **Unified AI Dashboard (`/gov/ai`):** `GovAIDashboardPage.tsx` (protected for all 6 government roles via `ProtectedRoute`, linked from `GovPortalNav`) reuses `openCivicAssistant()` (Module 15), presents Modules 16–17 honestly as citizen-intake-only informational cards without mounting unauthorized analyzers, and embeds `<CivicPredictionSection />` (Module 18) strictly when `analytics:view_scoped` is held (showing a permission-required notice with zero prediction API calls for `dept_operator`, and retaining redaction for `platform_admin`). API status uses `useHealth()` strictly for backend reachability — never inferring live Gemini uptime.

## 3. Backend Architecture (4-Layer Modular Monolith)

1. **`app/api/v1/`** — HTTP route handlers, FastAPI dependencies (`get_current_user`, `require_roles`, `require_permission`), and Pydantic v2 DTO validation.
2. **`app/services/`** — Domain rules:
   - `routing_service.py`: Option A strict-safety hierarchy traversal (exact asset → wildcard region → manual triage).
   - `duplicate_service.py`: Pure-Python text similarity + Haversine proximity (`150 m` / `50 m`, 30-day window).
   - `priority_service.py`: Explainable formula `v2` (`0–100` clamped, severity + safety + confirmed duplicates + age).
   - `scope_service.py`: Fail-closed department & cycle-safe BFS descendant region SQL filters.
   - `issue_state_service.py`: Canonical lifecycle state machine (`409` invalid jumps, anti-self-verification, evidence gates).
   - `gov_workflow_service.py`: Assignments, duplicate review, lossless priority override JSON, public/internal messages.
   - `evidence_service.py` & `cv_advisory_service.py`: Private upload, SHA-256 reuse check, advisory OpenCV signals (`cv_advisory_v1`).
   - `verification_service.py`: Independent human verification checklist & decision transitions.
   - `feedback_dispute_service.py`: Reporter feedback, disputes, scoped review/reopen, independent community feedback.
   - `public_service.py`: Zero-PII public aggregations (`is_public == True` only, rounded coordinates).
   - `admin_service.py` & `intelligence_service.py`: Redacted scoped audit logs, jurisdiction rules, recurring/hotspot/asset intelligence.
   - `notification_service.py`: Owner-scoped in-app notifications (`commit=False` for caller transaction atomicity) & scoped reviewer resolver.
   - `storage_service.py`: Backend-only `httpx` client for Supabase private Storage (`x-upsert: false`, 60–300 s signed URLs).
   - **Shared AI Foundation (`llm_provider.py`, `ai_safety.py`):** Reusable Gemini Interactions API client (text + structured JSON + image bytes), secret scrubbing, untrusted-input sanitization, and per-user in-memory `SlidingWindowRateLimiter`.
   - **AI Domain Services (Read-Only, Zero New DB Tables):** `ai_assistant_service.py` + `ai_knowledge_base.py` (Module 15), `complaint_analyzer_service.py` (Module 16), `visual_analyzer_service.py` (Module 17), and `prediction_service.py` (Module 18 — pure-Python deterministic trends, `civic_prediction_v1` heuristic scoring, honest `insufficient_data`, optional anonymized narrative).
3. **`app/repositories/`** — Parameterized SQLAlchemy 2.0 queries (zero raw interpolated SQL).
4. **`app/models/entities.py`** — Portable 27-table ORM schema compatible with PostgreSQL and SQLite.

## 4. Core Workflow Diagrams

### Diagram B — Citizen Issue-Reporting Workflow

```mermaid
sequenceDiagram
    actor C as Citizen
    participant FE as /citizen/report
    participant API as FastAPI /api/v1
    participant R as routing · duplicate · priority
    participant DB as PostgreSQL
    participant ST as Private Storage

    C->>FE: Fill title, description, category, region, map pin, optional photo
    FE->>API: POST /issues (Bearer JWT)
    API->>API: Verify JWT + issue:create + derive reporter_id
    API->>R: Resolve dept (Option A), check duplicates, compute priority v2
    API->>DB: Single TX: issue + location + status_history + assignment + audit_log + suggested relations + notification (issue_created)
    DB-->>API: Commit OK (JS-CBE-YYYY-NNNNNN)
    API-->>FE: 201 Created
    opt Optional photo selected
        FE->>API: POST /issues/{id}/attachments (multipart)
        API->>API: Check 5 MB + MIME/ext + Pillow decode + SHA-256 + EXIF
        API->>ST: Upload private UUID object (no public URL)
        API->>DB: Save issue_attachments metadata (rollback cleans up Storage)
        API-->>FE: 201 Created
    end
    FE-->>C: Show reference code & tracking link
```

### Diagram C — Government Issue-Resolution Workflow

```mermaid
flowchart TD
    S["submitted"] --> UR["under_review"]
    S --> AS["assigned"]
    UR --> AS
    AS --> IP["in_progress"]
    IP -->|Upload resolution_evidence| PV["pending_verification"]
    PV -->|Separate supervisor approves| RS["resolved"]
    PV -->|needs_rework / rejected| IP
    RS -->|Reporter confirms closure| CL["closed"]
    PV -->|Reporter raises dispute| DP["disputed"]
    RS -->|Reporter raises dispute| DP
    DP -->|Supervisor upholds| RO["reopened"]
    DP -->|Supervisor dismisses| CL
    RO --> IP
    S -.->|Duplicate / invalid| DUP["duplicate / rejected"]
```

### Diagram D — Authentication and Authorization Flow

```mermaid
sequenceDiagram
    actor U as User
    participant FE as AuthContext
    participant SB as Supabase Auth
    participant BE as FastAPI security.py
    participant DB as PostgreSQL (users/roles/perms)

    U->>FE: Sign in (email + password)
    FE->>SB: signInWithPassword()
    SB-->>FE: ES256 Access Token (JWT)
    FE->>BE: POST /api/v1/auth/sync-profile (Bearer JWT)
    BE->>SB: Fetch/cache public JWKS (kid required)
    BE->>BE: Verify ES256 sig, iss, aud='authenticated', sub, exp, role
    BE->>DB: Create/update user (self-signup = citizen role ONLY)
    FE->>BE: GET /api/v1/me (Bearer JWT)
    BE->>DB: Load authoritative roles, permissions & dept/region scope
    BE-->>FE: AuthenticatedUserOut (includes preferred_language)
    Note over FE,BE: Demo HS256 login is strictly disabled when APP_ENV=production
```

### Diagram E — Evidence Upload & Independent Verification Workflow

```mermaid
flowchart LR
    OP["Dept Operator\n(assigned only)"] -->|POST /gov/issues/:id/evidence| VAL["Validate bytes\n(Pillow, 5 MB, JPEG/PNG/WebP)"]
    VAL --> HASH["SHA-256 reuse check\n(boolean flags only)"]
    HASH --> ST["Upload private UUID path\n(janasetu-evidence-private)"]
    ST --> CV["OpenCV advisory signals\n(cv_advisory_v1 — info only)"]
    CV --> DB["Save resolution_evidence +\naudit_log + notify scoped reviewers"]
    DB --> GATE{"Verifier != uploader &\nhas verification:approve?"}
    GATE -- No --> BLK["403 FORBIDDEN_SELF_VERIFICATION"]
    GATE -- Yes --> VER["POST /gov/issues/:id/verify\n(checklist + remarks)"]
    VER --> TX["Atomic TX: verification_record +\nstatus transition + audit_log + notifications"]
```

## 5. Notification, Security Boundary & Deployment Notes

- **Notifications:** Relational in-app only (`notifications` table); `ExternalNotificationAdapter` protocol seam reserved for deferred email/SMS/push (`FR-ACC-05`). Workflow calls pass `commit=False` so rollbacks remove orphaned notifications.
- **Security Boundaries:** Frontend route guards (`ProtectedRoute`) improve UX only; all auth, RBAC, scope, ownership, redaction, and state checks run strictly inside FastAPI.
- **Production Deployment Architecture:** Vercel serves static Vite output (`frontend/vercel.json` with SPA rewrite & security headers) → HTTPS calls to Render FastAPI web service (`backend/render.yaml`, `APP_ENV=production`, `DEMO_AUTH_ENABLED=false`, public OpenAPI docs disabled, fail-fast PostgreSQL check, optional `GEMINI_API_KEY` via `sync: false`) → Supabase (`JanaSetu-India` PostgreSQL + Auth + private Storage). No Redis, Kafka, Docker, or separate microservices are currently implemented.
