# JanaSetu (जनसेतु)
## Unified Citizen–Government Intelligence and Collaboration Platform

**People's Voice. Verified Action. Better Governance.**

JanaSetu is a civic technology platform designed to strengthen communication between citizens and government departments through structured civic issue reporting, intelligent jurisdiction-based routing, transparent issue tracking, evidence-based verification, predictive civic intelligence, and AI-assisted decision support.

The platform brings citizen services, government operations, public transparency, and AI-powered capabilities together in one integrated system.

> **Project Vision:** To transform traditional civic issue reporting into a transparent, accountable, intelligent, and citizen-centred digital governance ecosystem.

> **Important Prototype Disclaimer:** JanaSetu is an independent academic and portfolio civic-technology prototype focused on Coimbatore, Tamil Nadu, India. It is not officially approved by, affiliated with, endorsed by, or integrated with any real government authority. All departments, accounts, civic issues, assets, projects, and metrics are simulated demonstration data. Do not use JanaSetu for real emergencies.

---

# 1. Project Overview

Civic problems such as damaged roads, waste accumulation, drainage issues, streetlight failures, and public infrastructure concerns require effective coordination between citizens and administrative authorities.

Traditional reporting methods can create difficulties involving incorrect department routing, limited tracking, delayed responses, insufficient verification, and a lack of public transparency.

JanaSetu addresses these challenges through a unified digital platform that connects citizens, government operators, supervisors, administrators, and public transparency services.

The platform integrates:

- Citizen-facing civic issue reporting and tracking.
- Automated jurisdiction-aware issue routing.
- Government workflow and administrative operations.
- Evidence-based resolution and independent verification.
- Public transparency and community feedback.
- Civic analytics and recurring issue intelligence.
- Four AI-powered modules for assistance, complaint analysis, visual detection, and predictive intelligence.
- A unified government-facing AI dashboard.
- Bilingual English and Tamil interface support.

# 2. Problem Statement

Existing civic issue reporting processes often face several operational challenges:

1. Citizens may not know which department is responsible for a reported issue.
2. Reports can be routed to incorrect administrative authorities.
3. Citizens may have limited visibility into the progress of their complaints.
4. Issue closures may lack independent evidence-based verification.
5. Repeated infrastructure problems may not be identified early.
6. Public transparency systems may expose unnecessary personal information.
7. Administrative teams may lack consolidated intelligence for planning and decision-making.

**JanaSetu proposes an integrated solution that connects reporting, routing, resolution, verification, analytics, and intelligent decision support within a single platform.**

# 3. Project Objectives

- Develop a centralized digital platform for structured civic issue reporting.
- Provide interactive map-based location selection and private evidence uploads.
- Implement automated jurisdiction-based routing across simulated local, state, and central authorities.
- Establish role-based access control for different government administrative levels.
- Maintain accountability through independent verification and audit trails.
- Provide citizens with real-time-style status tracking and communication features.
- Identify recurring civic issues and potential infrastructure hotspots.
- Introduce AI-assisted complaint understanding and visual issue analysis.
- Provide advisory predictive intelligence using historical civic data.
- Deliver public transparency without exposing private citizen information.
- Support English and Tamil localization.
- Build a modular, maintainable, testable, and scalable application architecture.

# 4. Proposed Solution

JanaSetu follows a **four-layer modular monolithic architecture**:

`API Layer → Service Layer → Repository Layer → Database Model Layer`

The application uses FastAPI for backend services, React and TypeScript for the frontend, and Supabase/PostgreSQL for authentication, database, and private evidence storage.

It combines deterministic business logic, secure administrative workflows, AI-assisted analysis, and human decision-making.

## 4.1 Proposed System Architecture

```mermaid
flowchart TB
    A["JanaSetu Platform"] --> B["Frontend Layer"]
    A --> C["Backend Layer"]
    A --> D["Data and Storage Layer"]
    
    B --> B1["Citizen Portal"]
    B --> B2["Government Portal"]
    B --> B3["Administrator Portal"]
    B --> B4["Public Transparency Portal"]
    B --> B5["Unified AI Dashboard"]
    
    C --> C1["FastAPI REST API"]
    C1 --> C2["Authentication and RBAC"]
    C1 --> C3["Issue Management Services"]
    C1 --> C4["Jurisdiction Routing"]
    C1 --> C5["Verification and Disputes"]
    C1 --> C6["Analytics and Intelligence"]
    C1 --> C7["AI Services"]
    
    C7 --> C71["AI Civic Assistant"]
    C7 --> C72["AI Complaint Analyzer"]
    C7 --> C73["AI Visual Analyzer"]
    C7 --> C74["AI Civic Prediction"]
    
    D --> D1["PostgreSQL Database"]
    D --> D2["Supabase Authentication"]
    D --> D3["Private Evidence Storage"]
    
    C2 --> D2
    C3 --> D1
    C4 --> D1
    C5 --> D1
    C6 --> D1
    C7 --> D1
    C3 --> D3
```

