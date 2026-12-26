-- ============================================================================
-- JANASETU (जनसेतु) — Day 3: Simulated Coimbatore Seed Data
-- ============================================================================
-- ALL records below are SIMULATED DEMONSTRATION DATA for academic prototype use.
-- Safe to re-run (uses ON CONFLICT DO NOTHING with deterministic UUIDs).
-- ============================================================================

-- 1. Canonical 8 Roles
INSERT INTO public.roles (id, code, name_en, name_ta, is_government_role, description) VALUES
  ('10000000-0000-0000-0000-000000000001', 'public_visitor',  'Public Visitor', 'பொது பார்வையாளர்', false, 'Unauthenticated visitor viewing anonymised public data'),
  ('10000000-0000-0000-0000-000000000002', 'citizen',         'Registered Citizen', 'பதிவுசெய்யப்பட்ட குடிமகன்', false, 'Resident who reports, tracks, communicates, confirms or disputes issues'),
  ('10000000-0000-0000-0000-000000000003', 'dept_operator',   'Department Operator (Simulated)', 'துறை பணியாளர் (மாதிரி)', true, 'Simulated field/desk staff handling assigned department issues'),
  ('10000000-0000-0000-0000-000000000004', 'dept_supervisor', 'Department Supervisor (Simulated)', 'துறை மேற்பார்வையாளர் (மாதிரி)', true, 'Simulated supervisor managing department queue, assignments and human verification'),
  ('10000000-0000-0000-0000-000000000005', 'district_admin',  'District Administrator (Simulated)', 'மாவட்ட நிர்வாகி (மாதிரி)', true, 'Simulated district-level cross-department coordinator'),
  ('10000000-0000-0000-0000-000000000006', 'state_admin',     'State Administrator (Simulated)', 'மாநில நிர்வாகி (மாதிரி)', true, 'Simulated state-level oversight coordinator'),
  ('10000000-0000-0000-0000-000000000007', 'central_admin',   'Central Administrator (Simulated)', 'மத்திய நிர்வாகி (மாதிரி)', true, 'Simulated central-level agency oversight coordinator'),
  ('10000000-0000-0000-0000-000000000008', 'platform_admin',  'Platform Administrator', 'தள நிர்வாகி', false, 'Technical administrator managing taxonomy, rules, roles and audit visibility')
ON CONFLICT (code) DO NOTHING;

-- 2. Permissions
INSERT INTO public.permissions (id, code, module, description) VALUES
  ('11000000-0000-0000-0000-000000000001', 'public:view',           'transparency', 'View public transparency statistics, map and projects'),
  ('11000000-0000-0000-0000-000000000002', 'issue:create',          'citizen',      'Submit a civic issue report'),
  ('11000000-0000-0000-0000-000000000003', 'issue:view_own',        'citizen',      'View own submitted civic issues and private timeline'),
  ('11000000-0000-0000-0000-000000000004', 'issue:feedback',        'citizen',      'Submit feedback or dispute on eligible issues'),
  ('11000000-0000-0000-0000-000000000005', 'issue:view_queue',      'gov_ops',      'View scoped government issue queue'),
  ('11000000-0000-0000-0000-000000000006', 'issue:assign',          'gov_ops',      'Assign or reassign issues to departments or operators'),
  ('11000000-0000-0000-0000-000000000007', 'issue:update_status',   'gov_ops',      'Update operational status according to lifecycle state machine'),
  ('11000000-0000-0000-0000-000000000008', 'evidence:submit',       'verification', 'Upload resolution evidence for assigned issues'),
  ('11000000-0000-0000-0000-000000000009', 'verification:approve',  'verification', 'Perform human verification of resolution evidence (not own upload)'),
  ('11000000-0000-0000-0000-000000000010', 'issue:reopen',          'verification', 'Reopen disputed issues'),
  ('11000000-0000-0000-0000-000000000011', 'notes:view_internal',   'gov_ops',      'View internal staff notes'),
  ('11000000-0000-0000-0000-000000000012', 'analytics:view_scoped', 'intelligence', 'View scoped operational and civic intelligence analytics'),
  ('11000000-0000-0000-0000-000000000013', 'audit:view_scoped',     'audit',        'View scoped relational audit logs'),
  ('11000000-0000-0000-0000-000000000014', 'taxonomy:manage',       'admin',        'Manage departments, jurisdictions, categories and roles')
