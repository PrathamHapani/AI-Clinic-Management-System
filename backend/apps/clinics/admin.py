from django.contrib import admin

from .models import Clinic, ClinicMembership


@admin.register(Clinic)
class ClinicAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "timezone", "ai_enabled", "is_active")
    search_fields = ("name", "code")


@admin.register(ClinicMembership)
class ClinicMembershipAdmin(admin.ModelAdmin):
    list_display = ("user", "clinic", "role", "is_active")
    list_filter = ("clinic", "role", "is_active")
    search_fields = ("user__email", "user__full_name")
    autocomplete_fields = ("user",)