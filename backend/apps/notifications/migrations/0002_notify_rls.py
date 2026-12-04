from django.db import migrations

from apps.core.rls import disable_rls_sql, enable_rls_sql

FORWARD = (
    enable_rls_sql("notifications_notificationtemplate", "clinic_isolation_notify_template")
    + enable_rls_sql("notifications_notification", "clinic_isolation_notification")
    + enable_rls_sql("notifications_channelpreference", "clinic_isolation_channelpref")
)

REVERSE = (
    disable_rls_sql("notifications_channelpreference", "clinic_isolation_channelpref")
    + disable_rls_sql("notifications_notification", "clinic_isolation_notification")
    + disable_rls_sql("notifications_notificationtemplate", "clinic_isolation_notify_template")
)


class Migration(migrations.Migration):
    dependencies = [("notifications", "0001_phase_15_20")]
    operations = [migrations.RunSQL(sql=FORWARD, reverse_sql=REVERSE)]
