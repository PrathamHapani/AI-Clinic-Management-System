from django.db import migrations

FORWARD = """
GRANT SELECT, INSERT, UPDATE, DELETE ON doctors_doctorprofile TO clinic;
ALTER TABLE doctors_doctorprofile ENABLE ROW LEVEL SECURITY;
ALTER TABLE doctors_doctorprofile FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS clinic_isolation_doctorprofile ON doctors_doctorprofile;
CREATE POLICY clinic_isolation_doctorprofile ON doctors_doctorprofile
  USING (clinic_id::text = NULLIF(current_setting('app.current_clinic', true), ''))
  WITH CHECK (clinic_id::text = NULLIF(current_setting('app.current_clinic', true), ''));
"""

REVERSE = """
DROP POLICY IF EXISTS clinic_isolation_doctorprofile ON doctors_doctorprofile;
ALTER TABLE doctors_doctorprofile NO FORCE ROW LEVEL SECURITY;
ALTER TABLE doctors_doctorprofile DISABLE ROW LEVEL SECURITY;
REVOKE SELECT, INSERT, UPDATE, DELETE ON doctors_doctorprofile FROM clinic;
"""


class Migration(migrations.Migration):
    dependencies = [
        ("doctors", "0001_initial"),
    ]

    operations = [
        migrations.RunSQL(sql=FORWARD, reverse_sql=REVERSE),
    ]
