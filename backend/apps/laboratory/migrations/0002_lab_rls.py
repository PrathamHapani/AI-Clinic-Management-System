from django.db import migrations

from apps.core.rls import disable_rls_sql, enable_rls_sql

FORWARD = (
    enable_rls_sql("laboratory_labtest", "clinic_isolation_labtest")
    + enable_rls_sql("laboratory_labtestparameter", "clinic_isolation_labparam")
    + enable_rls_sql("laboratory_laborder", "clinic_isolation_laborder")
    + enable_rls_sql("laboratory_laborderitem", "clinic_isolation_laborderitem")
    + enable_rls_sql("laboratory_labresult", "clinic_isolation_labresult")
)

REVERSE = (
    disable_rls_sql("laboratory_labresult", "clinic_isolation_labresult")
    + disable_rls_sql("laboratory_laborderitem", "clinic_isolation_laborderitem")
    + disable_rls_sql("laboratory_laborder", "clinic_isolation_laborder")
    + disable_rls_sql("laboratory_labtestparameter", "clinic_isolation_labparam")
    + disable_rls_sql("laboratory_labtest", "clinic_isolation_labtest")
)


class Migration(migrations.Migration):
    dependencies = [("laboratory", "0001_initial")]
    operations = [migrations.RunSQL(sql=FORWARD, reverse_sql=REVERSE)]
