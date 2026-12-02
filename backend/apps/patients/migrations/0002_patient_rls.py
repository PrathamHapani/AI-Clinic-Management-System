from django.db import migrations

FORWARD = """
GRANT SELECT, INSERT, UPDATE, DELETE ON patients_patient TO clinic;
ALTER TABLE patients_patient ENABLE ROW LEVEL SECURITY;
ALTER TABLE patients_patient FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS clinic_isolation_patient ON patients_patient;
CREATE POLICY clinic_isolation_patient ON patients_patient
  USING (clinic_id::text = NULLIF(current_setting('app.current_clinic', true), ''))
  WITH CHECK (clinic_id::text = NULLIF(current_setting('app.current_clinic', true), ''));
"""

REVERSE = """
DROP POLICY IF EXISTS clinic_isolation_patient ON patients_patient;
ALTER TABLE patients_patient NO FORCE ROW LEVEL SECURITY;
ALTER TABLE patients_patient DISABLE ROW LEVEL SECURITY;
REVOKE SELECT, INSERT, UPDATE, DELETE ON patients_patient FROM clinic;
"""


class Migration(migrations.Migration):
    dependencies = [
        ("patients", "0001_patient"),
    ]

    operations = [
        migrations.RunSQL(sql=FORWARD, reverse_sql=REVERSE),
    ]
