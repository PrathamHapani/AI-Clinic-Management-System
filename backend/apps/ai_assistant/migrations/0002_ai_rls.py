from django.db import migrations

from apps.core.rls import disable_rls_sql, enable_rls_sql

FORWARD = (
    enable_rls_sql("ai_assistant_airequest", "clinic_isolation_airequest")
    + enable_rls_sql("ai_assistant_aioutput", "clinic_isolation_aioutput")
)

REVERSE = (
    disable_rls_sql("ai_assistant_aioutput", "clinic_isolation_aioutput")
    + disable_rls_sql("ai_assistant_airequest", "clinic_isolation_airequest")
)


class Migration(migrations.Migration):
    dependencies = [("ai_assistant", "0001_phase_15_20")]
    operations = [migrations.RunSQL(sql=FORWARD, reverse_sql=REVERSE)]
