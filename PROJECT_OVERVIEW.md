# PROJECT OVERVIEW — JANASETU (जनसेतु)

> **Disclaimer:** JanaSetu is an academic and portfolio civic-technology prototype. All government departments, administrative accounts, civic issues, and operational metrics used during the prototype phase are **simulated demonstration data**. JanaSetu is **not** officially approved by, affiliated with, endorsed by, or integrated with any real government department, municipal body, or authority.

---

## 1. Official Project Identity

| Attribute | Details |
| :--- | :--- |
| **Project Name** | **JANASETU** |
| **Indian Name** | **जनसेतु** (*Jana* = People, *Setu* = Bridge) |
| **Full Title** | JanaSetu – Unified Citizen–Government Intelligence and Collaboration Platform |
| **Tagline** | *People's Voice. Verified Action. Better Governance.* |
| **Category** | Civic Technology, Digital Governance, Public Infrastructure Intelligence, Citizen–Government Collaboration |
| **Architecture Style** | Modular Monolith (React + TypeScript frontend, FastAPI backend, PostgreSQL/Supabase database) |
| **Initial Pilot Scope** | Coimbatore, Tamil Nadu, India (simulated administrative setup) |
| **Long-Term Vision** | Configurable nationwide Indian administrative architecture |
| **Target Audience** | Citizens, simulated government officials, civic researchers, academic evaluators, placement interviewers |

---

## 2. Project Vision & Mission

### Vision
To create a unified digital platform connecting citizens, public authorities, and government departments through intelligent civic issue management, transparent communication, evidence-based verification, and data-driven public infrastructure intelligence.

### Mission
- Give citizens **one clear channel** to report non-emergency public infrastructure and service issues with location and photographic evidence.
- Route reports intelligently using a **configurable administrative hierarchy** rather than assuming one department handles everything.
- Help officials **organise, prioritise, assign, and resolve** issues with clear accountability and workload visibility.
- Ensure **completed work is verified** through a combination of before-and-after evidence, metadata, file integrity fingerprints, citizen feedback, community input, and human review.
- Turn historical issue data into **public transparency** and **preventive infrastructure intelligence**.

---

## 3. Real-World Problem Statement

Citizens regularly encounter non-emergency civic and infrastructure problems, including:

1. Damaged roads and potholes
2. Drainage and sewage problems
3. Water supply interruptions
4. Streetlight failures
5. Waste management issues
6. Public facility maintenance
7. Blocked roads
8. Other non-emergency civic disruptions

Today, civic issue handling often suffers from:
- **Fragmented channels:** Citizens do not know which agency owns a road, drain, pipe, or streetlight.
- **Unclear jurisdiction:** A local street, a state highway, and a national highway passing through the same city belong to different levels of government.
- **Limited transparency:** Reporters cannot easily track whether an issue was received, assigned, delayed, or actually resolved.
- **Weak verification:** Issues are sometimes closed without clear, independently checked proof of repair.
- **Reactive maintenance:** Authorities struggle to see recurring hotspots or asset failures over time because reports are scattered.

JanaSetu bridges these gaps in a single, structured digital workflow.

---

## 4. Target Users

| User Group | Description | Primary Goal on JanaSetu |
| :--- | :--- | :--- |
| **Public Visitors** | Unauthenticated residents, researchers, evaluators | Explore public issue statistics, aggregated civic map, department activity summaries, and public projects without exposing citizen PII |
| **Registered Citizens** | Verified resident accounts (`citizen`) | Submit civic issues, track status timelines, communicate with officials, review resolution evidence, submit feedback, or raise disputes |
| **Department Operators** | Simulated field/desk staff (`dept_operator`) | Review assigned issues, log progress updates, upload before/after resolution evidence, communicate with citizens |
| **Department Supervisors** | Simulated unit heads (`dept_supervisor`) | Triage incoming department queues, assign/reassign work, monitor workloads, perform human verification, handle disputes and reopenings |
| **District-Level Administrators** | Simulated district coordinators (`district_admin`) | Oversee cross-department issues within a district (e.g., Coimbatore), monitor bottlenecks, manage escalation |
| **State-Level Administrators** | Simulated state coordinators (`state_admin`) | Oversee multi-district performance, state highways/agencies, policy-level analytics (architecturally supported) |
| **Central-Level Administrators** | Simulated central coordinators (`central_admin`) | Oversee national-level assets/agencies (e.g., simulated national highway corridors) and cross-state summaries (architecturally supported) |
| **Platform Administrators** | Technical operators (`platform_admin`) | Manage master taxonomy, roles, permissions, jurisdictions, departments, demo data labels, and platform audit logs |

