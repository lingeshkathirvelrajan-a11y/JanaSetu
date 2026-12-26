"""Idempotent simulated Coimbatore seed loader for SQLAlchemy (local dev & Pytest).

Mirrors `backend/database/004_seed_coimbatore.sql` exactly so that local SQLite
testing and Supabase PostgreSQL deployments share identical taxonomy, roles,
departments, routing rules, sample assets, public projects, and demo accounts.
"""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.entities import (
    AdministrativeRegion,
    Department,
    DepartmentJurisdiction,
    GovernmentLevel,
    InfrastructureAsset,
    IssueCategory,
    LocalBody,
    Permission,
    PublicProject,
    Role,
    RolePermission,
    User,
    UserProfile,
    UserRole,
)

def _u(s: str) -> uuid.UUID:
    return uuid.UUID(s)


ROLE_DATA = [
    (_u("10000000-0000-0000-0000-000000000001"), "public_visitor",  "Public Visitor", "பொது பார்வையாளர்", False, "Unauthenticated visitor viewing anonymised public data"),
    (_u("10000000-0000-0000-0000-000000000002"), "citizen",         "Registered Citizen", "பதிவுசெய்யப்பட்ட குடிமகன்", False, "Resident who reports, tracks, communicates, confirms or disputes issues"),
    (_u("10000000-0000-0000-0000-000000000003"), "dept_operator",   "Department Operator (Simulated)", "துறை பணியாளர் (மாதிரி)", True, "Simulated field/desk staff handling assigned department issues"),
    (_u("10000000-0000-0000-0000-000000000004"), "dept_supervisor", "Department Supervisor (Simulated)", "துறை மேற்பார்வையாளர் (மாதிரி)", True, "Simulated supervisor managing department queue, assignments and human verification"),
    (_u("10000000-0000-0000-0000-000000000005"), "district_admin",  "District Administrator (Simulated)", "மாவட்ட நிர்வாகி (மாதிரி)", True, "Simulated district-level cross-department coordinator"),
    (_u("10000000-0000-0000-0000-000000000006"), "state_admin",     "State Administrator (Simulated)", "மாநில நிர்வாகி (மாதிரி)", True, "Simulated state-level oversight coordinator"),
    (_u("10000000-0000-0000-0000-000000000007"), "central_admin",   "Central Administrator (Simulated)", "மத்திய நிர்வாகி (மாதிரி)", True, "Simulated central-level agency oversight coordinator"),
    (_u("10000000-0000-0000-0000-000000000008"), "platform_admin",  "Platform Administrator", "தள நிர்வாகி", False, "Technical administrator managing taxonomy, rules, roles and audit visibility"),
]

PERMISSION_DATA = [
    (_u("11000000-0000-0000-0000-000000000001"), "public:view",           "transparency", "View public transparency statistics, map and projects"),
    (_u("11000000-0000-0000-0000-000000000002"), "issue:create",          "citizen",      "Submit a civic issue report"),
    (_u("11000000-0000-0000-0000-000000000003"), "issue:view_own",        "citizen",      "View own submitted civic issues and private timeline"),
    (_u("11000000-0000-0000-0000-000000000004"), "issue:feedback",        "citizen",      "Submit feedback or dispute on eligible issues"),
    (_u("11000000-0000-0000-0000-000000000005"), "issue:view_queue",      "gov_ops",      "View scoped government issue queue"),
    (_u("11000000-0000-0000-0000-000000000006"), "issue:assign",          "gov_ops",      "Assign or reassign issues to departments or operators"),
    (_u("11000000-0000-0000-0000-000000000007"), "issue:update_status",   "gov_ops",      "Update operational status according to lifecycle state machine"),
    (_u("11000000-0000-0000-0000-000000000008"), "evidence:submit",       "verification", "Upload resolution evidence for assigned issues"),
    (_u("11000000-0000-0000-0000-000000000009"), "verification:approve",  "verification", "Perform human verification of resolution evidence (not own upload)"),
    (_u("11000000-0000-0000-0000-000000000010"), "issue:reopen",          "verification", "Reopen disputed issues"),
    (_u("11000000-0000-0000-0000-000000000011"), "notes:view_internal",   "gov_ops",      "View internal staff notes"),
    (_u("11000000-0000-0000-0000-000000000012"), "analytics:view_scoped", "intelligence", "View scoped operational and civic intelligence analytics"),
    (_u("11000000-0000-0000-0000-000000000013"), "audit:view_scoped",     "audit",        "View scoped relational audit logs"),
    (_u("11000000-0000-0000-0000-000000000014"), "taxonomy:manage",       "admin",        "Manage departments, jurisdictions, categories and roles"),
]