## 4.2 Proposed System Workflow

```mermaid
flowchart TD
    A["Citizen Opens JanaSetu"] --> B["Register / Login"]
    B --> C["Report Civic Issue"]
    C --> D["Select Category and Location"]
    D --> E["Upload Supporting Evidence"]
    E --> F["AI-Assisted Complaint Analysis (Optional)"]
    F --> G["Validate and Submit Report"]
    G --> H["Generate Reference Number"]
    H --> I["Determine Jurisdiction"]
    I --> J["Route to Responsible Department"]
    J --> K["Government Operator Reviews Issue"]
    K --> L["Assign and Process Issue"]
    L --> M["Upload Resolution Evidence"]
    M --> N["Independent Verification"]
    N --> O{"Verification Result"}
    O -->|"Approved"| P["Issue Resolved / Closed"]
    O -->|"Rejected or Disputed"| Q["Reopen / Review Workflow"]
    Q --> K
    P --> R["Citizen Feedback and Public Transparency"]
    R --> S["Analytics and Civic Intelligence"]
```

# 5. User Roles and Functional Modules

JanaSetu provides different interfaces and permissions based on user responsibilities.

## 5.1 User Role Architecture

```mermaid
flowchart TD
    A["JanaSetu Users"] --> B["Public Visitor"]
    A --> C["Citizen"]
    A --> D["Government Users"]
    A --> E["Platform Administrator"]
    
    D --> D1["Department Operator"]
    D --> D2["Department Supervisor"]
    D --> D3["District Administrator"]
    D --> D4["State Administrator"]
    D --> D5["Central Administrator"]
    
    B --> B1["Public Transparency"]
    C --> C1["Report Issues"]
    C --> C2["Track Complaints"]
    C --> C3["Provide Feedback"]
    
    D1 --> D1A["Process Assigned Issues"]
    D2 --> D2A["Manage Assignments and Verification"]
    D3 --> D3A["District-Level Operations"]
    D4 --> D4A["State-Level Operations"]
    D5 --> D5A["Central-Level Operations"]
    
    E --> E1["Technical Governance"]
    E --> E2["Scoped Audit and Administration"]
```

## 5.2 Citizen Portal

Routes: `/citizen`, `/citizen/report`, `/citizen/issues/:id`

- Supabase authentication for login and registration, with a development-only simulated demo login panel.
- Interactive Coimbatore Leaflet map with GPS selection and manual coordinate fallback.
- Category and region selection using database-backed taxonomy.
- Verified Tamil labels through `name_ta` when Tamil is active.
- Private JPEG, PNG, and WebP evidence uploads with a 5 MB limit.
- Pillow byte-decoding validation and SHA-256 fingerprinting.
- Unique civic reference numbers in the format `JS-CBE-YYYY-NNNNNN`.
- Dashboard KPI cards and paginated personal reports.
- Chronological issue status timeline.
- Short-lived signed evidence URLs.
- Public two-way messaging with government staff.
- Reporter feedback and dispute-raising functionality.

## 5.3 Government Operations Portal

Routes: `/gov`, `/gov/queue`, `/gov/issues/:id`, `/gov/disputes`, `/gov/analytics`

- Department-based and descendant-region queue scoping.
- Supervisor assignment and reassignment.
- Controlled issue state-machine transitions.
- Duplicate and related issue review.
- Priority override with preserved JSON metadata.
- Public replies and permission-protected internal staff notes.
- Resolution evidence submission.
- OpenCV-based advisory image quality checks.
- Independent human verification.
- Self-verification prevention.
- Scoped dispute investigation and review.
- Administrative performance analytics.

## 5.4 Administrator Capabilities

Route: `/admin`

- Read-only scoped audit log viewer.
- Recursive metadata redaction.
- Jurisdiction routing rules inspection.
- Platform administrator-only technical governance redaction.
- Protection of exact addresses, private coordinates, descriptions, and private evidence photos.

