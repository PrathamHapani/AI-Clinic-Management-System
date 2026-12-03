from django.contrib import admin

from apps.appointments.models import Appointment, AppointmentStatusHistory, DoctorDayToken


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = (
        "starts_at",
        "ends_at",
        "status",
        "doctor",
        "patient",
        "token_no",
        "is_overbook",
        "clinic",
    )
    list_filter = ("status", "is_overbook", "clinic")
    search_fields = ("reason", "notes")
    readonly_fields = ("id", "created_at", "updated_at")


@admin.register(AppointmentStatusHistory)
class AppointmentStatusHistoryAdmin(admin.ModelAdmin):
    list_display = ("created_at", "appointment", "from_status", "to_status", "changed_by")
    readonly_fields = (
        "id",
        "clinic",
        "appointment",
        "from_status",
        "to_status",
        "changed_by",
        "note",
        "created_at",
        "updated_at",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(DoctorDayToken)
class DoctorDayTokenAdmin(admin.ModelAdmin):
    list_display = ("doctor", "day", "last_token", "clinic")