ROLE_PERMISSION_MAP: dict[str, list[str]] = {
    "public_visitor":  ["public:view"],
    "citizen":         ["public:view", "issue:create", "issue:view_own", "issue:feedback"],
    "dept_operator":   ["public:view", "issue:view_queue", "issue:update_status", "evidence:submit", "notes:view_internal"],
    "dept_supervisor": ["public:view", "issue:view_queue", "issue:assign", "issue:update_status", "evidence:submit", "verification:approve", "issue:reopen", "notes:view_internal", "analytics:view_scoped", "audit:view_scoped"],
    "district_admin":  ["public:view", "issue:view_queue", "issue:assign", "issue:update_status", "verification:approve", "issue:reopen", "notes:view_internal", "analytics:view_scoped", "audit:view_scoped"],
    "state_admin":     ["public:view", "issue:view_queue", "issue:assign", "issue:update_status", "verification:approve", "issue:reopen", "notes:view_internal", "analytics:view_scoped", "audit:view_scoped"],
    "central_admin":   ["public:view", "issue:view_queue", "issue:assign", "issue:update_status", "verification:approve", "issue:reopen", "notes:view_internal", "analytics:view_scoped", "audit:view_scoped"],
    "platform_admin":  ["public:view", "issue:view_queue", "issue:assign", "notes:view_internal", "analytics:view_scoped", "audit:view_scoped", "taxonomy:manage"],
}

GOV_LEVEL_DATA = [
    (_u("20000000-0000-0000-0000-000000000001"), "central",               "Central Government",      "மத்திய அரசு", 1),
    (_u("20000000-0000-0000-0000-000000000002"), "state",                 "State Government",        "மாநில அரசு", 2),
    (_u("20000000-0000-0000-0000-000000000003"), "district",              "District Administration", "மாவட்ட நிர்வாகம்", 3),
    (_u("20000000-0000-0000-0000-000000000004"), "municipal_corporation", "Municipal Corporation",   "மாநகராட்சி", 4),
    (_u("20000000-0000-0000-0000-000000000005"), "municipality",          "Municipality",            "நகராட்சி", 5),
    (_u("20000000-0000-0000-0000-000000000006"), "town_panchayat",        "Town Panchayat",          "பேரூராட்சி", 6),
    (_u("20000000-0000-0000-0000-000000000007"), "village_panchayat",     "Village Panchayat",       "கிராம ஊராட்சி", 7),
    (_u("20000000-0000-0000-0000-000000000008"), "specialised_agency",    "Specialised Agency",      "சிறப்பு முகமை", 8),
]

