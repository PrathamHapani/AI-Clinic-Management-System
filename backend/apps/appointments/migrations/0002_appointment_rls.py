from django.db import migrations

from apps.core.rls import disable_rls_sql, enable_rls_sql

FORWARD = (
    enable_rls_sql("appointments_appointment", "clinic_isolation_appointment")
    + enable_rls_sql(
        "appointments_appointmentstatushistory",
        "clinic_isolation_appointmentstatushistory",
    )
    + enable_rls_sql("appointments_doctordaytoken", "clinic_isolation_doctordaytoken")
    + """
ALTER TABLE appointments_appointment
  DROP CONSTRAINT IF EXISTS appointments_patient_same_clinic_fk;
ALTER TABLE appointments_appointment
  ADD CONSTRAINT appointments_patient_same_clinic_fk
  FOREIGN KEY (clinic_id, patient_id)
  REFERENCES patients_patient (clinic_id, id);

ALTER TABLE appointments_appointment
  DROP CONSTRAINT IF EXISTS appointments_doctor_same_clinic_fk;
ALTER TABLE appointments_appointment
  ADD CONSTRAINT appointments_doctor_same_clinic_fk
  FOREIGN KEY (clinic_id, doctor_id)
  REFERENCES doctors_doctorprofile (clinic_id, id);

ALTER TABLE appointments_appointmentstatushistory
  DROP CONSTRAINT IF EXISTS appointments_history_appt_same_clinic_fk;
ALTER TABLE appointments_appointmentstatushistory
  ADD CONSTRAINT appointments_history_appt_same_clinic_fk
  FOREIGN KEY (clinic_id, appointment_id)
  REFERENCES appointments_appointment (clinic_id, id);

ALTER TABLE appointments_doctordaytoken
  DROP CONSTRAINT IF EXISTS appointments_daytoken_doctor_same_clinic_fk;
ALTER TABLE appointments_doctordaytoken
  ADD CONSTRAINT appointments_daytoken_doctor_same_clinic_fk
  FOREIGN KEY (clinic_id, doctor_id)
  REFERENCES doctors_doctorprofile (clinic_id, id);
"""
)

REVERSE = (
    """
ALTER TABLE appointments_doctordaytoken
  DROP CONSTRAINT IF EXISTS appointments_daytoken_doctor_same_clinic_fk;
ALTER TABLE appointments_appointmentstatushistory
  DROP CONSTRAINT IF EXISTS appointments_history_appt_same_clinic_fk;
ALTER TABLE appointments_appointment
  DROP CONSTRAINT IF EXISTS appointments_doctor_same_clinic_fk;
ALTER TABLE appointments_appointment
  DROP CONSTRAINT IF EXISTS appointments_patient_same_clinic_fk;
"""
    + disable_rls_sql("appointments_doctordaytoken", "clinic_isolation_doctordaytoken")
    + disable_rls_sql(
        "appointments_appointmentstatushistory",
        "clinic_isolation_appointmentstatushistory",
    )
    + disable_rls_sql("appointments_appointment", "clinic_isolation_appointment")
)


class Migration(migrations.Migration):
    dependencies = [
        ("appointments", "0001_availability_and_appointments"),
    ]

    operations = [
        migrations.RunSQL(sql=FORWARD, reverse_sql=REVERSE),
    ]
