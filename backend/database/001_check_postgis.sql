-- ============================================================================
-- JANASETU — Day 3: PostGIS & Event-Trigger Read-Only Evaluation Script
-- ============================================================================
-- All statements below are strictly READ-ONLY (`SELECT`) and safe to run.
-- Do NOT install PostGIS into the `public` schema: on Supabase projects with
-- an `rls_auto_enable()` DDL event trigger, installing PostGIS in `public`
-- creates extension-owned `public.spatial_ref_sys` and triggers:
--   ERROR: 42501: must be owner of table spatial_ref_sys
--
-- JanaSetu baseline (ADR-005) does NOT require PostGIS. It uses indexed
-- NUMERIC(9,6) latitude/longitude columns + Haversine fallback in
-- `backend/app/utils/geo.py`.
-- ============================================================================

-- 1. Check whether PostGIS is already installed and which schema owns it
SELECT
  e.extname,
  e.extversion,
  n.nspname AS installed_schema
FROM pg_extension e
JOIN pg_namespace n ON n.oid = e.extnamespace
WHERE e.extname IN ('postgis', 'pgcrypto');

-- 2. Check PostGIS availability in this Supabase project
SELECT name, default_version, installed_version, comment
FROM pg_available_extensions
WHERE name = 'postgis';

-- 3. Safely inspect any DDL event triggers (e.g., Supabase auto-RLS helpers)
SELECT
  evtname AS trigger_name,
  evtevent AS event,
  evtenabled AS enabled_state,
  evtfoid::regprocedure AS handler_function,
  evttags AS tags
FROM pg_event_trigger
ORDER BY evtname;

-- 4. If `public.rls_auto_enable()` exists, read its definition safely (no changes)
SELECT
  n.nspname AS schema_name,
  p.proname AS function_name,
  pg_get_userbyid(p.proowner) AS owner_role,
  pg_get_functiondef(p.oid) AS function_definition
FROM pg_proc p
JOIN pg_namespace n ON n.oid = p.pronamespace
WHERE p.proname = 'rls_auto_enable';

-- ----------------------------------------------------------------------------
-- OPTIONAL FUTURE POSTGIS SETUP (ONLY if desired later — NOT required for Day 3):
-- Preferred method: Supabase Dashboard -> Database -> Extensions -> search
-- `postgis` -> Enable (choose schema `extensions`, NOT `public`).
--
-- NEVER run `ALTER TABLE public.spatial_ref_sys ENABLE ROW LEVEL SECURITY;`.
-- NEVER change ownership or permissions of Supabase/PostGIS system tables.
-- ----------------------------------------------------------------------------