REGION_DATA = [
    (_u("30000000-0000-0000-0000-000000000001"), None,                                      "country",  "IN",            "India",                       "இந்தியா",                20.593700, 78.962900, False, False),
    (_u("30000000-0000-0000-0000-000000000002"), _u("30000000-0000-0000-0000-000000000001"), "state",    "IN-TN",         "Tamil Nadu",                  "தமிழ்நாடு",             11.127100, 78.656900, False, False),
    (_u("30000000-0000-0000-0000-000000000003"), _u("30000000-0000-0000-0000-000000000002"), "district", "IN-TN-CBE",     "Coimbatore District (Pilot)", "கோயம்புத்தூர் மாவட்டம்", 11.016800, 76.955800, True,  True),
    (_u("30000000-0000-0000-0000-000000000004"), _u("30000000-0000-0000-0000-000000000003"), "zone",     "IN-TN-CBE-ZC",  "Central Zone (Simulated)",    "மத்திய மண்டலம்",         11.010200, 76.966000, True,  True),
    (_u("30000000-0000-0000-0000-000000000005"), _u("30000000-0000-0000-0000-000000000003"), "zone",     "IN-TN-CBE-ZN",  "North Zone (Simulated)",      "வடக்கு மண்டலம்",         11.045000, 76.960000, True,  True),
    (_u("30000000-0000-0000-0000-000000000006"), _u("30000000-0000-0000-0000-000000000003"), "zone",     "IN-TN-CBE-ZS",  "South Zone (Simulated)",      "தெற்கு மண்டலம்",         10.975000, 76.968000, True,  True),
    (_u("30000000-0000-0000-0000-000000000007"), _u("30000000-0000-0000-0000-000000000004"), "ward",     "IN-TN-CBE-W01", "Gandhipuram Ward (Sim.)",     "காந்திபுரம் வார்டு",      11.016800, 76.967400, True,  True),
    (_u("30000000-0000-0000-0000-000000000008"), _u("30000000-0000-0000-0000-000000000004"), "ward",     "IN-TN-CBE-W02", "RS Puram Ward (Sim.)",        "ஆர்.எஸ். புரம் வார்டு",   11.007900, 76.951000, True,  True),
    (_u("30000000-0000-0000-0000-000000000009"), _u("30000000-0000-0000-0000-000000000005"), "ward",     "IN-TN-CBE-W03", "Peelamedu Ward (Sim.)",       "பீளமேடு வார்டு",          11.024900, 77.002800, True,  True),
    (_u("30000000-0000-0000-0000-000000000010"), _u("30000000-0000-0000-0000-000000000006"), "ward",     "IN-TN-CBE-W04", "Singanallur Ward (Sim.)",     "சிங்காநல்லூர் வார்டு",    10.998500, 77.026500, True,  True),
]

LOCAL_BODY_DATA = [
    (_u("40000000-0000-0000-0000-000000000001"), _u("20000000-0000-0000-0000-000000000004"), _u("30000000-0000-0000-0000-000000000003"), "SIM-CCMC",       "Coimbatore Urban Local Body (Simulated)",     "கோவை நகர்ப்புற உள்ளாட்சி (மாதிரி)"),
    (_u("40000000-0000-0000-0000-000000000002"), _u("20000000-0000-0000-0000-000000000002"), _u("30000000-0000-0000-0000-000000000002"), "SIM-TN-HWY",     "State Highway Coordination Body (Simulated)", "மாநில நெடுஞ்சாலை ஒருங்கிணைப்பு (மாதிரி)"),
    (_u("40000000-0000-0000-0000-000000000003"), _u("20000000-0000-0000-0000-000000000001"), _u("30000000-0000-0000-0000-000000000001"), "SIM-NAT-HWY",    "National Highway Corridor Body (Simulated)",  "தேசிய நெடுஞ்சாலை ஒருங்கிணைப்பு (மாதிரி)"),
    (_u("40000000-0000-0000-0000-000000000004"), _u("20000000-0000-0000-0000-000000000008"), _u("30000000-0000-0000-0000-000000000003"), "SIM-WATER-UTIL", "Coimbatore Water Utility Cell (Simulated)",   "குடிநீர் சேவை பிரிவு (மாதிரி)"),
]