## 5.5 Civic Intelligence and Predictive Analytics

Routes: `/gov/intelligence`, `/gov/ai`

- Department-scoped operational performance metrics.
- Resolution rates and monthly, status, category, and region breakdowns.
- Deterministic 60-day recurring issue detection.
- Asset-linked and approximate 110-metre grid-based issue grouping.
- Rule-based preventive maintenance recommendations.
- Observed civic hotspot analysis.
- Infrastructure asset registry.
- Public and recurring issue counts.
- Responsive Recharts visualizations.
- Advisory predictive intelligence through Module 18.

## 5.6 Public Transparency and Community Feedback

Routes: `/transparency`, `/transparency/map`, `/transparency/issues`, `/transparency/issues/:id`, `/transparency/projects`

- Publicly accessible issue information.
- Zero-PII public endpoints.
- Approximate map coordinates using rounded public latitude and longitude.
- Community feedback for eligible resolved and closed issues.
- Protection against feedback on one's own issue.
- Source-attributed simulated public projects directory.

## 5.7 Notifications and Multilingual Support

Route: `/notifications`

- Owner-scoped in-app notifications.
- Eight atomic workflow notification triggers.
- Global notification bell with unread count.
- Citizen dashboard notification integration.
- English and Tamil dictionary-based localization.
- Visitor language preference persistence.
- Authenticated user preference synchronization through the profile API.

# 6. AI-Powered Modules (Modules 15–18)

JanaSetu introduces four integrated AI-powered capabilities designed to assist citizens and government administrators.

These modules extend the platform beyond conventional complaint management by introducing conversational assistance, intelligent complaint understanding, visual civic issue analysis, and historical-data-based predictive intelligence.

## 6.1 AI Module Architecture

```mermaid
flowchart TB
    A["JanaSetu AI Intelligence Layer"] --> B["Module 15"]
    A --> C["Module 16"]
    A --> D["Module 17"]
    A --> E["Module 18"]
    
    B --> B1["AI Smart Civic Assistant"]
    B1 --> B2["Bilingual Advisory Chat"]
    B1 --> B3["Knowledge Base Fallback"]
    
    C --> C1["AI Complaint Analysis"]
    C1 --> C2["Category and Priority Suggestions"]
    C1 --> C3["Routing Preview"]
    
    D --> D1["AI Visual Issue Detection"]
    D1 --> D2["Image Quality Analysis"]
    D1 --> D3["Visual Advisory Results"]
    
    E --> E1["AI Civic Prediction"]
    E1 --> E2["Historical Trend Analysis"]
    E1 --> E3["Hotspot and Risk Scoring"]
    E1 --> E4["Preventive Priorities"]
    
    B2 --> F["Human Review and Decision-Making"]
    C2 --> F
    D3 --> F
    E4 --> F
```

### Module 15 — AI Smart Civic Assistant

Endpoint: `POST /api/v1/ai/assistant/chat`

Frontend: Global `CivicAssistantWidget`

- Bilingual conversational assistance in English and Tamil.
- Stateless advisory chat functionality.
- Globally accessible assistant widget through `openCivicAssistant()`.
- Authenticated API access.
- Bounded conversation history with a maximum of 6 turns and 1,000 characters per message.
- Per-user rate limiting under the `assistant` scope.
- Verified knowledge-base fallback when the external AI provider is unavailable.
- Does not independently submit or modify civic complaints.

### Module 16 — AI Complaint Analysis

Endpoint: `POST /api/v1/ai/complaints/analyze`

Frontend: `ComplaintAnalyzerPanel` inside `/citizen/report`

- Analyzes draft complaint descriptions.
- Suggests relevant civic issue categories.
- Identifies possible infrastructure asset classes.
- Provides safety-related advisory flags.
- Suggests priority using the existing priority v2 logic.
- Generates a jurisdiction routing preview.
- Identifies missing complaint information.
- Provides privacy-safe duplicate warnings.
- Citizens must explicitly review and apply suggestions.
- Complaints are never automatically submitted.
- Private address text and exact GPS coordinates are not sent to Gemini.

### Module 17 — AI Visual Civic Issue Detection

Endpoint: `POST /api/v1/ai/visual/analyze`

Frontend: `VisualAnalyzerPanel` inside `/citizen/report`

