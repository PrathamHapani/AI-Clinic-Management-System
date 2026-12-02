from django.db import migrations

FORWARD = """
-- App role may use rows but must not own/bypass RLS (owner stays migrator/superuser).
GRANT SELECT, INSERT, UPDATE, DELETE ON core_clinicisolationprobe TO clinic;
GRANT SELECT, INSERT, UPDATE, DELETE ON core_clinicisolationprobeitem TO clinic;

-- Even the table owner must obey RLS when FORCE is on; app role never bypasses.
ALTER TABLE core_clinicisolationprobe ENABLE ROW LEVEL SECURITY;
ALTER TABLE core_clinicisolationprobe FORCE ROW LEVEL SECURITY;
ALTER TABLE core_clinicisolationprobeitem ENABLE ROW LEVEL SECURITY;
ALTER TABLE core_clinicisolationprobeitem FORCE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS clinic_isolation_probe ON core_clinicisolationprobe;
CREATE POLICY clinic_isolation_probe ON core_clinicisolationprobe
  USING (clinic_id::text = NULLIF(current_setting('app.current_clinic', true), ''))
  WITH CHECK (clinic_id::text = NULLIF(current_setting('app.current_clinic', true), ''));

DROP POLICY IF EXISTS clinic_isolation_probe_item ON core_clinicisolationprobeitem;
CREATE POLICY clinic_isolation_probe_item ON core_clinicisolationprobeitem
  USING (clinic_id::text = NULLIF(current_setting('app.current_clinic', true), ''))
  WITH CHECK (clinic_id::text = NULLIF(current_setting('app.current_clinic', true), ''));

-- Composite FK: child cannot point at a parent from another clinic.
ALTER TABLE core_clinicisolationprobeitem
  DROP CONSTRAINT IF EXISTS core_probeitem_parent_same_clinic_fk;
ALTER TABLE core_clinicisolationprobeitem
  ADD CONSTRAINT core_probeitem_parent_same_clinic_fk
  FOREIGN KEY (clinic_id, probe_id)
  REFERENCES core_clinicisolationprobe (clinic_id, id);
"""

REVERSE = """
ALTER TABLE core_clinicisolationprobeitem
  DROP CONSTRAINT IF EXISTS core_probeitem_parent_same_clinic_fk;
DROP POLICY IF EXISTS clinic_isolation_probe_item ON core_clinicisolationprobeitem;
DROP POLICY IF EXISTS clinic_isolation_probe ON core_clinicisolationprobe;
ALTER TABLE core_clinicisolationprobeitem NO FORCE ROW LEVEL SECURITY;
ALTER TABLE core_clinicisolationprobeitem DISABLE ROW LEVEL SECURITY;
ALTER TABLE core_clinicisolationprobe NO FORCE ROW LEVEL SECURITY;
ALTER TABLE core_clinicisolationprobe DISABLE ROW LEVEL SECURITY;
"""


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0002_clinic_isolation_probe"),
    ]

    operations = [
        migrations.RunSQL(sql=FORWARD, reverse_sql=REVERSE),
    ]