DEPARTMENT_DATA = [
    (_u("50000000-0000-0000-0000-000000000001"), _u("40000000-0000-0000-0000-000000000001"), _u("20000000-0000-0000-0000-000000000004"), _u("30000000-0000-0000-0000-000000000003"), "SIM-CBE-ROADS",    "Roads & Footpaths Maintenance (Simulated)", "சாலை மற்றும் நடைபாதை பராமரிப்பு (மாதிரி)", "Simulated Local Roads Desk", 72),
    (_u("50000000-0000-0000-0000-000000000002"), _u("40000000-0000-0000-0000-000000000002"), _u("20000000-0000-0000-0000-000000000002"), _u("30000000-0000-0000-0000-000000000002"), "SIM-TN-SH-COORD",  "State Highway Coordination (Simulated)",    "மாநில நெடுஞ்சாலை பிரிவு (மாதிரி)", "Simulated State Highway Desk", 96),
    (_u("50000000-0000-0000-0000-000000000003"), _u("40000000-0000-0000-0000-000000000003"), _u("20000000-0000-0000-0000-000000000001"), _u("30000000-0000-0000-0000-000000000001"), "SIM-IN-NH-COORD",  "National Highway Coordination (Simulated)", "தேசிய நெடுஞ்சாலை பிரிவு (மாதிரி)", "Simulated National Highway Desk", 120),
    (_u("50000000-0000-0000-0000-000000000004"), _u("40000000-0000-0000-0000-000000000004"), _u("20000000-0000-0000-0000-000000000008"), _u("30000000-0000-0000-0000-000000000003"), "SIM-CBE-WATER",    "Water Supply & Sewerage (Simulated)",       "குடிநீர் மற்றும் கழிவுநீர் (மாதிரி)", "Simulated Water Utility Desk", 48),
    (_u("50000000-0000-0000-0000-000000000005"), _u("40000000-0000-0000-0000-000000000001"), _u("20000000-0000-0000-0000-000000000004"), _u("30000000-0000-0000-0000-000000000003"), "SIM-CBE-DRAIN",    "Stormwater Drainage (Simulated)",           "மழைநீர் வடிகால் (மாதிரி)", "Simulated Drainage Desk", 48),
    (_u("50000000-0000-0000-0000-000000000006"), _u("40000000-0000-0000-0000-000000000001"), _u("20000000-0000-0000-0000-000000000004"), _u("30000000-0000-0000-0000-000000000003"), "SIM-CBE-LIGHT",    "Street Lighting & Electrical (Simulated)",  "தெருவிளக்கு மற்றும் மின்சாரம் (மாதிரி)", "Simulated Lighting Desk", 36),
    (_u("50000000-0000-0000-0000-000000000007"), _u("40000000-0000-0000-0000-000000000001"), _u("20000000-0000-0000-0000-000000000004"), _u("30000000-0000-0000-0000-000000000003"), "SIM-CBE-WASTE",    "Solid Waste Management (Simulated)",        "திடக்கழிவு மேலாண்மை (மாதிரி)", "Simulated Sanitation Desk", 24),
    (_u("50000000-0000-0000-0000-000000000008"), _u("40000000-0000-0000-0000-000000000001"), _u("20000000-0000-0000-0000-000000000004"), _u("30000000-0000-0000-0000-000000000003"), "SIM-CBE-FACILITY", "Public Facilities & Parks (Simulated)",     "பொது வசதிகள் மற்றும் பூங்காக்கள் (மாதிரி)", "Simulated Facilities Desk", 72),
]

CATEGORY_DATA = [
    (_u("60000000-0000-0000-0000-000000000001"), "roads_potholes",    "Damaged Roads & Potholes",        "சாலை சேதம் மற்றும் பள்ளங்கள்", "Surface damage, potholes, broken footpaths and kerb issues.", 3, 72, "road"),
    (_u("60000000-0000-0000-0000-000000000002"), "drainage_sewage",   "Drainage & Sewage Problems",      "வடிகால் மற்றும் கழிவுநீர்", "Blocked stormwater drains, sewage overflow and missing drain covers.", 3, 48, "waves"),
    (_u("60000000-0000-0000-0000-000000000003"), "water_supply",      "Water Supply Interruptions",      "குடிநீர் விநியோகத் தடை", "Pipeline leaks, low pressure, irregular supply or contamination concerns.", 4, 48, "droplet"),
    (_u("60000000-0000-0000-0000-000000000004"), "streetlights",      "Streetlight Failures",            "தெருவிளக்கு பழுது", "Non-functioning, flickering or damaged public streetlamps.", 2, 36, "lamp"),
    (_u("60000000-0000-0000-0000-000000000005"), "waste_management",  "Waste Management Issues",         "கழிவு மேலாண்மை", "Missed collection, overflowing bins or unauthorised dumping spots.", 2, 24, "trash"),
    (_u("60000000-0000-0000-0000-000000000006"), "public_facilities", "Public Facility Maintenance",     "பொது வசதி பராமரிப்பு", "Maintenance needs in parks, bus shelters, public toilets and community halls.", 2, 72, "building"),
    (_u("60000000-0000-0000-0000-000000000007"), "blocked_roads",     "Blocked Roads",                   "சாலை தடைகள்", "Fallen branches, debris or non-emergency obstructions reducing road access.", 3, 24, "ban"),
    (_u("60000000-0000-0000-0000-000000000008"), "civic_disruptions", "Non-Emergency Civic Disruptions", "அவசரமற்ற குடிமக்கள் இடையூறுகள்", "General non-emergency public infrastructure disruptions needing coordination.", 2, 72, "alert"),
]

