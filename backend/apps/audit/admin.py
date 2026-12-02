from django.contrib import admin

from apps.audit.models import AuditEvent


@admin.register(AuditEvent)
class AuditEventAdmin(admin.ModelAdmin):
    list_display = ("at", "action", "actor", "clinic", "entity_type", "entity_id", "ip")
    list_filter = ("action", "entity_type")
    search_fields = ("action", "entity_id", "entity_type")
    readonly_fields = (
        "id",
        "clinic",
        "actor",
        "action",
        "entity_type",
        "entity_id",
        "ip",
        "at",
        "metadata",
    )
    ordering = ("-at",)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