ON CONFLICT (code) DO NOTHING;

-- 3. Role -> Permission mappings (matches REQUIREMENTS.md Section 3)
INSERT INTO public.role_permissions (role_id, permission_id)
SELECT r.id, p.id FROM public.roles r JOIN public.permissions p ON (
  (r.code = 'public_visitor'  AND p.code IN ('public:view')) OR
  (r.code = 'citizen'         AND p.code IN ('public:view', 'issue:create', 'issue:view_own', 'issue:feedback')) OR
  (r.code = 'dept_operator'   AND p.code IN ('public:view', 'issue:view_queue', 'issue:update_status', 'evidence:submit', 'notes:view_internal')) OR
  (r.code = 'dept_supervisor' AND p.code IN ('public:view', 'issue:view_queue', 'issue:assign', 'issue:update_status', 'evidence:submit', 'verification:approve', 'issue:reopen', 'notes:view_internal', 'analytics:view_scoped', 'audit:view_scoped')) OR
  (r.code = 'district_admin'  AND p.code IN ('public:view', 'issue:view_queue', 'issue:assign', 'issue:update_status', 'verification:approve', 'issue:reopen', 'notes:view_internal', 'analytics:view_scoped', 'audit:view_scoped')) OR
  (r.code = 'state_admin'     AND p.code IN ('public:view', 'issue:view_queue', 'issue:assign', 'issue:update_status', 'verification:approve', 'issue:reopen', 'notes:view_internal', 'analytics:view_scoped', 'audit:view_scoped')) OR
  (r.code = 'central_admin'   AND p.code IN ('public:view', 'issue:view_queue', 'issue:assign', 'issue:update_status', 'verification:approve', 'issue:reopen', 'notes:view_internal', 'analytics:view_scoped', 'audit:view_scoped')) OR
  (r.code = 'platform_admin'  AND p.code IN ('public:view', 'issue:view_queue', 'issue:assign', 'notes:view_internal', 'analytics:view_scoped', 'audit:view_scoped', 'taxonomy:manage'))
)
ON CONFLICT DO NOTHING;

-- 4. Government Levels (8-tier configurable hierarchy)
INSERT INTO public.government_levels (id, code, name_en, name_ta, tier_order) VALUES
  ('20000000-0000-0000-0000-000000000001', 'central',               'Central Government',       'மத்திய அரசு', 1),
  ('20000000-0000-0000-0000-000000000002', 'state',                 'State Government',         'மாநில அரசு', 2),
  ('20000000-0000-0000-0000-000000000003', 'district',              'District Administration',  'மாவட்ட நிர்வாகம்', 3),
  ('20000000-0000-0000-0000-000000000004', 'municipal_corporation', 'Municipal Corporation',    'மாநகராட்சி', 4),
  ('20000000-0000-0000-0000-000000000005', 'municipality',          'Municipality',             'நகராட்சி', 5),
  ('20000000-0000-0000-0000-000000000006', 'town_panchayat',        'Town Panchayat',           'பேரூராட்சி', 6),
  ('20000000-0000-0000-0000-000000000007', 'village_panchayat',     'Village Panchayat',        'கிராம ஊராட்சி', 7),
  ('20000000-0000-0000-0000-000000000008', 'specialised_agency',    'Specialised Agency',       'சிறப்பு முகமை', 8)
ON CONFLICT (code) DO NOTHING;