JURISDICTION_DATA = [
    (_u("70000000-0000-0000-0000-000000000001"), _u("50000000-0000-0000-0000-000000000001"), _u("60000000-0000-0000-0000-000000000001"), _u("30000000-0000-0000-0000-000000000003"), _u("40000000-0000-0000-0000-000000000001"), "local_road",       100, "Default local street potholes route to simulated Urban Local Body Roads"),
    (_u("70000000-0000-0000-0000-000000000002"), _u("50000000-0000-0000-0000-000000000002"), _u("60000000-0000-0000-0000-000000000001"), _u("30000000-0000-0000-0000-000000000003"), _u("40000000-0000-0000-0000-000000000002"), "state_highway",    200, "State highway road issues route to simulated State Highway Coordination"),
    (_u("70000000-0000-0000-0000-000000000003"), _u("50000000-0000-0000-0000-000000000003"), _u("60000000-0000-0000-0000-000000000001"), _u("30000000-0000-0000-0000-000000000003"), _u("40000000-0000-0000-0000-000000000003"), "national_highway", 300, "National highway bypass issues route to simulated Central Highway Coordination"),
    (_u("70000000-0000-0000-0000-000000000004"), _u("50000000-0000-0000-0000-000000000005"), _u("60000000-0000-0000-0000-000000000002"), _u("30000000-0000-0000-0000-000000000003"), _u("40000000-0000-0000-0000-000000000001"), "storm_drain",      100, "Drainage issues route to simulated Stormwater Drainage department"),
    (_u("70000000-0000-0000-0000-000000000005"), _u("50000000-0000-0000-0000-000000000004"), _u("60000000-0000-0000-0000-000000000003"), _u("30000000-0000-0000-0000-000000000003"), _u("40000000-0000-0000-0000-000000000004"), "water_pipeline",   100, "Water supply issues route to simulated Water Utility Cell"),
    (_u("70000000-0000-0000-0000-000000000006"), _u("50000000-0000-0000-0000-000000000006"), _u("60000000-0000-0000-0000-000000000004"), _u("30000000-0000-0000-0000-000000000003"), _u("40000000-0000-0000-0000-000000000001"), "streetlight_zone", 100, "Streetlight failures route to simulated Electrical & Lighting"),
    (_u("70000000-0000-0000-0000-000000000007"), _u("50000000-0000-0000-0000-000000000007"), _u("60000000-0000-0000-0000-000000000005"), _u("30000000-0000-0000-0000-000000000003"), _u("40000000-0000-0000-0000-000000000001"), "waste_point",      100, "Waste issues route to simulated Solid Waste Management"),
    (_u("70000000-0000-0000-0000-000000000008"), _u("50000000-0000-0000-0000-000000000008"), _u("60000000-0000-0000-0000-000000000006"), _u("30000000-0000-0000-0000-000000000003"), _u("40000000-0000-0000-0000-000000000001"), "public_facility",  100, "Facility maintenance routes to simulated Public Facilities & Parks"),
    (_u("70000000-0000-0000-0000-000000000009"), _u("50000000-0000-0000-0000-000000000001"), _u("60000000-0000-0000-0000-000000000007"), _u("30000000-0000-0000-0000-000000000003"), _u("40000000-0000-0000-0000-000000000001"), "local_road",       100, "Blocked local roads route to simulated Roads & Footpaths"),
    (_u("70000000-0000-0000-0000-000000000010"), _u("50000000-0000-0000-0000-000000000008"), _u("60000000-0000-0000-0000-000000000008"), _u("30000000-0000-0000-0000-000000000003"), _u("40000000-0000-0000-0000-000000000001"), None,                50, "Fallback general civic disruption triage"),
]

