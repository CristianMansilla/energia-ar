-- Script: create_readonly_user
-- Description: Create or update the read-only PostgreSQL user used by Metabase.
--
-- This is NOT a migration: it is run manually once the migrations have
-- created the analytics schema. It does not need the analytics tables to
-- exist yet (default privileges cover tables created later). It is
-- idempotent and can be run as many times as needed.
--
-- The password is never written here. It comes from POSTGRES_READONLY_PASSWORD
-- in .env, which compose.yaml passes to the postgres container.
--
-- Grants:
--   - CONNECT on the project database.
--   - USAGE on schema analytics and SELECT on all its tables and views.
--   - SELECT on tables created later in analytics (default privileges), so
--     the access survives DROP + CREATE TABLE AS.
--   - No access to metadata, staging or core. Read-only sessions by default.
--
-- Run (bash, from the repository root, with postgres already running):
--   docker compose up -d postgres
--   docker compose exec -T postgres sh -c \
--     'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' \
--     < scripts/create_readonly_user.sql
--
-- Run (PowerShell):
--   Get-Content -Raw scripts/create_readonly_user.sql |
--     docker compose exec -T postgres sh -c `
--     'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
--
-- If POSTGRES_READONLY_PASSWORD was added or changed in .env after postgres
-- started, run "docker compose up -d postgres" first so the container sees it.
--
-- Check (connects over the network with the password, like Metabase does;
-- requires the metabase profile to be running). Run each query separately:
--   docker compose exec -T -e PGPASSWORD=<password> metabase-db \
--     psql -h postgres -U energia_ar_readonly -d energia_ar -c "<query>"
--
--   SELECT count(*) FROM analytics.fact_hourly_demand;   -- works
--   SELECT count(*) FROM core.provinces;                 -- permission denied
--   CREATE TABLE analytics.write_test (id int);          -- read-only transaction

\set ON_ERROR_STOP on

\set readonly_user energia_ar_readonly

-- Role that creates the analytics tables. Defaults to the user running this
-- script (POSTGRES_USER, energia_ar_admin).
-- TODO(Agustina): confirm the role that creates the analytics tables
-- (migration 0008 and sql/analytics/); if it is not POSTGRES_USER, set it
-- here and run the script again.
\set analytics_owner :USER

\getenv readonly_password POSTGRES_READONLY_PASSWORD

\if :{?readonly_password}
\else
    \echo 'ERROR: POSTGRES_READONLY_PASSWORD is not set in the postgres container.'
    DO $$ BEGIN RAISE EXCEPTION 'POSTGRES_READONLY_PASSWORD is not set'; END $$;
\endif

SELECT :'readonly_password' IN ('', 'change_me') AS readonly_password_invalid \gset

\if :readonly_password_invalid
    \echo 'ERROR: POSTGRES_READONLY_PASSWORD is empty or still change_me.'
    DO $$ BEGIN RAISE EXCEPTION 'POSTGRES_READONLY_PASSWORD is empty or still change_me'; END $$;
\endif

BEGIN;

-- Create the role only if it does not exist yet.
SELECT format('CREATE ROLE %I', :'readonly_user')
WHERE NOT EXISTS (
    SELECT FROM pg_roles WHERE rolname = :'readonly_user'
)
\gexec

-- Always (re)apply attributes and password, so the script also rotates it.
ALTER ROLE :"readonly_user" WITH
    LOGIN
    NOSUPERUSER
    NOCREATEDB
    NOCREATEROLE
    NOINHERIT
    NOREPLICATION
    NOBYPASSRLS
    CONNECTION LIMIT 10
    PASSWORD :'readonly_password';

ALTER ROLE :"readonly_user" SET default_transaction_read_only = on;

GRANT CONNECT ON DATABASE :"DBNAME" TO :"readonly_user";

GRANT USAGE ON SCHEMA analytics TO :"readonly_user";

GRANT SELECT ON ALL TABLES IN SCHEMA analytics TO :"readonly_user";

ALTER DEFAULT PRIVILEGES FOR ROLE :"analytics_owner" IN SCHEMA analytics
    GRANT SELECT ON TABLES TO :"readonly_user";

-- Explicitly no write access and no access to the other schemas.
REVOKE CREATE ON SCHEMA analytics FROM :"readonly_user";
REVOKE CREATE ON SCHEMA public FROM :"readonly_user";
REVOKE ALL ON SCHEMA metadata, staging, core FROM :"readonly_user";
REVOKE ALL ON ALL TABLES IN SCHEMA metadata, staging, core FROM :"readonly_user";

COMMIT;

-- Summary: expected true, true, false, false, false, false.
SELECT
    has_database_privilege(:'readonly_user', :'DBNAME', 'CONNECT') AS can_connect,
    has_schema_privilege(:'readonly_user', 'analytics', 'USAGE') AS analytics_usage,
    has_schema_privilege(:'readonly_user', 'analytics', 'CREATE') AS analytics_create,
    has_schema_privilege(:'readonly_user', 'metadata', 'USAGE') AS metadata_usage,
    has_schema_privilege(:'readonly_user', 'staging', 'USAGE') AS staging_usage,
    has_schema_privilege(:'readonly_user', 'core', 'USAGE') AS core_usage;
