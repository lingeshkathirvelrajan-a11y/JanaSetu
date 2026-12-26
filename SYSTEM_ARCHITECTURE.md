# SYSTEM ARCHITECTURE — JANASETU (जनसेतु)

This document describes the technical architecture, technology stack, repository structure, API conventions, security model, image verification pipeline, and deployment strategy for JanaSetu.

---

## 1. Architectural Philosophy: Modular Monolith

### Beginner Explanation
A **modular monolith** means we run **one** backend server (`FastAPI`) and **one** frontend app (`React`), instead of splitting the system into 10 separate servers (*microservices*). Inside the backend, code is strictly organised into clean folders/modules (auth, issues, routing, verification, analytics, public transparency).

**Why this is the right choice for JanaSetu:**
- Easier to build, debug, test, and explain in academic/placement interviews.
- One database, one deployment service, lower hosting cost, zero distributed-system overhead.
- Avoids unnecessary tools such as microservices, Kafka, Redis, or Kubernetes.
- Clean service boundaries mean individual modules could be extracted later *if* real nationwide traffic ever demanded it.

---

## 2. High-Level System Diagram

```text
┌──────────────────────────────────────────────────────────────────────┐
│                         USER'S BROWSER / MOBILE                      │
│   React + TypeScript + Vite + Tailwind CSS + Recharts + Leaflet/OSM  │
│   - Public Transparency Portal    - Citizen Portal                   │
│   - Government Operations Portal  - Admin & Intelligence Dashboards  │
└──────────────────┬─────────────────────────────┬─────────────────────┘
                   │ HTTPS (REST JSON / Multipart)│ Auth Sign-In / Session
                   ▼                             ▼
┌─────────────────────────────────┐   ┌────────────────────────────────┐
│   BACKEND (Render)              │   │   SUPABASE AUTH                │
│   Python + FastAPI              │◄──┤   Issues JWT access tokens     │
│   Modular Monolith (/api/v1)    │   │   (Verified by FastAPI)        │
│   ┌───────────────────────────┐ │   └────────────────────────────────┘
│   │ API Layer (Routers)       │ │
│   │ Auth & RBAC Dependencies  │ │
│   │ Service Layer (Logic)     │ │   ┌────────────────────────────────┐
│   │ OpenCV / Hash Utilities   │─┼──►│   SUPABASE STORAGE             │
│   │ Repository Layer (DB)     │ │   │   Private & Public-Safe Buckets│
│   │ Error Handling & Logging  │ │   │   Signed URLs for evidence     │
│   └─────────────┬─────────────┘ │   └────────────────────────────────┘
└─────────────────┼───────────────┘
                  │ Parameterized SQL / ORM (TLS)
                  ▼
┌──────────────────────────────────────────────────────────────────────┐
│                     SUPABASE POSTGRESQL DATABASE                     │
│  Relational Schema (24 core entities + join tables)                  │
│  PostGIS evaluated on Day 3 (indexed lat/lng + Haversine fallback)   │
│  Row Level Security (RLS) defense-in-depth                           │
└──────────────────────────────────────────────────────────────────────┘
```

---

## 3. Approved Technology Stack

| Layer | Technology | Role & Justification |
| :--- | :--- | :--- |
| **Frontend Framework** | React + TypeScript | Industry-standard component UI with static typing to catch bugs early. |
| **Build Tool** | Vite | Fast dev server and clean production bundle. |
| **Styling** | Tailwind CSS | Utility-first CSS for a consistent, responsive, accessible design system. |
| **Charts** | Recharts | Lightweight React charting library for stats, workload, and hotspot charts. |
| **Maps** | Leaflet + OpenStreetMap | Free, open-source interactive maps with no paid API key needed. |
| **Backend Framework** | Python + FastAPI | Fast, clean, type-safe REST APIs with automatic OpenAPI/Swagger docs (`/docs`). |
| **Database** | PostgreSQL (Supabase) | Mature relational database with strong integrity, indexing, and optional PostGIS. |
| **Geospatial Strategy** | PostGIS (to verify on Day 3) | Evaluated before use; fallback uses indexed `latitude`/`longitude` + Haversine distance formula. |
| **Authentication** | Supabase Auth | Managed email/password auth issuing signed JWTs; roles/scopes live in our DB. |
| **File Storage** | Supabase Storage | Managed object storage with bucket policies and expiring signed URLs. |
| **Image Processing** | Python + OpenCV (`opencv-python-headless`) | Image decoding check, dimensions, blur/brightness checks, basic comparison signals. |
| **Backend Testing** | Pytest | Unit, service, RBAC, and API integration tests. |
| **Frontend E2E Testing** | Playwright | Automated browser verification of core citizen/gov/public journeys. |
| **Deployment** | Vercel (FE) + Render (BE) + Supabase (DB/Auth/Storage) | Clean, beginner-friendly free-tier-capable deployment pipeline. |