ASSET_DATA = [
    (_u("80000000-0000-0000-0000-000000000001"), "SIM-RD-CBE-001", "local_road",       "Cross Cut Road Stretch (Simulated)",      "கிராஸ் கட் சாலை (மாதிரி)",       _u("30000000-0000-0000-0000-000000000007"), _u("50000000-0000-0000-0000-000000000001"), 11.018300, 76.968800, "needs_attention"),
    (_u("80000000-0000-0000-0000-000000000002"), "SIM-SH-CBE-001", "state_highway",    "Avinashi Corridor Segment (Simulated)",   "அவிநாசி சாலை பகுதி (மாதிரி)",    _u("30000000-0000-0000-0000-000000000009"), _u("50000000-0000-0000-0000-000000000002"), 11.024100, 77.001200, "fair"),
    (_u("80000000-0000-0000-0000-000000000003"), "SIM-NH-CBE-001", "national_highway", "Bypass Corridor Node (Simulated)",        "புறவழிச்சாலை முனை (மாதிரி)",     _u("30000000-0000-0000-0000-000000000010"), _u("50000000-0000-0000-0000-000000000003"), 10.996000, 77.032000, "fair"),
    (_u("80000000-0000-0000-0000-000000000004"), "SIM-DR-CBE-001", "storm_drain",      "RS Puram West Drain Line (Simulated)",    "ஆர்.எஸ்.புரம் வடிகால் (மாதிரி)", _u("30000000-0000-0000-0000-000000000008"), _u("50000000-0000-0000-0000-000000000005"), 11.007400, 76.949800, "needs_attention"),
    (_u("80000000-0000-0000-0000-000000000005"), "SIM-WT-CBE-001", "water_pipeline",   "Gandhipuram Feeder Line (Simulated)",     "காந்திபுரம் குழாய் (மாதிரி)",     _u("30000000-0000-0000-0000-000000000007"), _u("50000000-0000-0000-0000-000000000004"), 11.015900, 76.966500, "good"),
    (_u("80000000-0000-0000-0000-000000000006"), "SIM-LT-CBE-001", "streetlight_zone", "Peelamedu School Zone Lamps (Simulated)", "பீளமேடு விளக்கு மண்டலம்",        _u("30000000-0000-0000-0000-000000000009"), _u("50000000-0000-0000-0000-000000000006"), 11.026200, 77.005100, "fair"),
]

PROJECT_DATA = [
    (_u("90000000-0000-0000-0000-000000000001"), "SIM-PRJ-2026-01", "Smart LED Streetlight Retrofit (Ward W01 Demo)", "Simulated pilot record representing phased LED retrofit across interior streets in Gandhipuram Ward.", _u("30000000-0000-0000-0000-000000000007"), _u("50000000-0000-0000-0000-000000000006"), "in_progress", 4500000.00, "JanaSetu Simulated Pilot Dataset", "simulated"),
    (_u("90000000-0000-0000-0000-000000000002"), "SIM-PRJ-2026-02", "Stormwater Drain Desilting Phase (Ward W02 Demo)", "Simulated pre-monsoon drainage maintenance entry demonstrating transparency attribution.", _u("30000000-0000-0000-0000-000000000008"), _u("50000000-0000-0000-0000-000000000005"), "planned", 2800000.00, "JanaSetu Simulated Pilot Dataset", "simulated"),
    (_u("90000000-0000-0000-0000-000000000003"), "SIM-PRJ-2026-03", "Footpath Accessibility Upgrade (Ward W03 Demo)", "Simulated pedestrian ramp and resurfacing sample record for demonstration.", _u("30000000-0000-0000-0000-000000000009"), _u("50000000-0000-0000-0000-000000000001"), "completed", 1900000.00, "JanaSetu Simulated Pilot Dataset", "simulated"),
    (_u("90000000-0000-0000-0000-000000000004"), "SIM-PRJ-2026-04", "State Highway Signage Audit (Corridor Demo)", "Simulated state-level road safety signage project record highlighting multi-level jurisdiction.", _u("30000000-0000-0000-0000-000000000003"), _u("50000000-0000-0000-0000-000000000002"), "in_progress", 6200000.00, "JanaSetu Simulated Pilot Dataset", "simulated"),
]

