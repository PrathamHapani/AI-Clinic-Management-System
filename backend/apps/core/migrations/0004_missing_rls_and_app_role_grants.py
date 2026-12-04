from django.db import migrations

from apps.core.rls import enable_rls_sql

# Tables that had clinic_id but lacked RLS/FORCE/policy.
# Audit allows NULL clinic_id (auth events) but clinic-scoped rows still filter.
AUDIT_RLS = """
GRANT SELECT, INSERT ON audit_auditevent TO clinic;
ALTER TABLE audit_auditevent ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_auditevent FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS clinic_isolation_auditevent ON audit_auditevent;
CREATE POLICY clinic_isolation_auditevent ON audit_auditevent
  USING (
    clinic_id IS NULL
    OR clinic_id::text = NULLIF(current_setting('app.current_clinic', true), '')
  )
  WITH CHECK (
    clinic_id IS NULL
    OR clinic_id::text = NULLIF(current_setting('app.current_clinic', true), '')
  );
"""

FORWARD = (
    enable_rls_sql("notifications_deliveryattempt", "clinic_isolation_deliveryattempt")
    + enable_rls_sql("patient_portal_portalaccess", "clinic_isolation_portalaccess")
    + enable_rls_sql(
        "patient_portal_portalverificationchallenge", "clinic_isolation_portalchallenge"
    )
    + AUDIT_RLS
    + """
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'clinic_app') THEN
    GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO clinic_app;
    GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO clinic_app;
  END IF;
END $$;

DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'clinic') THEN
    REVOKE UPDATE, DELETE ON audit_auditevent FROM clinic;
    REVOKE UPDATE, DELETE ON inventory_stockmovement FROM clinic;
    REVOKE UPDATE, DELETE ON appointments_appointmentstatushistory FROM clinic;
    REVOKE UPDATE, DELETE ON notifications_deliveryattempt FROM clinic;
    GRANT SELECT, INSERT ON audit_auditevent TO clinic;
    GRANT SELECT, INSERT ON inventory_stockmovement TO clinic;
    GRANT SELECT, INSERT ON appointments_appointmentstatushistory TO clinic;
    GRANT SELECT, INSERT ON notifications_deliveryattempt TO clinic;
  END IF;
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'clinic_app') THEN
    REVOKE UPDATE, DELETE ON audit_auditevent FROM clinic_app;
    REVOKE UPDATE, DELETE ON inventory_stockmovement FROM clinic_app;
    REVOKE UPDATE, DELETE ON appointments_appointmentstatushistory FROM clinic_app;
    REVOKE UPDATE, DELETE ON notifications_deliveryattempt FROM clinic_app;
    GRANT SELECT, INSERT ON audit_auditevent TO clinic_app;
    GRANT SELECT, INSERT ON inventory_stockmovement TO clinic_app;
    GRANT SELECT, INSERT ON appointments_appointmentstatushistory TO clinic_app;
    GRANT SELECT, INSERT ON notifications_deliveryattempt TO clinic_app;
  END IF;
END $$;
"""
)

REVERSE = """
-- leave policies in place on reverse of grants only
"""


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0003_rls_policies"),
        ("notifications", "0002_notify_rls"),
        ("patient_portal", "0002_portal_rls"),
        ("audit", "0002_append_only_trigger"),
        ("inventory", "0002_inventory_rls"),
        ("appointments", "0002_appointment_rls"),
    ]
    operations = [migrations.RunSQL(sql=FORWARD, reverse_sql=REVERSE)]