*Any deviation from this stack must be justified and recorded in `DECISION_LOG.md` before implementation.*

---

## 4. Planned Repository Structure (Day 2 Target)

```text
JanaSetu/
├── docs/                          # Project docs (or kept at root + linked; decision on Day 2)
│   └── (9 foundation .md files preserved intact)
├── frontend/
│   ├── public/
│   └── src/
│       ├── assets/                # Brand marks, static visuals (no official gov seals)
│       ├── components/            # Reusable UI primitives (Button, Card, Badge, Modal, Table)
│       ├── layouts/               # PublicLayout, CitizenLayout, GovOpsLayout, AdminLayout
│       ├── pages/                 # Route-level pages (Landing, PublicMap, Login, Dashboards...)
│       ├── features/              # Feature slices (issues, routing, verification, analytics...)
│       ├── hooks/                 # Custom React hooks (useAuth, useIssues, useLanguage...)
│       ├── services/              # Typed API client & Supabase Auth helper
│       ├── types/                 # Shared TypeScript interfaces matching backend schemas
│       ├── utils/                 # Formatting, validation helpers, demo labels
│       └── styles/                # Tailwind entry & JanaSetu design tokens
├── backend/
│   ├── app/
│   │   ├── main.py                # FastAPI app factory, CORS, exception handlers, router mount
│   │   ├── api/
│   │   │   └── v1/                # Versioned routers (health, auth, issues, gov, verification...)
│   │   ├── core/                  # Config (env vars), security (JWT/RBAC), logging, errors
│   │   ├── models/                # SQLAlchemy ORM models mapping DB tables
│   │   ├── schemas/               # Pydantic request/response DTOs (Public/Citizen/Official views)
│   │   ├── services/              # Business logic (routing, duplicates, priority, verification)
│   │   ├── repositories/          # Database query encapsulation
│   │   └── utils/                 # SHA-256 hashing, Haversine distance, OpenCV helpers, EXIF reader
│   ├── tests/                     # Pytest suite (unit, api, security/rbac)
│   ├── requirements.txt
│   └── .env.example
├── .gitignore
└── README.md
```

---

## 5. Backend Layered Request Flow

Every API request follows a predictable 4-layer path:

1. **API Router (`api/v1/`)**: Parses HTTP request, validates input via Pydantic schema, checks auth & required RBAC permission via FastAPI `Depends(...)`.
2. **Service Layer (`services/`)**: Executes business rules (e.g., jurisdiction routing, duplicate scoring, allowed status transitions, separation-of-duties verification checks).
3. **Repository Layer (`repositories/`)**: Runs clean, parameterized database queries via SQLAlchemy / database session.
4. **Database (`PostgreSQL`)**: Enforces constraints (PK, FK, UNIQUE, CHECK, NOT NULL) and stores persistent state.

**Why separate these layers?** It prevents messy route files, makes business rules easy to test with Pytest, and avoids mixing SQL directly inside HTTP handlers.

---

## 6. REST API Design Conventions

- **Base Prefix:** `/api/v1`
- **Resource Naming:** Plural nouns, lowercase, hyphenated where multi-word (e.g., `/api/v1/civic-issues`).
- **Standard Verbs:** `GET` (read), `POST` (create/action), `PATCH` (partial update), `DELETE` (restricted soft-delete/deactivate).
- **Pagination:** `?limit=20&offset=0` returning `{ items: [...], total: N, limit: 20, offset: 0 }`.
- **Standard Error Envelope:**
  ```json
  {
    "error": {
      "code": "INVALID_STATUS_TRANSITION",
      "message": "Issue cannot move directly from 'submitted' to 'resolved'.",
      "details": null
    }
  }
  ```