DEMO_USERS = [
    (_u("a0000000-0000-0000-0000-000000000001"), "citizen.demo@janasetu.local",    "Ananya Demo (Citizen)",         "10000000-0000-0000-0000-000000000002", "30000000-0000-0000-0000-000000000007", None,                                     "Ward W01 — Gandhipuram (Sim.)"),
    (_u("a0000000-0000-0000-0000-000000000002"), "operator.demo@janasetu.local",   "Karthik Demo (Roads Operator)", "10000000-0000-0000-0000-000000000003", "30000000-0000-0000-0000-000000000003", "50000000-0000-0000-0000-000000000001", "Roads & Footpaths Maintenance (Sim.)"),
    (_u("a0000000-0000-0000-0000-000000000003"), "supervisor.demo@janasetu.local", "Meera Demo (Roads Supervisor)", "10000000-0000-0000-0000-000000000004", "30000000-0000-0000-0000-000000000003", "50000000-0000-0000-0000-000000000001", "Roads & Footpaths Maintenance (Sim.)"),
    (_u("a0000000-0000-0000-0000-000000000004"), "district.demo@janasetu.local",   "Senthil Demo (District Admin)", "10000000-0000-0000-0000-000000000005", "30000000-0000-0000-0000-000000000003", None,                                     "Coimbatore District (Sim.)"),
    (_u("a0000000-0000-0000-0000-000000000005"), "state.demo@janasetu.local",      "Priya Demo (State Admin)",      "10000000-0000-0000-0000-000000000006", "30000000-0000-0000-0000-000000000002", None,                                     "Tamil Nadu State (Sim.)"),
    (_u("a0000000-0000-0000-0000-000000000006"), "platform.demo@janasetu.local",   "Platform Admin Demo",           "10000000-0000-0000-0000-000000000008", "30000000-0000-0000-0000-000000000001", None,                                     "Platform-wide Governance"),
]