-- 5. Administrative Regions (Nationwide-ready tree centred on Coimbatore pilot)
INSERT INTO public.administrative_regions (id, parent_region_id, region_type, code, name_en, name_ta, center_lat, center_lng, is_pilot_region, is_simulated) VALUES
  ('30000000-0000-0000-0000-000000000001', NULL,                                   'country',  'IN',              'India',                      'இந்தியா',              20.593700, 78.962900, false, false),
  ('30000000-0000-0000-0000-000000000002', '30000000-0000-0000-0000-000000000001', 'state',    'IN-TN',           'Tamil Nadu',                 'தமிழ்நாடு',           11.127100, 78.656900, false, false),
  ('30000000-0000-0000-0000-000000000003', '30000000-0000-0000-0000-000000000002', 'district', 'IN-TN-CBE',       'Coimbatore District (Pilot)','கோயம்புத்தூர் மாவட்டம்', 11.016800, 76.955800, true,  true),
  ('30000000-0000-0000-0000-000000000004', '30000000-0000-0000-0000-000000000003', 'zone',     'IN-TN-CBE-ZC',    'Central Zone (Simulated)',   'மத்திய மண்டலம்',       11.010200, 76.966000, true,  true),
  ('30000000-0000-0000-0000-000000000005', '30000000-0000-0000-0000-000000000003', 'zone',     'IN-TN-CBE-ZN',    'North Zone (Simulated)',     'வடக்கு மண்டலம்',       11.045000, 76.960000, true,  true),
  ('30000000-0000-0000-0000-000000000006', '30000000-0000-0000-0000-000000000003', 'zone',     'IN-TN-CBE-ZS',    'South Zone (Simulated)',     'தெற்கு மண்டலம்',       10.975000, 76.968000, true,  true),
  ('30000000-0000-0000-0000-000000000007', '30000000-0000-0000-0000-000000000004', 'ward',     'IN-TN-CBE-W01',   'Gandhipuram Ward (Sim.)',    'காந்திபுரம் வார்டு',    11.016800, 76.967400, true,  true),
  ('30000000-0000-0000-0000-000000000008', '30000000-0000-0000-0000-000000000004', 'ward',     'IN-TN-CBE-W02',   'RS Puram Ward (Sim.)',       'ஆர்.எஸ். புரம் வார்டு', 11.007900, 76.951000, true,  true),
  ('30000000-0000-0000-0000-000000000009', '30000000-0000-0000-0000-000000000005', 'ward',     'IN-TN-CBE-W03',   'Peelamedu Ward (Sim.)',      'பீளமேடு வார்டு',        11.024900, 77.002800, true,  true),
  ('30000000-0000-0000-0000-000000000010', '30000000-0000-0000-0000-000000000006', 'ward',     'IN-TN-CBE-W04',   'Singanallur Ward (Sim.)',    'சிங்காநல்லூர் வார்டு',  10.998500, 77.026500, true,  true)
ON CONFLICT (code) DO NOTHING;

-- 6. Simulated Local Bodies / Agencies
INSERT INTO public.local_bodies (id, government_level_id, region_id, code, name_en, name_ta, is_simulated) VALUES
  ('40000000-0000-0000-0000-000000000001', '20000000-0000-0000-0000-000000000004', '30000000-0000-0000-0000-000000000003', 'SIM-CCMC',       'Coimbatore Urban Local Body (Simulated)',        'கோவை நகர்ப்புற உள்ளாட்சி (மாதிரி)', true),
  ('40000000-0000-0000-0000-000000000002', '20000000-0000-0000-0000-000000000002', '30000000-0000-0000-0000-000000000002', 'SIM-TN-HWY',     'State Highway Coordination Body (Simulated)',    'மாநில நெடுஞ்சாலை ஒருங்கிணைப்பு (மாதிரி)', true),
  ('40000000-0000-0000-0000-000000000003', '20000000-0000-0000-0000-000000000001', '30000000-0000-0000-0000-000000000001', 'SIM-NAT-HWY',    'National Highway Corridor Body (Simulated)',     'தேசிய நெடுஞ்சாலை ஒருங்கிணைப்பு (மாதிரி)', true),
  ('40000000-0000-0000-0000-000000000004', '20000000-0000-0000-0000-000000000008', '30000000-0000-0000-0000-000000000003', 'SIM-WATER-UTIL', 'Coimbatore Water Utility Cell (Simulated)',      'குடிநீர் சேவை பிரிவு (மாதிரி)', true)
ON CONFLICT (code) DO NOTHING;

