# JanaSetu (जनसेतु) — Unified Civic Intelligence & Governance Platform

**JanaSetu — A Unified Citizen–Government Intelligence and Collaboration Platform**

*People's Voice. Verified Action. Intelligent Governance.*

> **Project Vision:** Transforming civic issue reporting into a transparent, accountable, data-driven governance experience through intelligent automation, responsible AI, and human-centred technology.

> **Important Prototype Disclaimer:** JanaSetu is an independent academic and portfolio civic-technology prototype focused on **Coimbatore, Tamil Nadu, India**. It is not officially approved by, affiliated with, endorsed by, or integrated with any real government authority. All departments, accounts, civic issues, infrastructure assets, projects, and metrics are simulated demonstration data. JanaSetu is not intended for real emergency reporting or emergency response.

---

## 1. Project Overview

JanaSetu is a full-stack civic technology platform designed to strengthen communication, coordination, accountability, and transparency between citizens and government administration.

Traditional civic reporting systems can suffer from fragmented communication, incorrect departmental routing, limited visibility into complaint progress, weak verification mechanisms, and insufficient use of historical civic data.

JanaSetu addresses these challenges through a unified digital ecosystem that connects citizen reporting, government operations, administrative oversight, public transparency, and AI-assisted civic intelligence.

The platform combines structured civic workflows with intelligent analysis, evidence-based verification, jurisdiction-aware routing, predictive advisory capabilities, and multilingual interaction.

**JanaSetu is more than a complaint registration application. It is an integrated civic governance prototype built around the complete lifecycle of a civic issue—from reporting and assignment to resolution, independent verification, public feedback, and administrative intelligence.**

### Core Project Highlights

- **Citizen–Government Collaboration:** A unified platform connecting citizen reporting with structured government workflows.
- **18 Project Modules:** An integrated collection of civic reporting, administrative, transparency, intelligence, and AI capabilities.
- **Four AI Modules (15–18):** Smart Civic Assistant, Complaint Analysis, Visual Civic Issue Detection, and Civic Prediction & Hotspot Intelligence.
- **Unified AI Dashboard:** A dedicated government-facing AI Hub at `/gov/ai`.
- **Evidence-Based Accountability:** Independent verification, dispute handling, audit trails, and controlled resolution workflows.
- **Intelligent Jurisdiction Routing:** Database-driven routing across simulated local, state, and central authorities.
- **Privacy-Aware Public Transparency:** Public civic information without exposing private citizen details or exact locations.
- **Bilingual Experience:** English and Tamil interface support with persisted language preferences.
- **Comprehensive Testing:** Backend, frontend, and browser-based regression testing completed successfully.

## 2. Problem Statement

Civic issue reporting frequently encounters operational challenges between citizens and administrative agencies.

Common problems include:

- Citizens having difficulty identifying the correct authority for a reported issue.
- Inaccurate or incomplete location information affecting complaint assignment.
- Reports being routed to inappropriate administrative jurisdictions.
- Limited visibility into complaint status and resolution progress.
- Possibility of issues being marked resolved without independent verification.
- Insufficient accountability across assignment, repair, verification, and dispute workflows.
- Limited access to understandable public performance information.
- Underutilization of historical civic data for identifying recurring problems and infrastructure risks.

JanaSetu addresses these challenges by bringing reporting, jurisdiction-aware routing, evidence management, administrative workflows, public transparency, and advisory intelligence together in one integrated platform.

## 3. Project Objectives

1. Enable structured, location-aware, non-emergency civic issue reporting.
2. Automate jurisdiction-based routing through configurable administrative rules.
3. Improve coordination between citizens, department operators, supervisors, and administrators.
4. Establish independent evidence-based verification before final complaint closure.
5. Maintain traceable audit records across important administrative actions.
6. Provide public transparency while protecting private citizen information.
7. Identify recurring civic problems through historical issue analysis.
8. Introduce AI-assisted complaint understanding and visual issue analysis.
9. Provide advisory civic predictions and explainable hotspot intelligence.
10. Support English and Tamil interaction across important platform workflows.
11. Build a modular, maintainable, secure, and testable full-stack application.
12. Demonstrate how responsible AI can support public administration without replacing human decision-making.

## 4. Main Features & Functional Modules

JanaSetu is organized into interconnected functional areas that support the complete civic issue lifecycle.

### 4.1 Citizen Portal (`/citizen`)

