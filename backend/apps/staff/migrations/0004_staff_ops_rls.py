from django.db import migrations

from apps.core.rls import disable_rls_sql, enable_rls_sql

FORWARD = (
    enable_rls_sql("staff_shift", "clinic_isolation_staff_shift")
    + enable_rls_sql("staff_attendance", "clinic_isolation_staff_attendance")
    + enable_rls_sql("staff_leaverequest", "clinic_isolation_staff_leave")
)

REVERSE = (
    disable_rls_sql("staff_leaverequest", "clinic_isolation_staff_leave")
    + disable_rls_sql("staff_attendance", "clinic_isolation_staff_attendance")
    + disable_rls_sql("staff_shift", "clinic_isolation_staff_shift")
)


class Migration(migrations.Migration):
    dependencies = [("staff", "0003_shift_attendance_leave")]
    operations = [migrations.RunSQL(sql=FORWARD, reverse_sql=REVERSE)]