-- 7. Simulated Departments (local, state, central, specialised)
INSERT INTO public.departments (id, local_body_id, government_level_id, region_id, code, name_en, name_ta, contact_label, sla_target_hours, is_simulated) VALUES
  ('50000000-0000-0000-0000-000000000001', '40000000-0000-0000-0000-000000000001', '20000000-0000-0000-0000-000000000004', '30000000-0000-0000-0000-000000000003', 'SIM-CBE-ROADS',    'Roads & Footpaths Maintenance (Simulated)',     'சாலை மற்றும் நடைபாதை பராமரிப்பு (மாதிரி)', 'Simulated Local Roads Desk', 72, true),
  ('50000000-0000-0000-0000-000000000002', '40000000-0000-0000-0000-000000000002', '20000000-0000-0000-0000-000000000002', '30000000-0000-0000-0000-000000000002', 'SIM-TN-SH-COORD',  'State Highway Coordination (Simulated)',        'மாநில நெடுஞ்சாலை பிரிவு (மாதிரி)', 'Simulated State Highway Desk', 96, true),
  ('50000000-0000-0000-0000-000000000003', '40000000-0000-0000-0000-000000000003', '20000000-0000-0000-0000-000000000001', '30000000-0000-0000-0000-000000000001', 'SIM-IN-NH-COORD',  'National Highway Coordination (Simulated)',     'தேசிய நெடுஞ்சாலை பிரிவு (மாதிரி)', 'Simulated National Highway Desk', 120, true),
  ('50000000-0000-0000-0000-000000000004', '40000000-0000-0000-0000-000000000004', '20000000-0000-0000-0000-000000000008', '30000000-0000-0000-0000-000000000003', 'SIM-CBE-WATER',    'Water Supply & Sewerage (Simulated)',           'குடிநீர் மற்றும் கழிவுநீர் (மாதிரி)', 'Simulated Water Utility Desk', 48, true),
  ('50000000-0000-0000-0000-000000000005', '40000000-0000-0000-0000-000000000001', '20000000-0000-0000-0000-000000000004', '30000000-0000-0000-0000-000000000003', 'SIM-CBE-DRAIN',    'Stormwater Drainage (Simulated)',               'மழைநீர் வடிகால் (மாதிரி)', 'Simulated Drainage Desk', 48, true),
  ('50000000-0000-0000-0000-000000000006', '40000000-0000-0000-0000-000000000001', '20000000-0000-0000-0000-000000000004', '30000000-0000-0000-0000-000000000003', 'SIM-CBE-LIGHT',    'Street Lighting & Electrical (Simulated)',      'தெருவிளக்கு மற்றும் மின்சாரம் (மாதிரி)', 'Simulated Lighting Desk', 36, true),
  ('50000000-0000-0000-0000-000000000007', '40000000-0000-0000-0000-000000000001', '20000000-0000-0000-0000-000000000004', '30000000-0000-0000-0000-000000000003', 'SIM-CBE-WASTE',    'Solid Waste Management (Simulated)',            'திடக்கழிவு மேலாண்மை (மாதிரி)', 'Simulated Sanitation Desk', 24, true),
  ('50000000-0000-0000-0000-000000000008', '40000000-0000-0000-0000-000000000001', '20000000-0000-0000-0000-000000000004', '30000000-0000-0000-0000-000000000003', 'SIM-CBE-FACILITY', 'Public Facilities & Parks (Simulated)',         'பொது வசதிகள் மற்றும் பூங்காக்கள் (மாதிரி)', 'Simulated Facilities Desk', 72, true)
ON CONFLICT (code) DO NOTHING;

-- 8. Canonical 8 Issue Categories
INSERT INTO public.issue_categories (id, code, name_en, name_ta, description_en, base_severity, default_sla_hours, icon_key) VALUES
  ('60000000-0000-0000-0000-000000000001', 'roads_potholes',    'Damaged Roads & Potholes',       'சாலை சேதம் மற்றும் பள்ளங்கள்', 'Surface damage, potholes, broken footpaths and kerb issues.', 3, 72, 'road'),
  ('60000000-0000-0000-0000-000000000002', 'drainage_sewage',   'Drainage & Sewage Problems',     'வடிகால் மற்றும் கழிவுநீர்', 'Blocked stormwater drains, sewage overflow and missing drain covers.', 3, 48, 'waves'),
  ('60000000-0000-0000-0000-000000000003', 'water_supply',      'Water Supply Interruptions',     'குடிநீர் விநியோகத் தடை', 'Pipeline leaks, low pressure, irregular supply or contamination concerns.', 4, 48, 'droplet'),
  ('60000000-0000-0000-0000-000000000004', 'streetlights',      'Streetlight Failures',           'தெருவிளக்கு பழுது', 'Non-functioning, flickering or damaged public streetlamps.', 2, 36, 'lamp'),
  ('60000000-0000-0000-0000-000000000005', 'waste_management',  'Waste Management Issues',        'கழிவு மேலாண்மை', 'Missed collection, overflowing bins or unauthorised dumping spots.', 2, 24, 'trash'),
  ('60000000-0000-0000-0000-000000000006', 'public_facilities', 'Public Facility Maintenance',    'பொது வசதி பராமரிப்பு', 'Maintenance needs in parks, bus shelters, public toilets and community halls.', 2, 72, 'building'),
  ('60000000-0000-0000-0000-000000000007', 'blocked_roads',     'Blocked Roads',                  'சாலை தடைகள்', 'Fallen branches, debris or non-emergency obstructions reducing road access.', 3, 24, 'ban'),
  ('60000000-0000-0000-0000-000000000008', 'civic_disruptions', 'Non-Emergency Civic Disruptions','அவசரமற்ற குடிமக்கள் இடையூறுகள்', 'General non-emergency public infrastructure disruptions needing coordination.', 2, 72, 'alert')