- User authentication and registration through Supabase Auth, with a development-only simulated demo login option.
- Interactive Leaflet map for selecting civic issue locations.
- GPS-based location selection and manual coordinate fallback.
- Database-driven issue categories and regional selections.
- Tamil category and region labels through verified `name_ta` values.
- Private civic evidence photo uploads with JPEG, PNG, and WebP validation.
- SHA-256 evidence fingerprinting and upload validation.
- Unique complaint reference codes in the format `JS-CBE-YYYY-NNNNNN`.
- Live dashboard KPI cards and paginated personal reports.
- Chronological complaint status timeline.
- Secure short-lived signed-URL evidence viewing.
- Citizen–government public messaging.
- Resolution feedback and dispute submission workflows.

### 4.2 Government Operations Portal (`/gov`)

- Department-specific complaint queues with fail-closed scope enforcement.
- Descendant-region access restrictions.
- Supervisor assignment and reassignment workflows.
- Canonical complaint state-machine transitions.
- Duplicate and related complaint review.
- Priority assessment and controlled priority overrides.
- Public replies and permission-controlled internal staff notes.
- Resolution evidence submission.
- SHA-256 evidence reuse detection.
- Advisory OpenCV image-quality analysis.
- Independent verification checklist.
- Self-verification prevention.
- Scoped dispute review and reopening workflows.

### 4.3 Administrator Capabilities (`/admin`)

- Read-only, permission-scoped audit log viewer.
- Recursive audit metadata redaction.
- Jurisdiction routing rules inspection.
- Administrative governance controls.
- Platform administrator-only technical redaction.
- Protection of exact addresses, private coordinates, descriptions, and private evidence photos.

### 4.4 Civic Intelligence & Predictive Analytics (`/gov/intelligence`)

- Department-scoped performance metrics.
- Complaint resolution rates and operational statistics.
- Monthly, category, region, and status-based breakdowns.
- Deterministic recurring civic issue detection over a 60-day analysis window.
- Asset-linked and rounded-grid-based recurring issue identification.
- Rule-based preventive maintenance recommendations.
- Observed civic hotspot analysis.
- Infrastructure asset registry with public and recurring issue counts.
- Historical weekly trend visualization.
- Responsive Recharts-based analytics.

### 4.5 AI-Powered Civic Intelligence — Modules 15–18

JanaSetu incorporates four dedicated AI capabilities that extend the platform beyond conventional complaint management.

These modules are designed as advisory systems. They assist users and government personnel with understanding information, evaluating evidence, and identifying patterns while preserving human oversight and existing authorization controls.

#### Module 15 — AI Smart Civic Assistant

**API:** `POST /api/v1/ai/assistant/chat`

- Bilingual English and Tamil conversational assistance.
- Globally accessible `CivicAssistantWidget`.
- Context-aware civic guidance through bounded conversation history.
- Verified knowledge-base fallback when the external AI provider is unavailable.
- Authenticated access and per-user rate limiting.
- Stateless advisory processing without attaching a database session.
- Controlled message length and conversation history.

**Purpose:** Help users understand civic reporting processes, platform functionality, and general civic guidance through an accessible conversational interface.

#### Module 16 — AI Complaint Analysis

**API:** `POST /api/v1/ai/complaints/analyze`

- AI-assisted analysis of draft civic complaints.
- Suggested complaint category and infrastructure asset class.
- Safety-related flag identification.
- Priority assessment using the existing priority v2 logic.
- Jurisdiction routing preview.
- Missing-information checklist.
- Privacy-conscious duplicate complaint warnings.
- Citizen-controlled application of suggested information.

**Purpose:** Improve complaint clarity and completeness before submission, reducing avoidable classification and reporting errors.

**Important:** The analyzer is read-only. It never automatically creates or submits a complaint. Citizens must explicitly choose whether to apply the suggested information.

#### Module 17 — AI Visual Civic Issue Detection

**API:** `POST /api/v1/ai/visual/analyze`

- Image-based civic issue analysis.
- JPEG, PNG, and WebP validation with a maximum upload size of 5 MB.
- Bounded image stream processing.
- In-memory EXIF and GPS metadata stripping.
- OpenCV-based image-quality analysis.
- Advisory image interpretation through the shared AI provider.
- Offline quality-only fallback when Gemini is unavailable.
- Guaranteed file-handle cleanup.
- No disk writes, database writes, or Supabase Storage uploads during visual analysis.

