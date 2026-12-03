from django.db import migrations

from apps.core.rls import enable_rls_sql

FORWARD = (
    enable_rls_sql("prescriptions_prescription", "clinic_isolation_prescription")
    + enable_rls_sql("prescriptions_prescriptionitem", "clinic_isolation_prescriptionitem")
    + """
CREATE OR REPLACE FUNCTION rx_block_issued_mutation()
RETURNS trigger AS $$
BEGIN
  IF OLD.status IN ('issued', 'superseded', 'cancelled') THEN
    IF TG_OP = 'UPDATE' THEN
      -- Allow status transition draft->issued handled before; block content edits on issued+
      IF OLD.status = 'issued' AND NEW.status = 'issued' THEN
        IF NEW.notes IS DISTINCT FROM OLD.notes
           OR NEW.patient_id IS DISTINCT FROM OLD.patient_id
           OR NEW.number IS DISTINCT FROM OLD.number THEN
          RAISE EXCEPTION 'issued prescriptions are immutable';
        END IF;
      END IF;
      IF OLD.status IN ('superseded', 'cancelled') AND NEW.status = OLD.status THEN
        IF NEW.notes IS DISTINCT FROM OLD.notes THEN
          RAISE EXCEPTION 'closed prescriptions are immutable';
        END IF;
      END IF;
    END IF;
  END IF;
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS rx_issued_lock ON prescriptions_prescription;
CREATE TRIGGER rx_issued_lock
BEFORE UPDATE ON prescriptions_prescription
FOR EACH ROW EXECUTE FUNCTION rx_block_issued_mutation();
"""
)

REVERSE = """
DROP TRIGGER IF EXISTS rx_issued_lock ON prescriptions_prescription;
DROP FUNCTION IF EXISTS rx_block_issued_mutation();
"""


class Migration(migrations.Migration):
    dependencies = [("prescriptions", "0001_prescription_models")]
    operations = [migrations.RunSQL(sql=FORWARD, reverse_sql=REVERSE)]