---

## 5. Government Hierarchy & Jurisdiction Model

JanaSetu **never assumes every civic issue is owned by the same government body**. Its architecture models an 8-tier administrative hierarchy:

1. **Central Government** (`central`) — e.g., simulated national highway corridors and central public agencies.
2. **State Government** (`state`) — e.g., simulated state highways and state-level water/transport agencies.
3. **District Administration** (`district`) — cross-body coordination across a district (e.g., Coimbatore District).
4. **Municipal Corporation** (`municipal_corporation`) — urban local body serving major cities.
5. **Municipality** (`municipality`) — mid-sized urban local bodies.
6. **Town Panchayat** (`town_panchayat`) — transitional urban-rural local bodies.
7. **Village Panchayat** (`village_panchayat`) — rural local bodies.
8. **Specialised / Statutory Agencies** (`specialised_agency`) — domain-specific utilities or authorities operating alongside local bodies.

### Jurisdiction-Based Routing Examples (Conceptual)
| Issue Scenario | Possible Responsible Level (Simulated) | Why Jurisdiction Matters |
| :--- | :--- | :--- |
| Pothole on an interior residential street | Municipal Corporation / Municipality / Panchayat | Local body road maintenance |
| Damaged surface on a state highway corridor | State Government agency | State road authority, not local ward |
| Surface hazard on a national highway bypass | Central Government agency (or designated concessionaire) | Central authority jurisdiction |
| Overflowing stormwater drain | Municipal Corporation – Drainage | Distinct from water supply in many areas |
| Drinking water pipeline leak | Water Supply Department / Specialised Board | Specialised utility responsibility |
| Non-functioning streetlamp | Local Body Electrical / Street Lighting Dept | Separate operational team |

*All routing rules are stored as database configuration (`department_jurisdictions`), not hardcoded `if/else` chains.*

---

## 6. Coimbatore Pilot Scope (Phase 1 Prototype)

The first working prototype focuses on **Coimbatore, Tamil Nadu, India**, chosen because it provides a clear, relatable mix of urban wards, arterial roads, nearby town/village boundaries, and multi-agency infrastructure scenarios.

### What Is In Scope for the Pilot
- Simulated administrative region tree: `India (IN)` → `Tamil Nadu (TN)` → `Coimbatore District (CBE)` → sample simulated zones/wards.
- Simulated local bodies and specialised agencies (explicitly suffixed or badged as **Simulated / Demo**).
- 8 core civic issue categories with configurable priority rules.
- End-to-end citizen, government operator/supervisor, district/platform admin, and public transparency workflows.
- Map centred on Coimbatore using **Leaflet + OpenStreetMap** tiles (approximate demo coordinates clearly labelled).
- **Simulated department accounts** for demonstration of role-based workflows.
- Initial English UI with architecture ready for **Tamil (`ta`) and English (`en`)** localisation planning.

### What Is Explicitly Out of Scope (Pilot)
- Real integration with any government portal, API, GIS feed, or helpline.
- Real emergency dispatch (Police, Ambulance, Fire — clearly noted with a disclaimer banner directing users to official emergency numbers in real life).
- Real SMS/WhatsApp paid gateways (in-app notifications used first; email/SMS adapters documented as future work).
- Real official government seals, emblems, logos, or credentials.
- Claims of AI-autonomous repair verification or blockchain-secured immutability.