### Planned API Route Groups (Preview)
| Group | Prefix | Access | Purpose |
| :--- | :--- | :--- | :--- |
| Health | `/api/v1/health` | Public | Server & DB readiness check (Day 2) |
| Auth / Profile | `/api/v1/auth`, `/api/v1/me` | Authenticated | Profile fetch/update, active role & scopes |
| Taxonomy / Config | `/api/v1/categories`, `/api/v1/regions`, `/api/v1/departments` | Public read / Admin write | Master administrative data |
| Citizen Issues | `/api/v1/issues` | Citizen / Authorised | Create, upload attachment, track, comment, feedback, dispute |
| Intelligent Routing | `/api/v1/routing` | Service / Supervisor | Jurisdiction rule lookup, duplicate candidate check, priority breakdown |
| Government Ops | `/api/v1/gov/issues` | Dept Operator / Supervisor / Admins | Department queue, assignment, reassignment, progress updates |
| Verification | `/api/v1/verifications` | Supervisor / Admins | Submit resolution evidence, OpenCV signals, human approve/reject, reopen |
| Public Transparency | `/api/v1/public` | Public | Anonymised stats, rounded map points, department summaries, public projects |
| Intelligence | `/api/v1/analytics` | Supervisor / Admins | Recurring issues, hotspots, preventive recommendations, department metrics |
| Notifications | `/api/v1/notifications` | Authenticated | List & mark-read user notifications |
| Audit | `/api/v1/audit-logs` | Scoped Supervisors / Admins | Read-only timestamped action history |

---

## 7. Authentication, Authorization & Security Architecture

### 7.1 Authentication Flow (Supabase Auth + FastAPI)
1. User signs in on the React frontend via Supabase Auth (using public `SUPABASE_ANON_KEY`).
2. Supabase returns a signed JWT access token.
3. Frontend sends `Authorization: Bearer <jwt>` to FastAPI on every protected API call.
4. FastAPI validates the JWT signature, expiry, and issuer (`SUPABASE_JWT_SECRET` or JWKS), extracts `sub` (auth user UUID), and loads the user's profile, **active roles**, and **region/department scopes** from PostgreSQL.
5. Frontend UI hides/shows menus for usability only; **the backend makes every real allow/deny decision**.

### 7.2 Defense-in-Depth Layers
- **Input validation:** Strict Pydantic schemas reject unexpected fields, invalid coordinates, or oversized strings.
- **CORS allowlist:** Only configured frontend origins (local dev + deployed Vercel URL) are permitted.
- **File upload pipeline:** Extension allowlist + MIME check + OpenCV/magic-byte decode check + 5 MB cap + random UUID storage path + SHA-256 hash.
- **Private storage + signed URLs:** Citizen attachments and resolution evidence sit in a private Supabase bucket; authorised API endpoints generate short-lived signed URLs.
- **Environment separation:** `.env` files stay local/in host secrets; never committed to Git.
- **Rate limiting:** Lightweight request throttling on public endpoints, auth-adjacent actions, and issue submission.
- **Error masking:** Detailed tracebacks logged server-side; generic safe error messages sent to clients.
- **Audit logging:** Critical mutations write a row to `audit_logs` (who, what, entity, old/new summary, timestamp, request ID). Clearly documented as **standard relational audit logging** (not blockchain).

---

## 8. Intelligent Issue Management Architecture (Module B)

Designed to be **explainable and deterministic** for the prototype (no black-box AI claims):

1. **Jurisdiction Routing Engine (`routing_service.py`):**
   - Inputs: `category_id`, `region_id` (ward/zone), `local_body_id`, optional `road_or_asset_class` (e.g., `local_road`, `state_highway`, `national_highway`).
   - Queries `department_jurisdictions` ordered by specificity (`match_priority DESC`).
   - Returns `{ department_id, rule_id, explanation }` or falls back to the District Triage queue with a `"manual_review_required"` flag.

2. **Duplicate & Related Issue Detector (`duplicate_service.py`):**
   - Filters open/recent issues (e.g., last 30 days) in the same `category_id` within a configurable radius (default 150 m) using PostGIS or Haversine distance.
   - Scores text similarity on `title + description` (token overlap / TF-IDF cosine similarity in Python — zero heavy ML dependencies needed).
   - Flags candidates above a threshold for **human confirmation** (never silently deletes a citizen report).

3. **Priority Scoring Engine (`priority_service.py`):**
   - Weighted transparent formula combining: base category severity + safety/disruption flag + number of linked duplicate reports + issue age.
   - Stores both `priority_level` (`low`/`medium`/`high`/`critical`) and `priority_score_breakdown` (JSON) so officials can understand and override with a reason.

---