def seed_database(db: Session) -> dict[str, int]:
    """Insert baseline simulated Coimbatore seed data idempotently."""
    # Roles
    role_by_code: dict[str, Role] = {}
    for rid, code, name_en, name_ta, is_gov, desc in ROLE_DATA:
        existing = db.execute(select(Role).where(Role.code == code)).scalar_one_or_none()
        if not existing:
            existing = Role(id=rid, code=code, name_en=name_en, name_ta=name_ta, is_government_role=is_gov, description=desc)
            db.add(existing)
        role_by_code[code] = existing
    db.flush()

    # Permissions
    perm_by_code: dict[str, Permission] = {}
    for pid, code, module, desc in PERMISSION_DATA:
        existing = db.execute(select(Permission).where(Permission.code == code)).scalar_one_or_none()
        if not existing:
            existing = Permission(id=pid, code=code, module=module, description=desc)
            db.add(existing)
        perm_by_code[code] = existing
    db.flush()

    # Role-Permission join
    for role_code, perm_codes in ROLE_PERMISSION_MAP.items():
        role_obj = role_by_code[role_code]
        for perm_code in perm_codes:
            perm_obj = perm_by_code[perm_code]
            exists = db.execute(
                select(RolePermission).where(
                    RolePermission.role_id == role_obj.id,
                    RolePermission.permission_id == perm_obj.id,
                )
            ).scalar_one_or_none()
            if not exists:
                db.add(RolePermission(role_id=role_obj.id, permission_id=perm_obj.id))

    # Government Levels
    for gid, code, name_en, name_ta, tier in GOV_LEVEL_DATA:
        if not db.execute(select(GovernmentLevel).where(GovernmentLevel.code == code)).scalar_one_or_none():
            db.add(GovernmentLevel(id=gid, code=code, name_en=name_en, name_ta=name_ta, tier_order=tier))
    db.flush()

    # Administrative Regions (ordered parents-first)
    for rid, parent_id, rtype, code, name_en, name_ta, lat, lng, is_pilot, is_sim in REGION_DATA:
        if not db.execute(select(AdministrativeRegion).where(AdministrativeRegion.code == code)).scalar_one_or_none():
            db.add(AdministrativeRegion(
                id=rid, parent_region_id=parent_id, region_type=rtype, code=code,
                name_en=name_en, name_ta=name_ta, center_lat=lat, center_lng=lng,
                is_pilot_region=is_pilot, is_simulated=is_sim,
            ))
    db.flush()

    # Local Bodies
    for lid, glid, rid, code, name_en, name_ta in LOCAL_BODY_DATA:
        if not db.execute(select(LocalBody).where(LocalBody.code == code)).scalar_one_or_none():
            db.add(LocalBody(id=lid, government_level_id=glid, region_id=rid, code=code, name_en=name_en, name_ta=name_ta, is_simulated=True))
    db.flush()

    # Departments
    for did, lid, glid, rid, code, name_en, name_ta, contact, sla in DEPARTMENT_DATA:
        if not db.execute(select(Department).where(Department.code == code)).scalar_one_or_none():
            db.add(Department(
                id=did, local_body_id=lid, government_level_id=glid, region_id=rid,
                code=code, name_en=name_en, name_ta=name_ta, contact_label=contact,
                sla_target_hours=sla, is_simulated=True,
            ))
    db.flush()

    # Issue Categories
    for cid, code, name_en, name_ta, desc, sev, sla, icon in CATEGORY_DATA:
        if not db.execute(select(IssueCategory).where(IssueCategory.code == code)).scalar_one_or_none():
            db.add(IssueCategory(
                id=cid, code=code, name_en=name_en, name_ta=name_ta,
                description_en=desc, base_severity=sev, default_sla_hours=sla, icon_key=icon,
            ))
    db.flush()

    # Department Jurisdictions
    for jid, did, cid, rid, lid, asset_class, prio, notes in JURISDICTION_DATA:
        if not db.get(DepartmentJurisdiction, jid):
            db.add(DepartmentJurisdiction(
                id=jid, department_id=did, category_id=cid, region_id=rid,
                local_body_id=lid, asset_class=asset_class, match_priority=prio, notes=notes,
            ))

    # Infrastructure Assets
    for aid, acode, atype, name_en, name_ta, rid, owner_did, lat, lng, cond in ASSET_DATA:
        if not db.execute(select(InfrastructureAsset).where(InfrastructureAsset.asset_code == acode)).scalar_one_or_none():
            db.add(InfrastructureAsset(
                id=aid, asset_code=acode, asset_type=atype, name_en=name_en, name_ta=name_ta,
                region_id=rid, owner_department_id=owner_did, latitude=lat, longitude=lng,
                condition_status=cond, is_simulated=True,
            ))

    # Public Projects
    for pid, pcode, title, desc, rid, did, status, budget, sname, stype in PROJECT_DATA:
        if not db.execute(select(PublicProject).where(PublicProject.project_code == pcode)).scalar_one_or_none():
            db.add(PublicProject(
                id=pid, project_code=pcode, title_en=title, description=desc,
                region_id=rid, department_id=did, status=status,
                estimated_budget_inr=budget, source_name=sname, source_type=stype,
            ))

    # Simulated Demo Users
    for uid, email, full_name, role_id_str, reg_id_str, dept_id_str, _scope in DEMO_USERS:
        if not db.execute(select(User).where(User.email == email)).scalar_one_or_none():
            db.add(User(id=uid, email=email, is_active=True, is_demo_account=True))
            db.flush()
            db.add(UserProfile(
                user_id=uid, full_name=full_name, preferred_language="en",
                home_region_id=_u(reg_id_str), is_verified_demo=True,
            ))
            db.add(UserRole(
                user_id=uid,
                role_id=_u(role_id_str),
                region_id=_u(reg_id_str),
                department_id=_u(dept_id_str) if dept_id_str else None,
                is_active=True,
            ))

    db.commit()

    return {
        "roles": db.query(Role).count(),
        "permissions": db.query(Permission).count(),
        "government_levels": db.query(GovernmentLevel).count(),
        "regions": db.query(AdministrativeRegion).count(),
        "local_bodies": db.query(LocalBody).count(),
        "departments": db.query(Department).count(),
        "categories": db.query(IssueCategory).count(),
        "jurisdiction_rules": db.query(DepartmentJurisdiction).count(),
        "assets": db.query(InfrastructureAsset).count(),
        "public_projects": db.query(PublicProject).count(),
        "demo_users": db.query(User).filter(User.is_demo_account.is_(True)).count(),
    }