ON CONFLICT (code) DO NOTHING;

-- 9. Configurable Department Jurisdiction Routing Rules
INSERT INTO public.department_jurisdictions (id, department_id, category_id, region_id, local_body_id, asset_class, match_priority, notes) VALUES
  ('70000000-0000-0000-0000-000000000001', '50000000-0000-0000-0000-000000000001', '60000000-0000-0000-0000-000000000001', '30000000-0000-0000-0000-000000000003', '40000000-0000-0000-0000-000000000001', 'local_road',       100, 'Default local street potholes route to simulated Urban Local Body Roads'),
  ('70000000-0000-0000-0000-000000000002', '50000000-0000-0000-0000-000000000002', '60000000-0000-0000-0000-000000000001', '30000000-0000-0000-0000-000000000003', '40000000-0000-0000-0000-000000000002', 'state_highway',    200, 'State highway road issues route to simulated State Highway Coordination'),
  ('70000000-0000-0000-0000-000000000003', '50000000-0000-0000-0000-000000000003', '60000000-0000-0000-0000-000000000001', '30000000-0000-0000-0000-000000000003', '40000000-0000-0000-0000-000000000003', 'national_highway', 300, 'National highway bypass issues route to simulated Central Highway Coordination'),
  ('70000000-0000-0000-0000-000000000004', '50000000-0000-0000-0000-000000000005', '60000000-0000-0000-0000-000000000002', '30000000-0000-0000-0000-000000000003', '40000000-0000-0000-0000-000000000001', 'storm_drain',      100, 'Drainage issues route to simulated Stormwater Drainage department'),
  ('70000000-0000-0000-0000-000000000005', '50000000-0000-0000-0000-000000000004', '60000000-0000-0000-0000-000000000003', '30000000-0000-0000-0000-000000000003', '40000000-0000-0000-0000-000000000004', 'water_pipeline',   100, 'Water supply issues route to simulated Water Utility Cell'),
  ('70000000-0000-0000-0000-000000000006', '50000000-0000-0000-0000-000000000006', '60000000-0000-0000-0000-000000000004', '30000000-0000-0000-0000-000000000003', '40000000-0000-0000-0000-000000000001', 'streetlight_zone', 100, 'Streetlight failures route to simulated Electrical & Lighting'),
  ('70000000-0000-0000-0000-000000000007', '50000000-0000-0000-0000-000000000007', '60000000-0000-0000-0000-000000000005', '30000000-0000-0000-0000-000000000003', '40000000-0000-0000-0000-000000000001', 'waste_point',      100, 'Waste issues route to simulated Solid Waste Management'),
  ('70000000-0000-0000-0000-000000000008', '50000000-0000-0000-0000-000000000008', '60000000-0000-0000-0000-000000000006', '30000000-0000-0000-0000-000000000003', '40000000-0000-0000-0000-000000000001', 'public_facility',  100, 'Facility maintenance routes to simulated Public Facilities & Parks'),
  ('70000000-0000-0000-0000-000000000009', '50000000-0000-0000-0000-000000000001', '60000000-0000-0000-0000-000000000007', '30000000-0000-0000-0000-000000000003', '40000000-0000-0000-0000-000000000001', 'local_road',       100, 'Blocked local roads route to simulated Roads & Footpaths'),
  ('70000000-0000-0000-0000-000000000010', '50000000-0000-0000-0000-000000000008', '60000000-0000-0000-0000-000000000008', '30000000-0000-0000-0000-000000000003', '40000000-0000-0000-0000-000000000001', NULL,                50, 'Fallback general civic disruption triage')