**Purpose:** Assist citizens in understanding whether an uploaded photograph contains useful visual evidence for a civic complaint.

**Privacy principle:** The visual analyzer is a separate read-only analysis workflow. It does not automatically store, publish, or submit uploaded images.

#### Module 18 — AI Civic Prediction & Hotspot Intelligence

**APIs:**
- `GET /api/v1/gov/intelligence/predictions/overview`
- `POST /api/v1/gov/intelligence/predictions/explain`

- Historical weekly civic issue trend analysis.
- Short-horizon complaint volume projection bands.
- Honest insufficient-data handling.
- Explainable heuristic risk scoring from 0–100.
- Civic hotspot, category, and infrastructure asset risk indicators.
- Preventive maintenance priority recommendations.
- Scoped government analytics access.
- Platform administrator privacy redaction.
- Optional English and Tamil AI-generated explanations.
- Deterministic fallback summaries when the external AI provider is unavailable.

**Purpose:** Help authorized government personnel identify recurring civic patterns, understand potential areas of concern, and prioritize preventive maintenance.

**Important:** These predictions are advisory estimates, not guaranteed outcomes or official government forecasts. Observed historical trends are kept separate from estimated future projections.

### 4.6 Unified AI Dashboard (`/gov/ai`)

The Unified AI Dashboard brings JanaSetu's four AI capabilities into one dedicated government-facing interface.

**Main capabilities:**

- Centralized AI Hub interface.
- AI provider reachability checks through `GET /api/v1/health`.
- Launching the globally mounted Module 15 Civic Assistant.
- Clear documentation of citizen-intake-only Modules 16 and 17.
- Permission-aware Module 18 prediction access.
- Role-based dashboard visibility.
- Honest distinction between API availability and live Gemini availability.
- Permission-required notices without unauthorized prediction API calls.

The dashboard is designed to make the AI capabilities understandable and accessible without bypassing the underlying role and permission system.

### 4.7 Public Transparency & Community Feedback (`/transparency`)

- Public civic issue transparency pages.
- Public issue map using rounded geographic coordinates.
- Zero-PII public endpoints.
- Publicly visible issue information restricted to eligible records.
- Independent community feedback on publicly resolved or closed issues.
- Prevention of reporter self-feedback.
- Source-attributed simulated public development projects.
- XSS-safe map popups.

### 4.8 Notifications & Multilingual Support (`/notifications`)

- Owner-scoped in-app notifications.
- Unread notification counts.
- Individual and bulk notification read actions.
- Eight workflow notification triggers.
- Exclusion of internal staff messages from public message notifications.
- Global NotificationBell component.
- Notification badge with a `99+` display cap.
- English and Tamil dictionary-based localization.
- Visitor language preference persistence.
- Authenticated language preference synchronization through `PATCH /api/v1/me`.

## 5. Security, Privacy & Responsible AI

Security and privacy are fundamental design principles throughout JanaSetu.

### Authentication & Authorization

- ES256/JWKS JWT verification using `PyJWKClient`.
- Strict algorithm, issuer, audience, subject, and role validation.
- Gated legacy HS256 compatibility.
- Database-backed Role-Based Access Control (RBAC).
- Eight canonical application roles.
- Fail-closed department and regional scope enforcement.
- Ownership validation and anti-enumeration protections.

### Evidence & Data Protection

- File type validation using file signatures and Pillow.
- Maximum upload size enforcement.
- Random UUID-based storage object paths.
- Private Supabase evidence bucket.
- Short-lived signed evidence URLs.
- SHA-256 evidence fingerprinting.
- In-memory EXIF/GPS metadata removal for Module 17.
- Rounded public map coordinates.
- Protection of private citizen information.

### AI Safety Controls

- Shared backend-only AI provider integration through `llm_provider.py`.
- Independent per-user rate-limit scopes for all four AI modules.
- Bounded input and output processing.
- Untrusted-input sanitization.
- Secret scrubbing.
- Privacy-aware prompt construction.
- Anonymized aggregate information for Module 18.
- Deterministic fallback behavior.
- Human-controlled complaint submission and administrative decisions.

### Production Safety

- Production fail-fast configuration checks.
- Demo authentication disabled in production.
- Public API documentation routes disabled in production.
- HTTPS requirements for production Supabase configuration.
- PostgreSQL database requirement in production.
- Explicit CORS origin configuration.
- Safe error response envelopes.
- Recursive audit metadata redaction.

