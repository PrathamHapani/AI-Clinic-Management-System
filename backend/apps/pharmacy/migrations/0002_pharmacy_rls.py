from django.db import migrations

from apps.core.rls import disable_rls_sql, enable_rls_sql

FORWARD = (
    enable_rls_sql("pharmacy_dispense", "clinic_isolation_dispense")
    + enable_rls_sql("pharmacy_dispenseitem", "clinic_isolation_dispenseitem")
)

REVERSE = (
    disable_rls_sql("pharmacy_dispenseitem", "clinic_isolation_dispenseitem")
    + disable_rls_sql("pharmacy_dispense", "clinic_isolation_dispense")
)


class Migration(migrations.Migration):
    dependencies = [("pharmacy", "0001_initial")]
    operations = [migrations.RunSQL(sql=FORWARD, reverse_sql=REVERSE)]
