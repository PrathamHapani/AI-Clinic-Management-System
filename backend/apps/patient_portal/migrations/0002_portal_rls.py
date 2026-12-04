from django.db import migrations

from apps.core.rls import disable_rls_sql, enable_rls_sql

FORWARD = (
    enable_rls_sql("patient_portal_consentrecord", "clinic_isolation_consent")
    + enable_rls_sql("patient_portal_datarequest", "clinic_isolation_datareq")
)

REVERSE = (
    disable_rls_sql("patient_portal_datarequest", "clinic_isolation_datareq")
    + disable_rls_sql("patient_portal_consentrecord", "clinic_isolation_consent")
)


class Migration(migrations.Migration):
    dependencies = [("patient_portal", "0001_phase_15_20")]
    operations = [migrations.RunSQL(sql=FORWARD, reverse_sql=REVERSE)]