### Responsible AI Principle

AI outputs in JanaSetu are advisory. They do not independently approve complaints, close civic issues, verify repairs, or execute government decisions. Authorization, verification, and administrative accountability remain controlled by the platform's established workflows.

## 6. Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | React 18.3.1, TypeScript 5.9.3, Vite 6.4.6, Tailwind CSS 3.4.17, React Router 6.28.0 |
| UI & Visualization | Lucide React, Leaflet 1.9.4, Recharts 3.11.3 |
| Backend | Python 3.12.10, FastAPI, Uvicorn, Pydantic v2 |
| Data Access | SQLAlchemy 2.0, Repository and Service layers |
| Database | PostgreSQL through Supabase, 27 tables with RLS enabled |
| Authentication | Supabase Auth, JWT, ES256/JWKS verification |
| File Storage | Private Supabase Storage |
| Image Processing | Pillow, OpenCV |
| AI Integration | Gemini API through a shared backend provider, with deterministic fallback modes |
| Testing | Pytest, Playwright 1.66.1, Chromium, TypeScript typecheck |
| Deployment Configuration | Vercel, Render, Supabase |

## 7. Project Architecture & Folder Structure

JanaSetu follows a modular monolithic architecture with a clear separation between API routing, business logic, data access, and database models.

**Backend architecture:**

`API Routes → Services → Repositories → Database Models`

**Frontend architecture:**

`Pages → Reusable Components → Contexts & Features → API Services`

```text
D:\JanaSetu\
├── backend/
│   ├── app/
│   │   ├── api/v1/              # FastAPI endpoints and routers
│   │   ├── core/                # Configuration, security, database and logging
│   │   ├── models/              # SQLAlchemy database models
│   │   ├── repositories/        # Data access layer
│   │   ├── schemas/             # Pydantic request and response schemas
│   │   ├── services/            # Core application and AI business logic
│   │   ├── utils/               # Geographic and file validation utilities
│   │   └── main.py              # FastAPI application entry point
│   ├── database/                # SQL migrations and seed data
│   ├── tests/                   # Backend regression and API tests
│   ├── render.yaml
│   ├── requirements.txt
│   └── .env.example
│
├── frontend/
│   ├── e2e/                     # Playwright end-to-end specifications
│   ├── src/
│   │   ├── components/          # Reusable UI and AI components
│   │   ├── contexts/            # Language and application contexts
│   │   ├── features/             # Authentication and notification features
│   │   ├── i18n/                # English and Tamil translations
│   │   ├── layouts/             # Public and dashboard layouts
│   │   ├── pages/               # Citizen, Government, Admin and public pages
│   │   ├── services/            # Frontend API integration
│   │   ├── styles/              # Global styles and design system
│   │   ├── types/               # TypeScript interfaces
│   │   └── utils/               # Shared utilities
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
├── DATABASE_DESIGN.md
├── DECISION_LOG.md
├── DEVELOPMENT_ROADMAP.md
├── DEVELOPMENT_RULES.md
├── MODULE_SPECIFICATIONS.md
├── PROJECT_OVERVIEW.md
├── PROJECT_PROGRESS.md
├── REQUIREMENTS.md
├── SYSTEM_ARCHITECTURE.md
├── .gitignore
└── README.md
```

## 8. System Requirements

- Windows, macOS, or Linux.
- Python 3.12.x.
- Node.js 18 or later.
- npm.
- Git.
- VS Code or another suitable development environment.
- Optional Supabase project for live PostgreSQL, authentication, and private storage integration.
- Optional Gemini API key for live external AI functionality.

## 9. Local Development Setup

### Terminal 1 — Backend (FastAPI)

```powershell
Set-Location D:\JanaSetu\backend

# First-time setup
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env

# Start backend
.\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000
```

Backend health check:

`http://127.0.0.1:8000/api/v1/health`

Development API documentation:

`http://127.0.0.1:8000/docs`

### Terminal 2 — Frontend (React + Vite)

```powershell
Set-Location D:\JanaSetu\frontend

# First-time setup
npm install
Copy-Item .env.example .env

# Start frontend
npm run dev -- --port 5173
```

Application URL:

`http://localhost:5173`

## 10. Environment Configuration

### Backend (`backend/.env`)

