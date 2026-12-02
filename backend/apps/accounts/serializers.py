from __future__ import annotations

from rest_framework import serializers

from apps.accounts.models import User


class MeUserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("id", "email", "phone", "full_name", "is_platform_admin")
        read_only_fields = fields