- Analyzes uploaded civic photographs.
- Supports JPEG, PNG, and WebP images up to 5 MB.
- Uses bounded multipart stream reading.
- Removes EXIF/GPS metadata in memory.
- Performs OpenCV-based image quality checks.
- Provides advisory visual analysis results.
- Uses offline quality-only fallback when Gemini is unavailable.
- Guarantees upload file closure.
- Performs zero disk writes, zero storage uploads, and zero database writes during analysis.

### Module 18 — AI Civic Prediction and Hotspot Intelligence

Endpoints:

- `GET /api/v1/gov/intelligence/predictions/overview`
- `POST /api/v1/gov/intelligence/predictions/explain`

Frontend: `CivicPredictionSection`

- Analyzes historical weekly civic issue trends.
- Generates conservative short-horizon issue volume projection bands.
- Withholds projections when historical data is insufficient.
- Produces explainable 0–100 heuristic risk scores.
- Identifies potential civic hotspots, category risks, and asset-related risks.
- Provides read-only preventive maintenance priorities.
- Supports optional English and Tamil AI-generated explanatory summaries.
- Uses anonymized aggregate information for AI narratives.
- Applies independent `civic_prediction` rate limiting to the explanation endpoint.
- Maintains permission-based access to scoped intelligence data.

### Unified AI Dashboard — Government AI Hub

Route: `/gov/ai`

Frontend: `GovAIDashboardPage.tsx`

The Unified AI Dashboard brings all four AI capabilities together through one government-facing interface.

Key capabilities:

- Centralized access to JanaSetu's AI functionality.
- Honest backend API reachability through `/api/v1/health`.
- Launch access to the global Module 15 assistant.
- Clear documentation of Modules 16 and 17 as citizen-intake-only capabilities.
- Permission-controlled Module 18 predictive intelligence.
- Access for all six government roles through `GovPortalNav`.
- Permission-required notice for users without `analytics:view_scoped`.
- No unnecessary prediction API calls for unauthorized users.
- Does not incorrectly interpret backend health as proof of live Gemini availability.

> **AI Integration Transparency:** All four AI modules share `llm_provider.py` and use the backend-only `GEMINI_API_KEY`. When `GEMINI_API_KEY` is unset or `AI_ENABLED=false`, the application uses deterministic fallbacks such as `knowledge_base_fallback` and `rule_based_fallback`. Live external Gemini API execution has not been tested locally because no key is configured in the local development environment.

# 7. Data Flow Diagram

The following diagram illustrates how information moves through the JanaSetu platform, from citizen reporting to government processing, verification, and public transparency.

## 7.1 Level 0 — Context Data Flow Diagram

```mermaid
flowchart LR
    C["Citizen"] -->|"Issue details, location, evidence"| J(("JanaSetu Platform"))
    J -->|"Reference number, status, updates"| C
    
    J -->|"Assigned civic issues"| G["Government Departments"]
    G -->|"Assignments, actions, verification results"| J
    
    J -->|"Public-safe civic information"| P["Public Visitors"]
    P -->|"Community feedback"| J
    
    J -->|"Scoped metrics and intelligence"| A["Administrators"]
    A -->|"Administrative governance"| J
```

## 7.2 Level 1 — Detailed Data Flow Diagram

```mermaid
flowchart TD
    C["Citizen"] --> P1["1. Authentication and User Management"]
    P1 --> P2["2. Civic Issue Submission"]
    P2 --> P3["3. Validation and Duplicate Detection"]
    P3 --> P4["4. Jurisdiction and Department Routing"]
    
    P2 <--> DB1[("User and Issue Database")]
    P3 <--> DB1
    P4 <--> DB1
    
    P4 --> G["Government Operator"]
    G --> P5["5. Issue Assignment and Processing"]
    P5 --> P6["6. Evidence Submission"]
    P6 <--> S[("Private Evidence Storage")]
    
    P6 --> P7["7. Independent Verification"]
    P7 --> P8["8. Resolution and Dispute Management"]
    P8 <--> DB1
    
    P8 --> P9["9. Notifications and Citizen Updates"]
    P9 --> C
    
    DB1 --> P10["10. Analytics and Civic Intelligence"]
    P10 --> P11["11. AI Predictive Intelligence"]
    P11 --> A["Government AI Dashboard"]
    
    DB1 --> P12["12. Public Data Filtering"]
    P12 --> PUB["Public Transparency Portal"]
```

# 8. Entity Relationship Diagram (ER Diagram)

The following conceptual ER diagram represents the major data relationships used by JanaSetu. It is a high-level representation of the platform's database design rather than a complete listing of every column and constraint.