Backend environment variables must remain server-side and must never be exposed in the frontend browser bundle.

Important configuration variables:

- `APP_ENV`, `DEBUG`, `CORS_ORIGINS`
- `DATABASE_URL`
- `SUPABASE_URL`
- `SUPABASE_ANON_KEY`
- `SUPABASE_SERVICE_ROLE_KEY`
- `SUPABASE_JWT_AUDIENCE`
- `SUPABASE_JWKS_URL`
- `STORAGE_BUCKET_PRIVATE`
- `STORAGE_BUCKET_PUBLIC`
- `MAX_UPLOAD_MB`
- `DEMO_AUTH_ENABLED`
- `DEMO_JWT_SECRET`
- `DEMO_ADMIN_EMAIL`
- `DEMO_ADMIN_PASSWORD`
- `AI_ENABLED`
- `AI_PROVIDER`
- `GEMINI_API_KEY`
- `AI_MODEL`
- `AI_REQUEST_TIMEOUT_SECONDS`
- `AI_MAX_OUTPUT_TOKENS`
- `AI_RATE_LIMIT_MAX_REQUESTS`
- `AI_RATE_LIMIT_WINDOW_SECONDS`

The Gemini API key is optional for local development. When it is not configured or AI is disabled, the application uses its documented deterministic fallback modes.

### Frontend (`frontend/.env`)

- `VITE_APP_ENV`
- `VITE_API_BASE_URL`
- `VITE_DEMO_MODE`
- `VITE_SUPABASE_URL`
- `VITE_SUPABASE_ANON_KEY`

**Security warning:** Never place database credentials, Supabase service-role keys, private JWT secrets, or Gemini API keys in frontend environment variables.

## 11. Testing, Verification & Project Accomplishments

Testing and verification are important parts of the JanaSetu development process. The completed regression checks cover backend functionality, API behavior, frontend compilation, and browser-based user workflows.

### Completed Day 6 — Final Regression Results

| Verification Area | Result |
|---|---|
| Backend Pytest | **313 passed, 0 failed, 0 skipped** |
| Backend Warnings | 2 warnings |
| Backend Test Files | 30 |
| Frontend Playwright E2E | **41 passed, 0 failed, 0 skipped** |
| Playwright Specifications | 11 |
| Frontend TypeScript Typecheck | **Passed** |
| Frontend Production Build | **Passed** |
| Browser-based Workflow Regression | **Passed** |

The production build completed successfully with a previously documented large-bundle warning.

### Key Engineering Accomplishments

- Implemented four integrated AI modules covering conversational assistance, complaint analysis, visual analysis, and predictive intelligence.
- Developed a unified government-facing AI dashboard.
- Integrated AI functionality with existing authentication, authorization, and rate-limiting controls.
- Implemented privacy-aware image processing and evidence handling.
- Established deterministic fallback behavior for AI provider unavailability.
- Integrated historical civic intelligence and explainable advisory predictions.
- Strengthened role-based government workflows and independent verification.
- Completed backend and frontend regression testing.
- Verified frontend type safety and production build generation.
- Maintained project documentation covering architecture, API behavior, security, database design, and development decisions.

### Run the Tests

```powershell
# Backend regression suite
Set-Location D:\JanaSetu\backend
.\.venv\Scripts\pytest.exe -v

# Frontend typecheck
Set-Location D:\JanaSetu\frontend
npm run typecheck

# Frontend production build
npm run build

# Playwright end-to-end tests
npm run test:e2e
```

**Testing note:** The results above represent the completed Day 6 Task 4 regression run. They should not be interpreted as proof of live production deployment or live Gemini API availability.

## 12. Deployment Architecture & Current Deployment Status

JanaSetu includes deployment configuration for a cloud-based architecture.

| Component | Target | Configuration |
|---|---|---|
| Frontend | Vercel | `frontend/vercel.json` |
| Backend | Render | `backend/render.yaml` |
| Database | Supabase | PostgreSQL |
| Authentication | Supabase Auth | JWT-based authentication |
| Evidence Storage | Supabase Storage | Private evidence bucket |

### Deployment Preparation

The repository contains the deployment configuration and environment templates required for preparing the application for cloud hosting.

The following activities require separate cloud provisioning and configuration:

