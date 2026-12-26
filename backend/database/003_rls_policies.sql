-- ============================================================================
-- JANASETU — Day 3: Baseline Row Level Security (RLS) Policies
-- ============================================================================
-- Defense-in-depth: FastAPI mediates authorised requests with explicit RBAC
-- and Pydantic schemas (`Public*`, `Citizen*`, `Official*`). Enabling RLS
-- ensures anonymous browser clients using `SUPABASE_ANON_KEY` cannot read or
-- modify private citizen data, staff notes, or audit logs directly.
--
-- Safety Guarantee:
--   - This script uses EXPLICIT table names for ONLY the 27 JanaSetu tables.
--   - It does NOT use dynamic table-discovery loops or `rls_auto_enable()`.
--   - It NEVER touches `spatial_ref_sys`, PostGIS tables, or system catalogs.
--   - All policy creation uses `DROP POLICY IF EXISTS` for safe idempotency.
-- ============================================================================

-- Enable RLS explicitly on all 27 JanaSetu application tables in `public`
ALTER TABLE public.users ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.user_profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.roles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.permissions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.role_permissions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.user_roles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.government_levels ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.administrative_regions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.local_bodies ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.departments ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.department_jurisdictions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.issue_categories ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.infrastructure_assets ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.civic_issues ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.issue_locations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.issue_attachments ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.issue_assignments ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.issue_status_history ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.issue_communications ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.issue_relations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.resolution_evidence ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.verification_records ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.citizen_feedback ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.disputes ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.notifications ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.audit_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.public_projects ENABLE ROW LEVEL SECURITY;

-- Non-sensitive public read-only reference tables
DROP POLICY IF EXISTS "public_read_government_levels" ON public.government_levels;
CREATE POLICY "public_read_government_levels"
  ON public.government_levels FOR SELECT USING (true);

DROP POLICY IF EXISTS "public_read_regions" ON public.administrative_regions;
CREATE POLICY "public_read_regions"
  ON public.administrative_regions FOR SELECT USING (true);

DROP POLICY IF EXISTS "public_read_local_bodies" ON public.local_bodies;
CREATE POLICY "public_read_local_bodies"
  ON public.local_bodies FOR SELECT USING (is_active = true);

DROP POLICY IF EXISTS "public_read_departments" ON public.departments;
CREATE POLICY "public_read_departments"
  ON public.departments FOR SELECT USING (is_active = true);

DROP POLICY IF EXISTS "public_read_issue_categories" ON public.issue_categories;
CREATE POLICY "public_read_issue_categories"
  ON public.issue_categories FOR SELECT USING (is_active = true);

DROP POLICY IF EXISTS "public_read_projects" ON public.public_projects;
CREATE POLICY "public_read_projects"
  ON public.public_projects FOR SELECT USING (true);

-- Authenticated user self-access (additional scoped policies added as modules go live)
DROP POLICY IF EXISTS "self_read_user_profile" ON public.user_profiles;
CREATE POLICY "self_read_user_profile"
  ON public.user_profiles FOR SELECT
  USING (auth.uid() = user_id);

-- Note: JanaSetu updates profiles through FastAPI (`PATCH /api/v1/me`),
-- which allowlists only `full_name`, `phone`, and `preferred_language`.
DROP POLICY IF EXISTS "self_update_user_profile" ON public.user_profiles;
CREATE POLICY "self_update_user_profile"
  ON public.user_profiles FOR UPDATE
  USING (auth.uid() = user_id)
  WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "self_read_notifications" ON public.notifications;
CREATE POLICY "self_read_notifications"
  ON public.notifications FOR SELECT
  USING (auth.uid() = user_id);

-- All remaining tables (users, civic_issues, issue_locations, issue_attachments,
-- issue_communications, resolution_evidence, verification_records, disputes,
-- audit_logs, user_roles, etc.) intentionally remain DEFAULT DENY for direct
-- browser anon/authenticated PostgREST access. Access them strictly through
-- the FastAPI backend API after JWT + RBAC verification.

-- Storage Setup Note (run in Supabase Dashboard -> Storage):
-- Create private bucket: `janasetu-evidence-private` (Public = OFF).
-- Only FastAPI backend issues short-lived signed URLs after checking issue access.