ON CONFLICT DO NOTHING;

-- 10. Sample Simulated Infrastructure Assets (Coimbatore pilot approx. demo coords)
INSERT INTO public.infrastructure_assets (id, asset_code, asset_type, name_en, name_ta, region_id, owner_department_id, latitude, longitude, condition_status, is_simulated) VALUES
  ('80000000-0000-0000-0000-000000000001', 'SIM-RD-CBE-001', 'local_road',       'Cross Cut Road Stretch (Simulated)',       'கிராஸ் கட் சாலை (மாதிரி)',      '30000000-0000-0000-0000-000000000007', '50000000-0000-0000-0000-000000000001', 11.018300, 76.968800, 'needs_attention', true),
  ('80000000-0000-0000-0000-000000000002', 'SIM-SH-CBE-001', 'state_highway',    'Avinashi Corridor Segment (Simulated)',    'அவிநாசி சாலை பகுதி (மாதிரி)',   '30000000-0000-0000-0000-000000000009', '50000000-0000-0000-0000-000000000002', 11.024100, 77.001200, 'fair',            true),
  ('80000000-0000-0000-0000-000000000003', 'SIM-NH-CBE-001', 'national_highway', 'Bypass Corridor Node (Simulated)',         'புறவழிச்சாலை முனை (மாதிரி)',    '30000000-0000-0000-0000-000000000010', '50000000-0000-0000-0000-000000000003', 10.996000, 77.032000, 'fair',            true),
  ('80000000-0000-0000-0000-000000000004', 'SIM-DR-CBE-001', 'storm_drain',      'RS Puram West Drain Line (Simulated)',     'ஆர்.எஸ்.புரம் வடிகால் (மாதிரி)','30000000-0000-0000-0000-000000000008', '50000000-0000-0000-0000-000000000005', 11.007400, 76.949800, 'needs_attention', true),
  ('80000000-0000-0000-0000-000000000005', 'SIM-WT-CBE-001', 'water_pipeline',   'Gandhipuram Feeder Line (Simulated)',      'காந்திபுரம் குழாய் (மாதிரி)',    '30000000-0000-0000-0000-000000000007', '50000000-0000-0000-0000-000000000004', 11.015900, 76.966500, 'good',            true),
  ('80000000-0000-0000-0000-000000000006', 'SIM-LT-CBE-001', 'streetlight_zone', 'Peelamedu School Zone Lamps (Simulated)',  'பீளமேடு விளக்கு மண்டலம்',       '30000000-0000-0000-0000-000000000009', '50000000-0000-0000-0000-000000000006', 11.026200, 77.005100, 'fair',            true)
ON CONFLICT (asset_code) DO NOTHING;

-- 11. Simulated Public Projects (with explicit source attribution)
INSERT INTO public.public_projects (id, project_code, title_en, title_ta, description, region_id, department_id, status, estimated_budget_inr, source_name, source_type) VALUES
  ('90000000-0000-0000-0000-000000000001', 'SIM-PRJ-2026-01', 'Smart LED Streetlight Retrofit (Ward W01 Demo)', 'தெருவிளக்கு LED மேம்பாடு (மாதிரி)', 'Simulated pilot record representing phased LED retrofit across interior streets in Gandhipuram Ward.', '30000000-0000-0000-0000-000000000007', '50000000-0000-0000-0000-000000000006', 'in_progress', 4500000.00, 'JanaSetu Simulated Pilot Dataset', 'simulated'),
  ('90000000-0000-0000-0000-000000000002', 'SIM-PRJ-2026-02', 'Stormwater Drain Desilting Phase (Ward W02 Demo)', 'மழைநீர் வடிகால் தூர்வாரும் பணி (மாதிரி)', 'Simulated pre-monsoon drainage maintenance entry demonstrating transparency attribution.', '30000000-0000-0000-0000-000000000008', '50000000-0000-0000-0000-000000000005', 'planned', 2800000.00, 'JanaSetu Simulated Pilot Dataset', 'simulated'),
  ('90000000-0000-0000-0000-000000000003', 'SIM-PRJ-2026-03', 'Footpath Accessibility Upgrade (Ward W03 Demo)', 'நடைபாதை அணுகல் மேம்பாடு (மாதிரி)', 'Simulated pedestrian ramp and resurfacing sample record for demonstration.', '30000000-0000-0000-0000-000000000009', '50000000-0000-0000-0000-000000000001', 'completed', 1900000.00, 'JanaSetu Simulated Pilot Dataset', 'simulated'),
  ('90000000-0000-0000-0000-000000000004', 'SIM-PRJ-2026-04', 'State Highway Signage Audit (Corridor Demo)', 'மாநில நெடுஞ்சாலை பலகை ஆய்வு (மாதிரி)', 'Simulated state-level road safety signage project record highlighting multi-level jurisdiction.', '30000000-0000-0000-0000-000000000003', '50000000-0000-0000-0000-000000000002', 'in_progress', 6200000.00, 'JanaSetu Simulated Pilot Dataset', 'simulated')
