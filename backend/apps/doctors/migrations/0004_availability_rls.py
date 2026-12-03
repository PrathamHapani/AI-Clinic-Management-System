from django.db import migrations

from apps.core.rls import disable_rls_sql, enable_rls_sql

FORWARD = (
    enable_rls_sql("doctors_doctoravailability", "clinic_isolation_doctoravailability")
    + enable_rls_sql(
        "doctors_doctoravailabilityexception",
        "clinic_isolation_doctoravailabilityexception",
    )
    + """
ALTER TABLE doctors_doctoravailability
  DROP CONSTRAINT IF EXISTS doctors_availability_doctor_same_clinic_fk;
ALTER TABLE doctors_doctoravailability
  ADD CONSTRAINT doctors_availability_doctor_same_clinic_fk
  FOREIGN KEY (clinic_id, doctor_id)
  REFERENCES doctors_doctorprofile (clinic_id, id);

ALTER TABLE doctors_doctoravailabilityexception
  DROP CONSTRAINT IF EXISTS doctors_avail_exc_doctor_same_clinic_fk;
ALTER TABLE doctors_doctoravailabilityexception
  ADD CONSTRAINT doctors_avail_exc_doctor_same_clinic_fk
  FOREIGN KEY (clinic_id, doctor_id)
  REFERENCES doctors_doctorprofile (clinic_id, id);
"""
)

REVERSE = (
    """
ALTER TABLE doctors_doctoravailabilityexception
  DROP CONSTRAINT IF EXISTS doctors_avail_exc_doctor_same_clinic_fk;
ALTER TABLE doctors_doctoravailability
  DROP CONSTRAINT IF EXISTS doctors_availability_doctor_same_clinic_fk;
"""
    + disable_rls_sql(
        "doctors_doctoravailabilityexception",
        "clinic_isolation_doctoravailabilityexception",
    )
    + disable_rls_sql("doctors_doctoravailability", "clinic_isolation_doctoravailability")
)


class Migration(migrations.Migration):
    dependencies = [
        ("doctors", "0003_availability_and_appointments"),
    ]

    operations = [
        migrations.RunSQL(sql=FORWARD, reverse_sql=REVERSE),
    ]
