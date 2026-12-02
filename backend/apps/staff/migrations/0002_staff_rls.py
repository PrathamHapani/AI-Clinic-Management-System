from django.db import migrations

FORWARD = """
GRANT SELECT, INSERT, UPDATE, DELETE ON staff_staffprofile TO clinic;
ALTER TABLE staff_staffprofile ENABLE ROW LEVEL SECURITY;
ALTER TABLE staff_staffprofile FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS clinic_isolation_staffprofile ON staff_staffprofile;
CREATE POLICY clinic_isolation_staffprofile ON staff_staffprofile
  USING (clinic_id::text = NULLIF(current_setting('app.current_clinic', true), ''))
  WITH CHECK (clinic_id::text = NULLIF(current_setting('app.current_clinic', true), ''));
"""

REVERSE = """
DROP POLICY IF EXISTS clinic_isolation_staffprofile ON staff_staffprofile;
ALTER TABLE staff_staffprofile NO FORCE ROW LEVEL SECURITY;
ALTER TABLE staff_staffprofile DISABLE ROW LEVEL SECURITY;
REVOKE SELECT, INSERT, UPDATE, DELETE ON staff_staffprofile FROM clinic;
"""


class Migration(migrations.Migration):
    dependencies = [
        ("staff", "0001_initial"),
    ]

    operations = [
        migrations.RunSQL(sql=FORWARD, reverse_sql=REVERSE),
    ]