---

## 7. Nationwide Expansion Strategy

JanaSetu is designed so expanding from Coimbatore to another city or state requires **data configuration, not code rewrites**:

1. **Region Tree Design:** `administrative_regions` uses a self-referencing `parent_region_id` supporting Country → State/UT → District → Sub-district/Zone → Ward/Village.
2. **Configurable Local Bodies:** `local_bodies` references `government_levels` and `administrative_regions`, allowing corporations, municipalities, town panchayats, and village panchayats to coexist.
3. **Rule-Based Routing Table:** `department_jurisdictions` maps `(category, region/local_body, road_or_asset_class)` to a target `department_id` with priority ordering and fallback routing.
4. **Multi-Language Readiness:** Frontend copy and database taxonomy labels (`name_en`, `name_ta`, extensible to other Indic scripts via translation tables) are structured so Tamil can be added immediately and other regional languages later.
5. **Role Scoping:** Administrative roles (`district_admin`, `state_admin`, `central_admin`) are scoped by `region_id` rather than hardcoded to Coimbatore.

---

## 8. Core Platform Workflows

### 8.1 Citizen Workflow
`Registration` → `Issue Reporting` → `Location Identification` → `Department Routing` → `Issue Tracking` → `Authority Communication` → `Resolution Evidence` → `Citizen Feedback` → `Closure or Dispute`

### 8.2 Government Workflow
`Report Received` → `Review` → `Assignment` → `Work Allocation` → `Progress Update` → `Resolution Evidence` → `Verification` → `Closure or Reopening`

### 8.3 Public Transparency Workflow
`Aggregated Civic Data` → `Public Issue Map` → `Department Activity` → `Resolution Information` → `Recurring Issue Intelligence`

---

## 9. Guiding Principles & Honest Engineering Guarantees

1. **Working software over mock slides:** Prioritise real frontend-to-backend-to-database workflows.
2. **Beginner-friendly maintainability:** Modular monolith, clean folder layout, documented decisions, readable code.
3. **Evidence honesty:** Uploaded photographs alone **never** prove a repair is complete. Verification combines metadata, integrity hash (SHA-256), OpenCV comparison signals, citizen feedback, optional community feedback, and human review.
4. **Audit honesty:** Audit logs are append-only application/database records with timestamps and actor IDs. They are **not** described as blockchain-secured or mathematically tamper-proof.
5. **Privacy by default:** Citizen emails, phone numbers, exact reporter identities, and raw private attachments are never exposed on public transparency endpoints.
6. **Transparent demo labelling:** Every simulated dataset, account, chart, and map marker in the prototype is clearly labelled as **Demonstration Data**.

---

## 10. Related Project Documents

- [REQUIREMENTS.md](REQUIREMENTS.md) — Functional, non-functional, RBAC, and privacy requirements.
- [SYSTEM_ARCHITECTURE.md](SYSTEM_ARCHITECTURE.md) — High-level modular monolith architecture, API design, and tech stack.
- [DATABASE_DESIGN.md](DATABASE_DESIGN.md) — Relational schema covering all 24 entities, constraints, indexes, and RLS policies.
- [MODULE_SPECIFICATIONS.md](MODULE_SPECIFICATIONS.md) — Detailed specs for Modules A through G.
- [DEVELOPMENT_ROADMAP.md](DEVELOPMENT_ROADMAP.md) — Prioritised 15-day prototype schedule.
- [DEVELOPMENT_RULES.md](DEVELOPMENT_RULES.md) — Coding, security, testing, and mentoring rules.
- [PROJECT_PROGRESS.md](PROJECT_PROGRESS.md) — Living phase-by-phase tracker.
- [DECISION_LOG.md](DECISION_LOG.md) — Architectural and product decision records (ADRs).
