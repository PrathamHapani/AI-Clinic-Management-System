from __future__ import annotations

from rest_framework import serializers

from apps.core.services import has_permission
from apps.patients.models import Patient


class PatientWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Patient
        fields = (
            "full_name",
            "date_of_birth",
            "sex",
            "phone",
            "email",
            "address_line",
            "city",
            "state",
            "pincode",
            "emergency_contact_name",
            "emergency_contact_phone",
            "blood_group",
            "is_active",
        )


class PatientSerializer(serializers.ModelSerializer):
    class Meta:
        model = Patient
        fields = (
            "id",
            "mrn",
            "full_name",
            "date_of_birth",
            "sex",
            "phone",
            "email",
            "address_line",
            "city",
            "state",
            "pincode",
            "emergency_contact_name",
            "emergency_contact_phone",
            "blood_group",
            "is_active",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class PatientLimitedSerializer(serializers.ModelSerializer):
    """Fewer fields for roles with patients.view_limited only."""

    class Meta:
        model = Patient
        fields = (
            "id",
            "mrn",
            "full_name",
            "date_of_birth",
            "sex",
            "phone",
            "is_active",
        )
        read_only_fields = fields


def serializer_for_request(request):
    roles = getattr(request, "clinic_roles", frozenset())
    if has_permission(
        user=request.user,
        clinic=request.clinic,
        clinic_roles=roles,
        code="patients.manage",
    ):
        return PatientSerializer
    return PatientLimitedSerializer