## 9. Evidence Processing & Verification Pipeline (Module D)

```text
Upload Image → Validate MIME/Size/Decode → Compute SHA-256 Hash
            → Read Safe Metadata (dimensions, optional EXIF)
            → Check Hash Reuse (same file reused?)
            → Store in Private Supabase Storage Bucket
            → [For After-Repair Photo] Run OpenCV Advisory Checks:
                • Blur/sharpness estimate (Laplacian variance)
                • Brightness/exposure check (mean luminance)
                • Resolution & aspect sanity
                • Simple before/after visual difference signal
            → Surface Advisory Signals + Side-by-Side Viewer
            → Human Supervisor Review (cannot self-verify own upload)
            → Optional Citizen Confirmation / Community Feedback / Dispute
```

**Critical Guarantee:** Automated OpenCV checks are **advisory review helpers**, never standalone proof that a physical repair occurred.

---

## 10. Public Data Privacy Pipeline (Module F)

When serving `/api/v1/public/*`:
- Strip all PII (`email`, `phone`, `full_name`, `auth_user_id`, exact home address).
- Strip internal notes (`is_internal = true`).
- Round map coordinates (default 3 decimal places ≈ 110 m grid) or aggregate by ward/zone centroid.
- Filter strictly to `is_public = true` records.
- Attach `{ "data_notice": "Simulated demonstration data — Coimbatore pilot" }` metadata to transparency responses.

---

## 11. Design System Architecture (Frontend Identity)

JanaSetu uses a cohesive civic-technology identity inspired by trustworthy public-service systems without copying any real government emblem or seal:

- **Brand Mark:** Clean geometric "bridge / arch" icon paired with **JANASETU** / **जनसेतु**.
- **Proposed Colour Direction (finalised as Tailwind tokens on Day 2):**
  - Primary Authority Navy / Deep Slate Indigo (trust, clarity, high contrast)
  - Accent Warm Saffron / Amber (Indian civic warmth, used sparingly for highlights & key CTAs)
  - Secondary Civic Teal / Deep Green (verified resolution, positive progress)
  - Neutral Warm Off-White / Slate Grays (clean reading surfaces, accessible contrast)
  - Semantic Status Colours (submitted, in progress, pending verification, disputed, critical) paired with **text labels + icons** (never colour alone for accessibility).
- **Typography:** Clean sans-serif pairing (e.g., `Inter` / `Plus Jakarta Sans` + `Noto Sans Devanagari` for जनसेतु + `Noto Sans Tamil` readiness).
- **Demo Notice Banner:** Subtle, persistent strip or badge clearly marking the prototype environment and simulated data.

---

## 12. Deployment Architecture (Target: Day 15)

| Component | Platform | Notes |
| :--- | :--- | :--- |
| Frontend static SPA | **Vercel** | Auto-builds `frontend/` via Vite; sets `VITE_API_BASE_URL`, `VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY`. |
| Backend FastAPI service | **Render** | Runs `uvicorn app.main:app`; holds `DATABASE_URL`, `SUPABASE_URL`, `SUPABASE_JWT_SECRET`, `SUPABASE_SERVICE_ROLE_KEY`, `CORS_ORIGINS`. |
| Database / Auth / Storage | **Supabase** | Managed PostgreSQL + Auth + Storage buckets + backups. |

### Environment Variables Inventory (Placeholders Only)
- **Frontend (`frontend/.env.example`):** `VITE_API_BASE_URL`, `VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY`, `VITE_APP_ENV`, `VITE_DEMO_MODE`
- **Backend (`backend/.env.example`):** `APP_ENV`, `DATABASE_URL`, `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_JWT_SECRET`, `CORS_ORIGINS`, `STORAGE_BUCKET_PRIVATE`, `STORAGE_BUCKET_PUBLIC`, `MAX_UPLOAD_MB`

---

## 13. Non-Functional & Expansion Considerations

- **PostGIS Readiness:** Evaluated on Day 3 (`SELECT PostGIS_Version();`). If unavailable or inconvenient on a given setup, our repository interface hides whether distance is computed by PostGIS `ST_DWithin` or SQL/Python Haversine.
- **Notifications Adapter Pattern:** `notification_service.py` writes in-app DB notifications now and defines a clean hook where email/SMS providers can plug in later.
- **i18n Readiness:** Frontend labels are organised in translation dictionaries (`en.json`, `ta.json` starter) so switching languages never requires rewriting components.