```mermaid
erDiagram
    USERS ||--o{ ISSUES : reports
    USERS ||--o{ NOTIFICATIONS : receives
    USERS ||--o{ AUDIT_LOGS : performs
    USERS ||--o{ ISSUE_ASSIGNMENTS : assigned
    USERS ||--o{ COMMUNITY_FEEDBACK : submits
    USERS ||--o{ DISPUTES : raises
    
    DEPARTMENTS ||--o{ ISSUE_ASSIGNMENTS : manages
    DEPARTMENTS ||--o{ ISSUES : responsible_for
    REGIONS ||--o{ ISSUES : contains
    REGIONS ||--o{ DEPARTMENTS : scopes
    
    ISSUES ||--o{ ISSUE_EVIDENCE : contains
    ISSUES ||--o{ ISSUE_MESSAGES : has
    ISSUES ||--o{ ISSUE_STATUS_HISTORY : records
    ISSUES ||--o{ DISPUTES : may_have
    ISSUES ||--o{ COMMUNITY_FEEDBACK : receives
    
    USERS {
        uuid id PK
        string email
        string role
        string preferred_language
    }
    
    ISSUES {
        uuid id PK
        uuid reporter_id FK
        uuid department_id FK
        uuid region_id FK
        string reference_code
        string category
        string status
        string priority
        float public_lat
        float public_lng
    }
    
    DEPARTMENTS {
        uuid id PK
        string name
        string jurisdiction_level
    }
    
    REGIONS {
        uuid id PK
        string name
        string region_type
    }
    
    ISSUE_ASSIGNMENTS {
        uuid id PK
        uuid issue_id FK
        uuid department_id FK
        uuid assigned_user_id FK
    }
    
    ISSUE_EVIDENCE {
        uuid id PK
        uuid issue_id FK
        string storage_path
        string sha256_hash
    }
    
    ISSUE_MESSAGES {
        uuid id PK
        uuid issue_id FK
        uuid sender_id FK
        boolean is_internal
    }
    
    ISSUE_STATUS_HISTORY {
        uuid id PK
        uuid issue_id FK
        string previous_status
        string new_status
    }
    
    DISPUTES {
        uuid id PK
        uuid issue_id FK
        uuid reporter_id FK
        string review_status
    }
    
    COMMUNITY_FEEDBACK {
        uuid id PK
        uuid issue_id FK
        uuid user_id FK
    }
    
    NOTIFICATIONS {
        uuid id PK
        uuid user_id FK
        string event_type
        boolean is_read
    }
    
    AUDIT_LOGS {
        uuid id PK
        uuid actor_id FK
        string action
        string resource_type
    }
```

# 9. Security Mechanisms

Security, privacy, and administrative accountability are core components of JanaSetu.

- **ES256/JWKS JWT Verification:** Uses `PyJWKClient`, strict algorithm routing, issuer/audience/subject/role checks, and gated legacy HS256 compatibility.
- **Database-Backed RBAC:** Supports eight canonical roles: `public_visitor`, `citizen`, `dept_operator`, `dept_supervisor`, `district_admin`, `state_admin`, `central_admin`, and `platform_admin`.
- **Fail-Closed Access Scoping:** Enforces ownership, department, and region restrictions.
- **Resource Protection:** Uses `404` anti-enumeration responses for non-owned resources and `403` for prohibited cross-role or scope access.
- **Production Fail-Fast Guards:** Disables demo authentication and public API documentation in production, requires HTTPS Supabase configuration, and refuses missing, empty, or SQLite production database URLs.
- **Private Evidence Storage:** Uses a private Supabase Storage bucket, random UUID object paths, SHA-256 hashing, and short-lived signed URLs.
- **Image Privacy:** Performs in-memory EXIF/GPS metadata stripping during Module 17 analysis.
- **AI Safety:** Applies independent per-user rate-limiting scopes, input sanitization, secret scrubbing, and anonymized aggregate prompts.
- **CORS Protection:** Uses explicit allowed origins rather than a wildcard.
- **Audit Privacy:** Applies recursive metadata redaction to sensitive audit information.
- **Accessible Interface:** Includes WCAG AA accent button contrast of 5.48:1.

