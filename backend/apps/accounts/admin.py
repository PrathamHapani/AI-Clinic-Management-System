from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from .models import User


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    ordering = ("email",)
    list_display = ("email", "phone", "full_name", "is_active", "is_platform_admin")
    search_fields = ("email", "phone", "full_name")

    fieldsets = (
        (None, {"fields": ("email", "phone", "password")}),
        ("Personal info", {"fields": ("full_name",)}),
        ("Permissions", {"fields": (
            "is_active", "is_staff", "is_superuser", "is_platform_admin",
            "groups", "user_permissions",
        )}),
        ("Dates", {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = (
        (None, {
            "classes": ("wide",),
            "fields": ("email", "phone", "full_name",
                       "usable_password", "password1", "password2"),
        }),
    )