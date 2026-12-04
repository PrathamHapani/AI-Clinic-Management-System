-- Run as a PostgreSQL superuser once per environment.
-- Replace the password placeholders yourself. Never commit real passwords.

-- Migration / owner role (runs migrate only)
DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'clinic_owner') THEN
    CREATE ROLE clinic_owner LOGIN PASSWORD 'CHANGE_ME_OWNER' CREATEDB NOSUPERUSER NOBYPASSRLS;
  END IF;
END $$;

-- Runtime application role
DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'clinic_app') THEN
    CREATE ROLE clinic_app LOGIN PASSWORD 'CHANGE_ME_APP' NOSUPERUSER NOBYPASSRLS NOCREATEDB;
  END IF;
END $$;

GRANT CONNECT ON DATABASE clinic_db TO clinic_owner;
GRANT CONNECT ON DATABASE clinic_db TO clinic_app;
GRANT USAGE ON SCHEMA public TO clinic_owner, clinic_app;

-- Existing legacy role used by tests (SET ROLE clinic)
DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'clinic') THEN
    CREATE ROLE clinic NOSUPERUSER NOBYPASSRLS CREATEDB;
  END IF;
END $$;
GRANT clinic TO clinic_app;

-- Hand ownership of application tables to clinic_owner (run after migrate as superuser)
-- Example:
-- ALTER TABLE patients_patient OWNER TO clinic_owner;
-- Or: SELECT format('ALTER TABLE %I OWNER TO clinic_owner;', tablename)
--      FROM pg_tables WHERE schemaname='public' AND tablename NOT LIKE 'pg_%';

ALTER DEFAULT PRIVILEGES FOR ROLE clinic_owner IN SCHEMA public
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO clinic_app;
ALTER DEFAULT PRIVILEGES FOR ROLE clinic_owner IN SCHEMA public
  GRANT USAGE, SELECT ON SEQUENCES TO clinic_app;
