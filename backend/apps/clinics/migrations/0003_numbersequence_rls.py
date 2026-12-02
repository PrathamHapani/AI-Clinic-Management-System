from django.db import migrations

FORWARD = """
GRANT SELECT, INSERT, UPDATE, DELETE ON clinics_numbersequence TO clinic;
ALTER TABLE clinics_numbersequence ENABLE ROW LEVEL SECURITY;
ALTER TABLE clinics_numbersequence FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS clinic_isolation_numbersequence ON clinics_numbersequence;
CREATE POLICY clinic_isolation_numbersequence ON clinics_numbersequence
  USING (clinic_id::text = NULLIF(current_setting('app.current_clinic', true), ''))
  WITH CHECK (clinic_id::text = NULLIF(current_setting('app.current_clinic', true), ''));
"""

REVERSE = """
DROP POLICY IF EXISTS clinic_isolation_numbersequence ON clinics_numbersequence;
ALTER TABLE clinics_numbersequence NO FORCE ROW LEVEL SECURITY;
ALTER TABLE clinics_numbersequence DISABLE ROW LEVEL SECURITY;
REVOKE SELECT, INSERT, UPDATE, DELETE ON clinics_numbersequence FROM clinic;
"""


class Migration(migrations.Migration):
    dependencies = [
        ("clinics", "0002_numbersequence"),
    ]

    operations = [
        migrations.RunSQL(sql=FORWARD, reverse_sql=REVERSE),
    ]