1. Create and configure the Render backend service.
2. Configure backend environment variables and production secrets.
3. Create the Vercel frontend project with `frontend` as the root directory.
4. Configure production frontend environment variables.
5. Configure Supabase authentication redirect URLs and site URL.
6. Set the correct HTTPS frontend origin in backend CORS configuration.
7. Configure the private evidence storage bucket.
8. Enable live Gemini integration only after securely configuring the backend API key.

**Deployment status:** Deployment configuration is included in the repository. Cloud provisioning and full live production deployment are separate steps and should not be considered completed solely because the configuration files exist.

## 13. Documentation & Developer Resources

The project includes dedicated documentation to support development, maintenance, testing, technical review, and demonstration.

| Document | Description |
|---|---|
| [ARCHITECTURE.md](docs/ARCHITECTURE.md) | System architecture and Mermaid diagrams |
| [API_DOCUMENTATION.md](docs/API_DOCUMENTATION.md) | Implemented FastAPI endpoint reference |
| [SECURITY.md](docs/SECURITY.md) | Authentication, RBAC, privacy, and security controls |
| [DATABASE.md](docs/DATABASE.md) | Database tables, relationships, constraints, RLS, and migrations |
| [DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md) | Multi-role project demonstration guide |
| [INTERVIEW_PREPARATION.md](docs/INTERVIEW_PREPARATION.md) | Technical interview questions and implementation-based answers |

Additional foundation documents cover project requirements, module specifications, architecture, development rules, progress tracking, and design decisions.

## 14. Current Limitations & Future Enhancements

JanaSetu is an academic and portfolio prototype. Its current capabilities and limitations are documented transparently.

### Current Limitations

- **Live Gemini integration:** The local development environment does not have a configured Gemini API key. AI modules have been verified using mocked AI responses and deterministic fallback behavior; live external Gemini execution remains unverified.
- **AI rate limiting:** The current sliding-window rate limiter is in-memory and is not shared across multiple backend workers or replicas.
- **Global API rate limiting:** Additional rate limiting for non-AI public endpoints is recommended before exposure to untrusted public traffic.
- **Dependency advisories:** The documented frontend dependency audit identified React Router-related advisories. A breaking major-version upgrade remains deferred.
- **Backend dependency audit:** A separate `pip-audit` scan remains pending.
- **Frontend bundle size:** The production build reports a large main JavaScript chunk. Route-level code splitting is a potential optimization.
- **Legacy JWT compatibility:** Legacy HS256 compatibility should be disabled in production if the deployment uses only ES256/JWKS tokens.
- **Sparse live dataset:** Prediction quality depends on available historical data. Insufficient data is reported honestly instead of presenting unsupported predictions.
- **Tamil localization:** Core navigation, notifications, and AI-related namespaces have English/Tamil key parity. Some longer legacy administrative and analytics content remains in English.
- **External notifications:** Email, SMS, and push notification integrations are not currently implemented.

### Future Enhancements

- Distributed rate limiting using Redis or an equivalent shared service.
- Expanded multi-district and multi-state civic datasets.
- Advanced predictive models with larger verified historical datasets.
- Additional AI-assisted accessibility features.
- Voice-assisted civic issue reporting.
- External email, SMS, and push notifications.
- Enhanced Tamil localization across all administrative workflows.
- Further frontend performance optimization.
- Formal data retention and privacy workflows aligned with applicable requirements, including the Digital Personal Data Protection Act, 2023.
- Production deployment, monitoring, and operational hardening.

---

## Project Achievement

**JanaSetu demonstrates how a civic technology platform can combine full-stack engineering, secure administrative workflows, responsible artificial intelligence, data-driven insights, and citizen-centred design into one integrated application.**

From structured complaint registration and jurisdiction-aware routing to independent verification, public transparency, and four AI-powered modules, the project brings multiple dimensions of civic governance into a unified technical ecosystem.

The successful completion of the documented backend and frontend regression suites, together with the implementation of the AI Hub and its supporting capabilities, represents a significant engineering milestone.

**Built with the vision of connecting people, technology, and accountable governance.**

*JanaSetu — People's Voice. Verified Action. Better Governance.*

---

**Project:** JanaSetu (जनसेतु)  
**Category:** Full-Stack Civic Technology & AI-Powered Governance Platform  
**Focus Area:** Coimbatore, Tamil Nadu, India  
**Repository:** [GitHub — JanaSetu](https://github.com/lingeshkathirvelrajan-a11y/JanaSetu)
