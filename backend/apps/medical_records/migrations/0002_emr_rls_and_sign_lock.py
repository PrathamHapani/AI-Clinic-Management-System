from django.db import migrations

from apps.core.rls import enable_rls_sql

FORWARD = (
    enable_rls_sql("medical_records_encounter", "clinic_isolation_encounter")
    + enable_rls_sql("medical_records_encounteraddendum", "clinic_isolation_addendum")
    + enable_rls_sql("medical_records_vitalsign", "clinic_isolation_vitalsign")
    + enable_rls_sql("medical_records_diagnosis", "clinic_isolation_diagnosis")
    + enable_rls_sql("medical_records_patientallergy", "clinic_isolation_allergy")
    + enable_rls_sql("medical_records_patientcondition", "clinic_isolation_condition")
    + """
ALTER TABLE medical_records_encounter
  DROP CONSTRAINT IF EXISTS mr_encounter_patient_same_clinic_fk;
ALTER TABLE medical_records_encounter
  ADD CONSTRAINT mr_encounter_patient_same_clinic_fk
  FOREIGN KEY (clinic_id, patient_id) REFERENCES patients_patient (clinic_id, id);

ALTER TABLE medical_records_encounter
  DROP CONSTRAINT IF EXISTS mr_encounter_doctor_same_clinic_fk;
ALTER TABLE medical_records_encounter
  ADD CONSTRAINT mr_encounter_doctor_same_clinic_fk
  FOREIGN KEY (clinic_id, doctor_id) REFERENCES doctors_doctorprofile (clinic_id, id);

CREATE OR REPLACE FUNCTION mr_block_signed_encounter_update()
RETURNS trigger AS $$
BEGIN
  IF OLD.status = 'signed' THEN
    IF NEW.chief_complaint IS DISTINCT FROM OLD.chief_complaint
       OR NEW.examination IS DISTINCT FROM OLD.examination
       OR NEW.assessment IS DISTINCT FROM OLD.assessment
       OR NEW.plan IS DISTINCT FROM OLD.plan
       OR NEW.patient_id IS DISTINCT FROM OLD.patient_id
       OR NEW.doctor_id IS DISTINCT FROM OLD.doctor_id
       OR NEW.status IS DISTINCT FROM OLD.status THEN
      RAISE EXCEPTION 'signed encounters are locked';
    END IF;
  END IF;
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS mr_encounter_signed_lock ON medical_records_encounter;
CREATE TRIGGER mr_encounter_signed_lock
BEFORE UPDATE ON medical_records_encounter
FOR EACH ROW EXECUTE FUNCTION mr_block_signed_encounter_update();
"""
)

REVERSE = """
DROP TRIGGER IF EXISTS mr_encounter_signed_lock ON medical_records_encounter;
DROP FUNCTION IF EXISTS mr_block_signed_encounter_update();
"""


class Migration(migrations.Migration):
    dependencies = [
        ("medical_records", "0001_emr_and_documents"),
    ]

    operations = [
        migrations.RunSQL(sql=FORWARD, reverse_sql=REVERSE),
    ]
