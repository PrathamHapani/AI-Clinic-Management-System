from rest_framework import serializers

from apps.clinics.models import Role
from apps.staff.models import LeaveType


class StaffInviteSerializer(serializers.Serializer):
    email = serializers.EmailField()
    full_name = serializers.CharField(max_length=150)
    role = serializers.ChoiceField(choices=Role.choices)
    password = serializers.CharField(min_length=8, write_only=True)
    employee_code = serializers.CharField(max_length=32, required=False, allow_blank=True)
    designation = serializers.CharField(max_length=100, required=False, allow_blank=True)
    joined_on = serializers.DateField(required=False, allow_null=True)


class RoleAssignSerializer(serializers.Serializer):
    user_id = serializers.UUIDField()
    role = serializers.ChoiceField(choices=Role.choices)


class ShiftCreateSerializer(serializers.Serializer):
    staff_id = serializers.UUIDField()
    starts_at = serializers.DateTimeField()
    ends_at = serializers.DateTimeField()


class LeaveCreateSerializer(serializers.Serializer):
    staff_id = serializers.UUIDField()
    leave_type = serializers.ChoiceField(choices=LeaveType.choices)
    starts_on = serializers.DateField()
    ends_on = serializers.DateField()
    reason = serializers.CharField(max_length=500, required=False, allow_blank=True)