# 10. Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | React 18.3.1, TypeScript 5.9.3, Vite 6.4.6, Tailwind CSS 3.4.17, React Router 6.28.0 |
| UI and Visualization | Lucide React, Leaflet 1.9.4, Recharts 3.11.3 |
| Backend | Python 3.12.10, FastAPI, Uvicorn, Pydantic v2 |
| Database Access | SQLAlchemy 2.0, psycopg2-binary |
| Authentication and Security | Supabase Auth, PyJWT with cryptographic support, httpx |
| Image Processing | Pillow, OpenCV Headless |
| Database and Storage | PostgreSQL via Supabase, private Supabase Storage, portable SQLite development/test fallback |
| AI Integration | Shared LLM provider, Gemini integration, deterministic knowledge-base and rule-based fallbacks |
| Testing | Pytest, Playwright 1.66.1, Chromium, TypeScript typecheck |
| Deployment Targets | Vercel, Render, Supabase |

# 11. Project Folder Structure

```text
D:\JanaSetu
│
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   └── v1/
│   │   │       ├── auth
│   │   │       ├── taxonomy
│   │   │       ├── portals
│   │   │       ├── issues
│   │   │       ├── government
│   │   │       ├── admin
│   │   │       ├── intelligence
│   │   │       ├── prediction
│   │   │       ├── public
│   │   │       ├── notifications
│   │   │       ├── assistant
│   │   │       ├── complaint_analyzer
│   │   │       ├── visual_analyzer
│   │   │       └── health
│   │   │
│   │   ├── core/
│   │   ├── models/
│   │   ├── repositories/
│   │   ├── schemas/
│   │   ├── services/
│   │   │   ├── routing
│   │   │   ├── duplicate
│   │   │   ├── priority
│   │   │   ├── verification
│   │   │   ├── intelligence
│   │   │   ├── prediction
│   │   │   ├── notification
│   │   │   ├── storage
│   │   │   ├── llm_provider
│   │   │   ├── ai_safety
│   │   │   ├── ai_knowledge_base
│   │   │   ├── ai_assistant
│   │   │   ├── complaint_analyzer
│   │   │   └── visual_analyzer
│   │   │
│   │   ├── utils/
│   │   └── main.py
│   │
│   ├── database/
│   ├── tests/
│   ├── render.yaml
│   ├── requirements.txt
│   └── .env.example
│
├── frontend/
│   ├── e2e/
│   ├── src/
│   │   ├── components/
│   │   │   ├── CivicAssistantWidget
│   │   │   ├── ComplaintAnalyzerPanel
│   │   │   ├── VisualAnalyzerPanel
│   │   │   ├── CivicPredictionSection
│   │   │   ├── NotificationBell
│   │   │   ├── LanguageSwitcher
│   │   │   └── maps and reusable sections
│   │   │
│   │   ├── contexts/
│   │   ├── features/
│   │   ├── i18n/
│   │   ├── layouts/
│   │   ├── pages/
│   │   │   ├── Citizen
│   │   │   ├── Government
│   │   │   ├── Admin
│   │   │   ├── Public
│   │   │   ├── GovIntelligencePage
│   │   │   └── GovAIDashboardPage
│   │   │
│   │   ├── services/
│   │   ├── styles/
│   │   ├── types/
│   │   └── utils/
│   │
│   ├── playwright.config.ts
│   ├── vercel.json
│   ├── package.json
│   └── .env.example
│
├── docs/
│   ├── ARCHITECTURE.md
│   ├── API_DOCUMENTATION.md
│   ├── SECURITY.md
│   ├── DATABASE.md
│   ├── DEMO_SCRIPT.md
│   └── INTERVIEW_PREPARATION.md
│
├── .gitignore
├── README.md
└── Project foundation documentation
```

# 12. System Requirements

- Windows, macOS, or Linux.
- Python 3.12.x.
- Node.js 18+ and npm.
- Git.
- VS Code or another compatible development environment.
- Optional Supabase project with PostgreSQL, Auth, and private Storage for live integration.

# 13. Local Development Setup

## Backend — FastAPI

Open the first terminal:

```powershell
Set-Location D:\JanaSetu\backend

# First-time setup
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env

# Start the backend server
.\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000
```

Backend health check:

`http://127.0.0.1:8000/api/v1/health`

Development API documentation:

`http://127.0.0.1:8000/docs`

## Frontend — React and Vite

Open a second terminal:

```powershell
Set-Location D:\JanaSetu\frontend

# First-time setup
npm install
Copy-Item .env.example .env

# Start the frontend
npm run dev -- --port 5173
```

Application URL:

`http://localhost:5173`

# 14. Environment Variable Configuration

## Backend — `backend/.env`

