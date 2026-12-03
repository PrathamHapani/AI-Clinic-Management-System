"""Helpers for clinic-isolation RLS migrations."""


def enable_rls_sql(table: str, policy: str) -> str:
    return f"""
GRANT SELECT, INSERT, UPDATE, DELETE ON {table} TO clinic;
ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;
ALTER TABLE {table} FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS {policy} ON {table};
CREATE POLICY {policy} ON {table}
  USING (clinic_id::text = NULLIF(current_setting('app.current_clinic', true), ''))
  WITH CHECK (clinic_id::text = NULLIF(current_setting('app.current_clinic', true), ''));
"""


def disable_rls_sql(table: str, policy: str) -> str:
    return f"""
DROP POLICY IF EXISTS {policy} ON {table};
ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY;
ALTER TABLE {table} DISABLE ROW LEVEL SECURITY;
REVOKE SELECT, INSERT, UPDATE, DELETE ON {table} FROM clinic;
"""
