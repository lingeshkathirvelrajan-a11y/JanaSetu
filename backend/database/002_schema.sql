-- ============================================================================
-- JANASETU (जनसेतु) — Day 3: Relational PostgreSQL Schema
-- ============================================================================
-- Authoritative source: DATABASE_DESIGN.md
-- Contains all 24 core entities + 3 supporting junction/relation tables (27 total).
-- Compatible with Supabase PostgreSQL 15+ (PostGIS NOT required as baseline).
-- ============================================================================

-- `gen_random_uuid()` is built into PostgreSQL 13+ on Supabase.
-- Install `pgcrypto` explicitly in the `extensions` schema (never `public`)
-- so it stays isolated from any public-schema DDL event triggers.
CREATE EXTENSION IF NOT EXISTS pgcrypto WITH SCHEMA extensions;

-- Helper trigger function for updated_at maintenance (pinned search_path for Supabase linter safety)
CREATE OR REPLACE FUNCTION public.set_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
SET search_path = pg_catalog, public
AS $$
BEGIN
  NEW.updated_at = now();
  RETURN NEW;
END;
$$;

-- ============================================================================
-- GROUP 1: IDENTITY & ACCESS CONTROL
-- ============================================================================

-- 1. users (mirrors Supabase auth.users.id cleanly inside public schema)
CREATE TABLE IF NOT EXISTS public.users (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  email           VARCHAR(255) NOT NULL UNIQUE,
  is_active       BOOLEAN NOT NULL DEFAULT true,
  is_demo_account BOOLEAN NOT NULL DEFAULT false,
  last_login_at   TIMESTAMPTZ NULL,
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 3. roles (created before user_roles / role_permissions)
CREATE TABLE IF NOT EXISTS public.roles (
  id                 UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  code               VARCHAR(40) NOT NULL UNIQUE CHECK (code IN (
                       'public_visitor', 'citizen', 'dept_operator', 'dept_supervisor',
                       'district_admin', 'state_admin', 'central_admin', 'platform_admin'
                     )),
  name_en            VARCHAR(100) NOT NULL,
  name_ta            VARCHAR(100) NULL,
  is_government_role BOOLEAN NOT NULL DEFAULT false,
  description        TEXT NULL
);

-- 4. permissions
CREATE TABLE IF NOT EXISTS public.permissions (
  id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  code        VARCHAR(80) NOT NULL UNIQUE,
  module      VARCHAR(40) NOT NULL,
  description TEXT NULL
);

-- Supporting Join Table A: role_permissions
CREATE TABLE IF NOT EXISTS public.role_permissions (
  role_id       UUID NOT NULL REFERENCES public.roles(id) ON DELETE CASCADE,
  permission_id UUID NOT NULL REFERENCES public.permissions(id) ON DELETE CASCADE,
  PRIMARY KEY (role_id, permission_id)
);

-- ============================================================================
-- GROUP 2: ADMINISTRATIVE HIERARCHY & ROUTING
-- ============================================================================

-- 5. government_levels
CREATE TABLE IF NOT EXISTS public.government_levels (
  id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  code       VARCHAR(40) NOT NULL UNIQUE CHECK (code IN (
               'central', 'state', 'district', 'municipal_corporation',
               'municipality', 'town_panchayat', 'village_panchayat', 'specialised_agency'
             )),
  name_en    VARCHAR(100) NOT NULL,
  name_ta    VARCHAR(100) NULL,
  tier_order SMALLINT NOT NULL CHECK (tier_order BETWEEN 1 AND 10)
);

-- 6. administrative_regions (self-referencing nationwide tree)
CREATE TABLE IF NOT EXISTS public.administrative_regions (
  id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  parent_region_id UUID NULL REFERENCES public.administrative_regions(id) ON DELETE RESTRICT,
  region_type      VARCHAR(30) NOT NULL CHECK (region_type IN (
                     'country', 'state', 'district', 'zone', 'ward', 'town', 'village'
                   )),
  code             VARCHAR(40) NOT NULL UNIQUE,
  name_en          VARCHAR(150) NOT NULL,
  name_ta          VARCHAR(150) NULL,
  center_lat       NUMERIC(9,6) NULL CHECK (center_lat IS NULL OR center_lat BETWEEN -90 AND 90),
  center_lng       NUMERIC(9,6) NULL CHECK (center_lng IS NULL OR center_lng BETWEEN -180 AND 180),
  is_pilot_region  BOOLEAN NOT NULL DEFAULT false,
  is_simulated     BOOLEAN NOT NULL DEFAULT true,
  created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_regions_parent ON public.administrative_regions(parent_region_id);
CREATE INDEX IF NOT EXISTS idx_regions_type ON public.administrative_regions(region_type);

-- 2. user_profiles (depends on users & administrative_regions)
CREATE TABLE IF NOT EXISTS public.user_profiles (
  user_id            UUID PRIMARY KEY REFERENCES public.users(id) ON DELETE CASCADE,
  full_name          VARCHAR(150) NOT NULL,
  phone              VARCHAR(20) NULL,
  preferred_language VARCHAR(10) NOT NULL DEFAULT 'en' CHECK (preferred_language IN ('en', 'ta')),
  home_region_id     UUID NULL REFERENCES public.administrative_regions(id) ON DELETE SET NULL,
  avatar_url         TEXT NULL,
  is_verified_demo   BOOLEAN NOT NULL DEFAULT false,
  created_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at         TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 7. local_bodies
CREATE TABLE IF NOT EXISTS public.local_bodies (
  id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  government_level_id UUID NOT NULL REFERENCES public.government_levels(id) ON DELETE RESTRICT,
  region_id           UUID NOT NULL REFERENCES public.administrative_regions(id) ON DELETE RESTRICT,
  code                VARCHAR(50) NOT NULL UNIQUE,
  name_en             VARCHAR(200) NOT NULL,
  name_ta             VARCHAR(200) NULL,
  is_simulated        BOOLEAN NOT NULL DEFAULT true,
  is_active           BOOLEAN NOT NULL DEFAULT true,
  created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 8. departments
CREATE TABLE IF NOT EXISTS public.departments (
  id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  local_body_id       UUID NULL REFERENCES public.local_bodies(id) ON DELETE SET NULL,
  government_level_id UUID NOT NULL REFERENCES public.government_levels(id) ON DELETE RESTRICT,
  region_id           UUID NOT NULL REFERENCES public.administrative_regions(id) ON DELETE RESTRICT,
  code                VARCHAR(50) NOT NULL UNIQUE,
  name_en             VARCHAR(200) NOT NULL,
  name_ta             VARCHAR(200) NULL,
  contact_label       VARCHAR(150) NULL,
  sla_target_hours    INTEGER NOT NULL DEFAULT 72 CHECK (sla_target_hours > 0),
  is_simulated        BOOLEAN NOT NULL DEFAULT true,
  is_active           BOOLEAN NOT NULL DEFAULT true,
  created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_departments_region_level ON public.departments(region_id, government_level_id);
CREATE INDEX IF NOT EXISTS idx_departments_local_body ON public.departments(local_body_id);

-- Supporting Join Table B: user_roles (scoped role assignments)
CREATE TABLE IF NOT EXISTS public.user_roles (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id       UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
  role_id       UUID NOT NULL REFERENCES public.roles(id) ON DELETE RESTRICT,
  region_id     UUID NULL REFERENCES public.administrative_regions(id) ON DELETE SET NULL,
  department_id UUID NULL REFERENCES public.departments(id) ON DELETE SET NULL,
  is_active     BOOLEAN NOT NULL DEFAULT true,
  granted_by    UUID NULL REFERENCES public.users(id) ON DELETE SET NULL,
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_user_roles_active_scope
  ON public.user_roles (
    user_id,
    role_id,
    COALESCE(region_id, '00000000-0000-0000-0000-000000000000'::uuid),
    COALESCE(department_id, '00000000-0000-0000-0000-000000000000'::uuid)
  )
  WHERE is_active = true;

-- 10. issue_categories
CREATE TABLE IF NOT EXISTS public.issue_categories (
  id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  code              VARCHAR(40) NOT NULL UNIQUE CHECK (code IN (
                      'roads_potholes', 'drainage_sewage', 'water_supply', 'streetlights',
                      'waste_management', 'public_facilities', 'blocked_roads', 'civic_disruptions'
                    )),
  name_en           VARCHAR(120) NOT NULL,
  name_ta           VARCHAR(120) NULL,
  description_en    TEXT NULL,
  base_severity     SMALLINT NOT NULL DEFAULT 2 CHECK (base_severity BETWEEN 1 AND 4),
  default_sla_hours INTEGER NOT NULL DEFAULT 72 CHECK (default_sla_hours > 0),
  icon_key          VARCHAR(40) NULL,
  is_active         BOOLEAN NOT NULL DEFAULT true
);

-- 9. department_jurisdictions (configurable routing engine rules)
CREATE TABLE IF NOT EXISTS public.department_jurisdictions (
  id             UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  department_id  UUID NOT NULL REFERENCES public.departments(id) ON DELETE CASCADE,
  category_id    UUID NOT NULL REFERENCES public.issue_categories(id) ON DELETE RESTRICT,
  region_id      UUID NOT NULL REFERENCES public.administrative_regions(id) ON DELETE RESTRICT,
  local_body_id  UUID NULL REFERENCES public.local_bodies(id) ON DELETE SET NULL,
  asset_class    VARCHAR(50) NULL,
  match_priority SMALLINT NOT NULL DEFAULT 100,
  notes          TEXT NULL,
  is_active      BOOLEAN NOT NULL DEFAULT true,
  created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_jurisdictions_lookup
  ON public.department_jurisdictions(category_id, region_id, is_active, match_priority DESC);

-- 21. infrastructure_assets (referenced by civic_issues)
CREATE TABLE IF NOT EXISTS public.infrastructure_assets (
  id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  asset_code          VARCHAR(50) NOT NULL UNIQUE,
  asset_type          VARCHAR(40) NOT NULL CHECK (asset_type IN (
                        'local_road', 'state_highway', 'national_highway', 'storm_drain',
                        'water_pipeline', 'streetlight_zone', 'waste_point', 'public_facility'
                      )),
  name_en             VARCHAR(160) NOT NULL,
  name_ta             VARCHAR(160) NULL,
  region_id           UUID NOT NULL REFERENCES public.administrative_regions(id) ON DELETE RESTRICT,
  owner_department_id UUID NULL REFERENCES public.departments(id) ON DELETE SET NULL,
  latitude            NUMERIC(9,6) NOT NULL CHECK (latitude BETWEEN -90 AND 90),
  longitude           NUMERIC(9,6) NOT NULL CHECK (longitude BETWEEN -180 AND 180),
  condition_status    VARCHAR(20) NOT NULL DEFAULT 'unknown' CHECK (condition_status IN (
                        'good', 'fair', 'needs_attention', 'unknown'
                      )),
  is_simulated        BOOLEAN NOT NULL DEFAULT true,
  created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_assets_region_type ON public.infrastructure_assets(region_id, asset_type);
CREATE INDEX IF NOT EXISTS idx_assets_owner_dept ON public.infrastructure_assets(owner_department_id);

-- ============================================================================
-- GROUP 3: CORE CIVIC ISSUE LIFECYCLE
-- ============================================================================

-- 11. civic_issues
CREATE TABLE IF NOT EXISTS public.civic_issues (
  id                    UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  reference_code        VARCHAR(30) NOT NULL UNIQUE,
  reporter_id           UUID NOT NULL REFERENCES public.users(id) ON DELETE RESTRICT,
  category_id           UUID NOT NULL REFERENCES public.issue_categories(id) ON DELETE RESTRICT,
  asset_id              UUID NULL REFERENCES public.infrastructure_assets(id) ON DELETE SET NULL,
  region_id             UUID NOT NULL REFERENCES public.administrative_regions(id) ON DELETE RESTRICT,
  local_body_id         UUID NULL REFERENCES public.local_bodies(id) ON DELETE SET NULL,
  current_department_id UUID NULL REFERENCES public.departments(id) ON DELETE SET NULL,
  assigned_operator_id  UUID NULL REFERENCES public.users(id) ON DELETE SET NULL,
  routing_rule_id       UUID NULL REFERENCES public.department_jurisdictions(id) ON DELETE SET NULL,
  asset_class_hint      VARCHAR(50) NULL,
  title                 VARCHAR(160) NOT NULL,
  description           TEXT NOT NULL,
  status                VARCHAR(30) NOT NULL DEFAULT 'submitted' CHECK (status IN (
                          'submitted', 'under_review', 'assigned', 'in_progress',
                          'pending_verification', 'resolved', 'closed',
                          'disputed', 'reopened', 'duplicate', 'rejected'
                        )),
  priority_level        VARCHAR(20) NOT NULL DEFAULT 'medium' CHECK (priority_level IN (
                          'low', 'medium', 'high', 'critical'
                        )),
  priority_score        NUMERIC(5,2) NOT NULL DEFAULT 50.00 CHECK (priority_score BETWEEN 0 AND 100),
  priority_breakdown    JSONB NOT NULL DEFAULT '{}'::jsonb,
  safety_hazard_flag    BOOLEAN NOT NULL DEFAULT false,
  is_public             BOOLEAN NOT NULL DEFAULT true,
  is_demo_data          BOOLEAN NOT NULL DEFAULT false,
  routing_explanation   TEXT NULL,
  duplicate_of_issue_id UUID NULL REFERENCES public.civic_issues(id) ON DELETE SET NULL,
  submitted_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
  resolved_at           TIMESTAMPTZ NULL,
  closed_at             TIMESTAMPTZ NULL,
  created_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at            TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_issues_status_priority ON public.civic_issues(status, priority_level);
CREATE INDEX IF NOT EXISTS idx_issues_dept_status ON public.civic_issues(current_department_id, status);
CREATE INDEX IF NOT EXISTS idx_issues_region_cat_date ON public.civic_issues(region_id, category_id, submitted_at DESC);
CREATE INDEX IF NOT EXISTS idx_issues_reporter_date ON public.civic_issues(reporter_id, submitted_at DESC);
CREATE INDEX IF NOT EXISTS idx_issues_operator_status ON public.civic_issues(assigned_operator_id, status);

-- 12. issue_locations (privacy-separated exact vs public rounded coords)
CREATE TABLE IF NOT EXISTS public.issue_locations (
  issue_id        UUID PRIMARY KEY REFERENCES public.civic_issues(id) ON DELETE CASCADE,
  latitude        NUMERIC(9,6) NOT NULL CHECK (latitude BETWEEN -90 AND 90),
  longitude       NUMERIC(9,6) NOT NULL CHECK (longitude BETWEEN -180 AND 180),
  public_lat      NUMERIC(7,3) NOT NULL CHECK (public_lat BETWEEN -90 AND 90),
  public_lng      NUMERIC(7,3) NOT NULL CHECK (public_lng BETWEEN -180 AND 180),
  address_text    VARCHAR(255) NULL,
  landmark_text   VARCHAR(160) NULL,
  ward_label      VARCHAR(80) NULL,
  location_source VARCHAR(30) NOT NULL DEFAULT 'map_pin' CHECK (location_source IN (
                    'map_pin', 'browser_gps', 'manual'
                  ))
);
CREATE INDEX IF NOT EXISTS idx_issue_locations_exact ON public.issue_locations(latitude, longitude);
CREATE INDEX IF NOT EXISTS idx_issue_locations_public ON public.issue_locations(public_lat, public_lng);

-- 13. issue_attachments
CREATE TABLE IF NOT EXISTS public.issue_attachments (
  id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  issue_id            UUID NOT NULL REFERENCES public.civic_issues(id) ON DELETE CASCADE,
  uploaded_by         UUID NOT NULL REFERENCES public.users(id) ON DELETE RESTRICT,
  storage_bucket      VARCHAR(60) NOT NULL,
  storage_path        TEXT NOT NULL UNIQUE,
  mime_type           VARCHAR(60) NOT NULL,
  file_size_bytes     INTEGER NOT NULL CHECK (file_size_bytes > 0),
  sha256_hash         CHAR(64) NOT NULL,
  width_px            INTEGER NULL,
  height_px           INTEGER NULL,
  exif_metadata       JSONB NULL,
  quality_signals     JSONB NULL,
  is_public_permitted BOOLEAN NOT NULL DEFAULT false,
  created_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_attachments_issue ON public.issue_attachments(issue_id);
CREATE INDEX IF NOT EXISTS idx_attachments_hash ON public.issue_attachments(sha256_hash);

-- 14. issue_assignments
CREATE TABLE IF NOT EXISTS public.issue_assignments (
  id                 UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  issue_id           UUID NOT NULL REFERENCES public.civic_issues(id) ON DELETE CASCADE,
  from_department_id UUID NULL REFERENCES public.departments(id) ON DELETE SET NULL,
  to_department_id   UUID NOT NULL REFERENCES public.departments(id) ON DELETE RESTRICT,
  from_operator_id   UUID NULL REFERENCES public.users(id) ON DELETE SET NULL,
  to_operator_id     UUID NULL REFERENCES public.users(id) ON DELETE SET NULL,
  assigned_by        UUID NULL REFERENCES public.users(id) ON DELETE SET NULL,
  assignment_type    VARCHAR(20) NOT NULL CHECK (assignment_type IN (
                       'auto_route', 'manual_assign', 'reassignment', 'escalation'
                     )),
  reason             TEXT NULL,
  created_at         TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_assignments_issue_date ON public.issue_assignments(issue_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_assignments_to_op ON public.issue_assignments(to_operator_id);

-- 15. issue_status_history
CREATE TABLE IF NOT EXISTS public.issue_status_history (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  issue_id      UUID NOT NULL REFERENCES public.civic_issues(id) ON DELETE CASCADE,
  from_status   VARCHAR(30) NULL,
  to_status     VARCHAR(30) NOT NULL,
  changed_by    UUID NULL REFERENCES public.users(id) ON DELETE SET NULL,
  public_note   TEXT NULL,
  internal_note TEXT NULL,
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_status_history_issue_date ON public.issue_status_history(issue_id, created_at ASC);

-- 16. issue_communications
CREATE TABLE IF NOT EXISTS public.issue_communications (
  id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  issue_id          UUID NOT NULL REFERENCES public.civic_issues(id) ON DELETE CASCADE,
  sender_id         UUID NOT NULL REFERENCES public.users(id) ON DELETE RESTRICT,
  sender_role_label VARCHAR(60) NOT NULL,
  message_text      TEXT NOT NULL,
  is_internal       BOOLEAN NOT NULL DEFAULT false,
  created_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_communications_issue_date ON public.issue_communications(issue_id, created_at ASC);

-- Supporting Join Table C: issue_relations (duplicate / related / recurring links)
CREATE TABLE IF NOT EXISTS public.issue_relations (
  id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  source_issue_id  UUID NOT NULL REFERENCES public.civic_issues(id) ON DELETE CASCADE,
  related_issue_id UUID NOT NULL REFERENCES public.civic_issues(id) ON DELETE CASCADE,
  relation_type    VARCHAR(20) NOT NULL CHECK (relation_type IN ('duplicate_of', 'related_to', 'recurring_near')),
  similarity_score NUMERIC(4,3) NULL CHECK (similarity_score IS NULL OR similarity_score BETWEEN 0 AND 1),
  distance_meters  NUMERIC(8,2) NULL CHECK (distance_meters IS NULL OR distance_meters >= 0),
  status           VARCHAR(20) NOT NULL DEFAULT 'suggested' CHECK (status IN ('suggested', 'confirmed', 'dismissed')),
  reviewed_by      UUID NULL REFERENCES public.users(id) ON DELETE SET NULL,
  created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  CONSTRAINT chk_issue_relation_not_self CHECK (source_issue_id <> related_issue_id),
  CONSTRAINT uq_issue_relation UNIQUE (source_issue_id, related_issue_id, relation_type)
);

-- ============================================================================
-- GROUP 4: VERIFICATION, FEEDBACK & ACCOUNTABILITY
-- ============================================================================

-- 17. resolution_evidence
CREATE TABLE IF NOT EXISTS public.resolution_evidence (
  id                   UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  issue_id             UUID NOT NULL REFERENCES public.civic_issues(id) ON DELETE CASCADE,
  submitted_by         UUID NOT NULL REFERENCES public.users(id) ON DELETE RESTRICT,
  storage_bucket       VARCHAR(60) NOT NULL,
  storage_path         TEXT NOT NULL UNIQUE,
  mime_type            VARCHAR(60) NOT NULL,
  file_size_bytes      INTEGER NOT NULL CHECK (file_size_bytes > 0),
  sha256_hash          CHAR(64) NOT NULL,
  width_px             INTEGER NULL,
  height_px            INTEGER NULL,
  captured_at_declared TIMESTAMPTZ NULL,
  exif_metadata        JSONB NULL,
  cv_signals           JSONB NULL,
  work_summary         TEXT NOT NULL,
  is_public_permitted  BOOLEAN NOT NULL DEFAULT false,
  created_at           TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_resolution_evidence_issue ON public.resolution_evidence(issue_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_resolution_evidence_hash ON public.resolution_evidence(sha256_hash);

-- 18. verification_records (human verification gate; separation of duties in service layer)
CREATE TABLE IF NOT EXISTS public.verification_records (
  id             UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  issue_id       UUID NOT NULL REFERENCES public.civic_issues(id) ON DELETE CASCADE,
  evidence_id    UUID NOT NULL REFERENCES public.resolution_evidence(id) ON DELETE RESTRICT,
  verifier_id    UUID NOT NULL REFERENCES public.users(id) ON DELETE RESTRICT,
  decision       VARCHAR(20) NOT NULL CHECK (decision IN ('approved', 'needs_rework', 'rejected')),
  checklist_json JSONB NOT NULL DEFAULT '{}'::jsonb,
  remarks        TEXT NOT NULL,
  verified_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 19. citizen_feedback (single table for reporter + community feedback)
CREATE TABLE IF NOT EXISTS public.citizen_feedback (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  issue_id      UUID NOT NULL REFERENCES public.civic_issues(id) ON DELETE CASCADE,
  user_id       UUID NOT NULL REFERENCES public.users(id) ON DELETE RESTRICT,
  feedback_type VARCHAR(20) NOT NULL CHECK (feedback_type IN ('reporter', 'community')),
  rating        SMALLINT NULL CHECK (rating IS NULL OR rating BETWEEN 1 AND 5),
  is_satisfied  BOOLEAN NULL,
  comment       TEXT NULL,
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
  CONSTRAINT uq_citizen_feedback UNIQUE (issue_id, user_id, feedback_type)
);

-- 20. disputes
CREATE TABLE IF NOT EXISTS public.disputes (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  issue_id        UUID NOT NULL REFERENCES public.civic_issues(id) ON DELETE CASCADE,
  raised_by       UUID NOT NULL REFERENCES public.users(id) ON DELETE RESTRICT,
  reason_code     VARCHAR(40) NOT NULL CHECK (reason_code IN (
                    'not_fixed', 'partial_fix', 'wrong_location',
                    'poor_quality', 'unclear_evidence', 'other'
                  )),
  description     TEXT NOT NULL,
  status          VARCHAR(20) NOT NULL DEFAULT 'open' CHECK (status IN (
                    'open', 'under_review', 'upheld_reopened', 'dismissed'
                  )),
  reviewed_by     UUID NULL REFERENCES public.users(id) ON DELETE SET NULL,
  resolution_note TEXT NULL,
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
  resolved_at     TIMESTAMPTZ NULL
);
CREATE INDEX IF NOT EXISTS idx_disputes_status_date ON public.disputes(status, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_disputes_issue ON public.disputes(issue_id);

-- ============================================================================
-- GROUP 5: NOTIFICATIONS, AUDIT & PUBLIC TRANSPARENCY
-- ============================================================================

-- 22. notifications
CREATE TABLE IF NOT EXISTS public.notifications (
  id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id           UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
  issue_id          UUID NULL REFERENCES public.civic_issues(id) ON DELETE CASCADE,
  notification_type VARCHAR(40) NOT NULL,
  title             VARCHAR(160) NOT NULL,
  body              TEXT NOT NULL,
  is_read           BOOLEAN NOT NULL DEFAULT false,
  created_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_notifications_user_read ON public.notifications(user_id, is_read, created_at DESC);

-- 23. audit_logs (standard relational append-only log; NOT blockchain)
CREATE TABLE IF NOT EXISTS public.audit_logs (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  actor_id      UUID NULL REFERENCES public.users(id) ON DELETE SET NULL,
  actor_role    VARCHAR(40) NULL,
  action        VARCHAR(80) NOT NULL,
  entity_type   VARCHAR(50) NOT NULL,
  entity_id     UUID NULL,
  region_id     UUID NULL REFERENCES public.administrative_regions(id) ON DELETE SET NULL,
  department_id UUID NULL REFERENCES public.departments(id) ON DELETE SET NULL,
  summary_json  JSONB NOT NULL DEFAULT '{}'::jsonb,
  request_id    VARCHAR(64) NULL,
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_audit_logs_entity ON public.audit_logs(entity_type, entity_id);
CREATE INDEX IF NOT EXISTS idx_audit_logs_actor_date ON public.audit_logs(actor_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_audit_logs_created ON public.audit_logs(created_at DESC);

-- 24. public_projects (transparency directory with source attribution)
CREATE TABLE IF NOT EXISTS public.public_projects (
  id                   UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  project_code         VARCHAR(50) NOT NULL UNIQUE,
  title_en             VARCHAR(200) NOT NULL,
  title_ta             VARCHAR(200) NULL,
  description          TEXT NOT NULL,
  region_id            UUID NOT NULL REFERENCES public.administrative_regions(id) ON DELETE RESTRICT,
  department_id        UUID NULL REFERENCES public.departments(id) ON DELETE SET NULL,
  status               VARCHAR(30) NOT NULL CHECK (status IN ('planned', 'in_progress', 'completed', 'on_hold')),
  estimated_budget_inr NUMERIC(14,2) NULL CHECK (estimated_budget_inr IS NULL OR estimated_budget_inr >= 0),
  source_name          VARCHAR(160) NOT NULL,
  source_type          VARCHAR(30) NOT NULL CHECK (source_type IN ('simulated', 'official_public')),
  source_url           TEXT NULL,
  last_updated_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
  created_at           TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ============================================================================
-- UPDATED_AT TRIGGERS
-- ============================================================================

DO $$
DECLARE
  t TEXT;
BEGIN
  FOREACH t IN ARRAY ARRAY[
    'users', 'user_profiles', 'administrative_regions', 'local_bodies',
    'departments', 'department_jurisdictions', 'infrastructure_assets', 'civic_issues'
  ] LOOP
    EXECUTE format('DROP TRIGGER IF EXISTS trg_%I_updated_at ON public.%I;', t, t);
    EXECUTE format(
      'CREATE TRIGGER trg_%I_updated_at BEFORE UPDATE ON public.%I '
      'FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();',
      t, t
    );
  END LOOP;
END $$;
