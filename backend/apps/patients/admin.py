from django.contrib import admin

from apps.patients.models import Patient


@admin.register(Patient)
class PatientAdmin(admin.ModelAdmin):
    list_display = ("mrn", "full_name", "clinic", "phone", "is_active", "created_at")
    list_filter = ("is_active", "sex", "clinic")
    search_fields = ("mrn", "full_name", "phone", "email")
    readonly_fields = ("id", "mrn", "created_at", "updated_at")