Backend variables must remain server-side and must never be exposed in the frontend bundle.

- `APP_ENV`, `DEBUG`, `CORS_ORIGINS`
- `DATABASE_URL`
- `SUPABASE_URL`
- `SUPABASE_ANON_KEY`
- `SUPABASE_SERVICE_ROLE_KEY`
- `SUPABASE_JWT_AUDIENCE`
- `SUPABASE_JWKS_URL`
- `SUPABASE_JWKS_CACHE_TTL_SECONDS`
- `SUPABASE_JWKS_TIMEOUT_SECONDS`
- `SUPABASE_ALLOW_LEGACY_HS256`
- `SUPABASE_JWT_SECRET`
- `STORAGE_BUCKET_PRIVATE`
- `STORAGE_BUCKET_PUBLIC`
- `MAX_UPLOAD_MB`
- `DEMO_AUTH_ENABLED`
- `DEMO_JWT_SECRET`
- `DEMO_ADMIN_EMAIL`
- `DEMO_ADMIN_PASSWORD`
- `DEMO_ADMIN_TARGET_EMAIL`
- `AI_ENABLED`
- `AI_PROVIDER`
- `GEMINI_API_KEY`
- `AI_MODEL`
- `AI_REQUEST_TIMEOUT_SECONDS`
- `AI_MAX_OUTPUT_TOKENS`
- `AI_RATE_LIMIT_MAX_REQUESTS`
- `AI_RATE_LIMIT_WINDOW_SECONDS`

## Frontend — `frontend/.env`

- `VITE_APP_ENV`
- `VITE_API_BASE_URL`
- `VITE_DEMO_MODE`
- `VITE_SUPABASE_URL`
- `VITE_SUPABASE_ANON_KEY`

Never place `SUPABASE_SERVICE_ROLE_KEY`, database credentials, or private AI provider keys in frontend variables.

# 15. Testing and Quality Assurance

JanaSetu has undergone backend, frontend, API, security, and browser-based regression testing.

## Day 6 — Task 4 Final Regression Results

| Test Area | Result |
|---|---|
| Backend Pytest | 313 passed, 0 failed, 0 skipped |
| Backend Warnings | 2 warnings |
| Backend Test Files | 30 |
| Frontend Playwright | 41 passed, 0 failed, 0 skipped |
| Playwright Specifications | 11 |
| Frontend TypeScript Typecheck | Passed |
| Frontend Production Build | Passed |
| Production Build Note | Existing large-bundle warning |

## Testing Commands

### Backend Tests

```powershell
Set-Location D:\JanaSetu\backend
.\.venv\Scripts\pytest.exe -v
```

### Frontend Typecheck and Production Build

```powershell
Set-Location D:\JanaSetu\frontend
npm run typecheck
npm run build
```

### Playwright End-to-End Tests

```powershell
Set-Location D:\JanaSetu\frontend
npm run test:e2e
```

These results represent the completed Day 6 Task 4 regression run and should not be interpreted as a guarantee of production deployment readiness.

# 16. Deployment Architecture and Prerequisites

JanaSetu includes deployment configurations for a cloud-based frontend, backend, and database architecture.

```mermaid
flowchart TB
    U["End Users"] --> V["Vercel"]
    V --> F["React Frontend"]
    F --> R["Render"]
    R --> B["FastAPI Backend"]
    B --> S["Supabase"]
    S --> DB[("PostgreSQL")]
    S --> AUTH["Supabase Auth"]
    S --> ST["Private Evidence Storage"]
    
    B --> AI["Optional Gemini API"]
```

**Deployment targets:**

- Frontend: Vercel using `frontend/vercel.json`.
- Backend: Render using `backend/render.yaml`.
- Database and authentication: Supabase.
- Evidence storage: Private Supabase Storage.
- Optional AI provider: Gemini through the backend-only provider integration.

**Deployment status:** Deployment configurations and prerequisites are documented in the repository. Cloud provisioning and production deployment have not yet been confirmed as completed.

## Manual Deployment Prerequisites

1. Review the Git working tree and confirm sensitive environment files and local database files are excluded.
2. Push the approved project updates to the existing GitHub `main` branch.
3. Create the Render web service and configure its required environment variables.
4. Create the Vercel project using `frontend` as the root directory.
5. Configure production frontend variables and disable demo mode.
6. Update Supabase authentication site and redirect URLs to the deployed HTTPS frontend.
7. Configure Gemini only if live AI functionality is required.

# 17. Documentation Index

