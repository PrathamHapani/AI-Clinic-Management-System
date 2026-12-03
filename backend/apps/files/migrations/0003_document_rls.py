from django.db import migrations

from apps.core.rls import enable_rls_sql

FORWARD = (
    enable_rls_sql("files_document", "clinic_isolation_document")
    + """
ALTER TABLE files_document
  DROP CONSTRAINT IF EXISTS files_document_patient_same_clinic_fk;
ALTER TABLE files_document
  ADD CONSTRAINT files_document_patient_same_clinic_fk
  FOREIGN KEY (clinic_id, patient_id) REFERENCES patients_patient (clinic_id, id);
"""
)

REVERSE = """
ALTER TABLE files_document
  DROP CONSTRAINT IF EXISTS files_document_patient_same_clinic_fk;
"""


class Migration(migrations.Migration):
    dependencies = [
        ("files", "0002_emr_and_documents"),
        ("medical_records", "0001_emr_and_documents"),
    ]

    operations = [
        migrations.RunSQL(sql=FORWARD, reverse_sql=REVERSE),
    ]
