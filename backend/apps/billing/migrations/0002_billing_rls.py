from django.db import migrations

from apps.core.rls import disable_rls_sql, enable_rls_sql

FORWARD = (
    enable_rls_sql("billing_billableservice", "clinic_isolation_billableservice")
    + enable_rls_sql("billing_invoice", "clinic_isolation_invoice")
    + enable_rls_sql("billing_invoiceitem", "clinic_isolation_invoiceitem")
    + enable_rls_sql("billing_payment", "clinic_isolation_payment")
    + enable_rls_sql("billing_refund", "clinic_isolation_refund")
)

REVERSE = (
    disable_rls_sql("billing_refund", "clinic_isolation_refund")
    + disable_rls_sql("billing_payment", "clinic_isolation_payment")
    + disable_rls_sql("billing_invoiceitem", "clinic_isolation_invoiceitem")
    + disable_rls_sql("billing_invoice", "clinic_isolation_invoice")
    + disable_rls_sql("billing_billableservice", "clinic_isolation_billableservice")
)


class Migration(migrations.Migration):
    dependencies = [("billing", "0001_initial")]
    operations = [migrations.RunSQL(sql=FORWARD, reverse_sql=REVERSE)]