| Document | Description |
|---|---|
| `docs/ARCHITECTURE.md` | System architecture and Mermaid diagrams |
| `docs/API_DOCUMENTATION.md` | Implemented FastAPI endpoint reference |
| `docs/SECURITY.md` | Authentication, JWT, RBAC, storage privacy, and audit controls |
| `docs/DATABASE.md` | Database tables, relationships, constraints, RLS policies, and migrations |
| `docs/DEMO_SCRIPT.md` | Professional multi-role project demonstration script |
| `docs/INTERVIEW_PREPARATION.md` | Technical interview questions and implementation-based answers |

# 18. Current Limitations and Future Enhancements

JanaSetu has a substantial implemented feature set, while several enhancements remain appropriate for future development.

- **Live Gemini integration:** Modules 15–18 have been verified using mocked LLM responses and deterministic fallbacks. Live external Gemini execution remains untested locally because no API key is configured.
- **AI rate limiting:** Current in-memory rate limiter instances are not shared across multiple workers or replicas. Redis or edge-based rate limiting is recommended for multi-worker deployment.
- **Global HTTP rate limiting:** Additional rate limiting for non-AI endpoints is recommended before exposure to untrusted public traffic.
- **Dependency advisories:** The recorded Day 6 Task 2 `npm audit --omit=dev` result reported two React Router-related vulnerabilities: one high transitive and one moderate direct. The breaking v7 upgrade remains deferred.
- **Backend dependency audit:** `pip-audit` has not yet been run because it is not installed in the backend virtual environment.
- **Frontend bundle optimization:** The main Vite JavaScript bundle is approximately 1.52 MB (approximately 402 kB gzipped). Route-level code splitting is a future optimization.
- **Legacy HS256 compatibility:** The compatibility setting should be reviewed for production environments that exclusively issue ES256 JWKS tokens.
- **Sparse live database data:** Some predictive analytics may report `insufficient_data` when historical records are limited.
- **Tamil localization:** Core navigation and AI module namespaces have English/Tamil key parity. Some longer legacy government and administrator analytics content remains in English.
- **Future enhancements:** External email/SMS/push notifications, voice-assisted reporting, multi-district datasets, and formal DPDP Act 2023 retention workflows.

# 19. Project Accomplishments

JanaSetu brings together multiple important areas of modern software engineering and civic technology.

### Full-Stack Application Development
Designed and implemented an integrated React and FastAPI application with modular backend services, structured APIs, and role-based interfaces.

### Secure Civic Workflow Management
Implemented citizen reporting, jurisdiction-based routing, government assignment, evidence submission, independent verification, dispute management, and auditability.

### AI-Powered Innovation
Integrated four AI modules covering conversational assistance, complaint analysis, visual civic issue detection, and predictive civic intelligence.

### Unified Government AI Dashboard
Developed a centralized government-facing AI Hub that connects the platform's AI capabilities while respecting role-based permissions and access restrictions.

### Privacy and Security Engineering
Applied authentication controls, scoped access, private evidence handling, sensitive-data redaction, upload validation, and AI safety mechanisms.

### Intelligent Analytics
Introduced recurring issue detection, historical trend analysis, explainable risk scoring, and advisory preventive maintenance recommendations.

### Testing and Quality Assurance
Completed a documented regression run with 313 passing backend tests and 41 passing Playwright tests, alongside successful frontend typechecking and production build.

### Documentation and Deployment Readiness
Prepared architecture, database, API, security, demonstration, and deployment documentation, together with Vercel and Render configuration files.

# 20. Conclusion

JanaSetu represents an integrated approach to improving civic issue management through technology, transparency, accountability, and intelligent assistance.

By connecting citizen reporting, government operations, jurisdiction-aware routing, independent verification, public transparency, analytics, and four AI-powered modules, the platform demonstrates how a traditional complaint management system can evolve into a unified civic intelligence ecosystem.

Its architecture combines secure full-stack development, privacy-conscious data handling, deterministic decision logic, AI-assisted capabilities, and human oversight.

**JanaSetu — Connecting Citizens, Empowering Governance, and Building Smarter Communities.**

---

**Project:** JanaSetu — Unified Citizen–Government Intelligence and Collaboration Platform  
**Focus Area:** Civic Technology | Full-Stack Development | AI Integration | Digital Governance  
**Development Status:** Implemented prototype with documented regression testing and deployment preparation  
**Primary Geographic Context:** Coimbatore, Tamil Nadu, India