ON CONFLICT (project_code) DO NOTHING;

-- 12. Simulated Demo Users (explicitly marked is_demo_account = true)
INSERT INTO public.users (id, email, is_active, is_demo_account) VALUES
  ('a0000000-0000-0000-0000-000000000001', 'citizen.demo@janasetu.local',    true, true),
  ('a0000000-0000-0000-0000-000000000002', 'operator.demo@janasetu.local',   true, true),
  ('a0000000-0000-0000-0000-000000000003', 'supervisor.demo@janasetu.local', true, true),
  ('a0000000-0000-0000-0000-000000000004', 'district.demo@janasetu.local',   true, true),
  ('a0000000-0000-0000-0000-000000000005', 'state.demo@janasetu.local',      true, true),
  ('a0000000-0000-0000-0000-000000000006', 'platform.demo@janasetu.local',   true, true)
ON CONFLICT (email) DO NOTHING;

INSERT INTO public.user_profiles (user_id, full_name, preferred_language, home_region_id, is_verified_demo) VALUES
  ('a0000000-0000-0000-0000-000000000001', 'Ananya Demo (Citizen)',              'en', '30000000-0000-0000-0000-000000000007', true),
  ('a0000000-0000-0000-0000-000000000002', 'Karthik Demo (Roads Operator)',      'en', '30000000-0000-0000-0000-000000000003', true),
  ('a0000000-0000-0000-0000-000000000003', 'Meera Demo (Roads Supervisor)',      'en', '30000000-0000-0000-0000-000000000003', true),
  ('a0000000-0000-0000-0000-000000000004', 'Senthil Demo (District Admin)',      'en', '30000000-0000-0000-0000-000000000003', true),
  ('a0000000-0000-0000-0000-000000000005', 'Priya Demo (State Admin)',           'en', '30000000-0000-0000-0000-000000000002', true),
  ('a0000000-0000-0000-0000-000000000006', 'Platform Admin Demo',                'en', '30000000-0000-0000-0000-000000000001', true)
ON CONFLICT (user_id) DO NOTHING;

INSERT INTO public.user_roles (id, user_id, role_id, region_id, department_id, is_active) VALUES
  ('b0000000-0000-0000-0000-000000000001', 'a0000000-0000-0000-0000-000000000001', '10000000-0000-0000-0000-000000000002', '30000000-0000-0000-0000-000000000007', NULL, true),
  ('b0000000-0000-0000-0000-000000000002', 'a0000000-0000-0000-0000-000000000002', '10000000-0000-0000-0000-000000000003', '30000000-0000-0000-0000-000000000003', '50000000-0000-0000-0000-000000000001', true),
  ('b0000000-0000-0000-0000-000000000003', 'a0000000-0000-0000-0000-000000000003', '10000000-0000-0000-0000-000000000004', '30000000-0000-0000-0000-000000000003', '50000000-0000-0000-0000-000000000001', true),
  ('b0000000-0000-0000-0000-000000000004', 'a0000000-0000-0000-0000-000000000004', '10000000-0000-0000-0000-000000000005', '30000000-0000-0000-0000-000000000003', NULL, true),
  ('b0000000-0000-0000-0000-000000000005', 'a0000000-0000-0000-0000-000000000005', '10000000-0000-0000-0000-000000000006', '30000000-0000-0000-0000-000000000002', NULL, true),
  ('b0000000-0000-0000-0000-000000000006', 'a0000000-0000-0000-0000-000000000006', '10000000-0000-0000-0000-000000000008', '30000000-0000-0000-0000-000000000001', NULL, true)
ON CONFLICT DO NOTHING;
