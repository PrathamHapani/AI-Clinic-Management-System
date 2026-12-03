from django.db import migrations

from apps.core.rls import disable_rls_sql, enable_rls_sql

FORWARD = (
    enable_rls_sql("inventory_item", "clinic_isolation_inventory_item")
    + enable_rls_sql("inventory_supplier", "clinic_isolation_supplier")
    + enable_rls_sql("inventory_purchaseorder", "clinic_isolation_po")
    + enable_rls_sql("inventory_purchaseorderitem", "clinic_isolation_poi")
    + enable_rls_sql("inventory_stockbatch", "clinic_isolation_stockbatch")
    + enable_rls_sql("inventory_stockmovement", "clinic_isolation_stockmovement")
)

REVERSE = (
    disable_rls_sql("inventory_stockmovement", "clinic_isolation_stockmovement")
    + disable_rls_sql("inventory_stockbatch", "clinic_isolation_stockbatch")
    + disable_rls_sql("inventory_purchaseorderitem", "clinic_isolation_poi")
    + disable_rls_sql("inventory_purchaseorder", "clinic_isolation_po")
    + disable_rls_sql("inventory_supplier", "clinic_isolation_supplier")
    + disable_rls_sql("inventory_item", "clinic_isolation_inventory_item")
)


class Migration(migrations.Migration):
    dependencies = [("inventory", "0001_initial")]
    operations = [migrations.RunSQL(sql=FORWARD, reverse_sql=REVERSE)]
