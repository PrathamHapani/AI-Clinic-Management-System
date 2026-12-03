from __future__ import annotations

from rest_framework import serializers

from apps.appointments.models import Appointment
from apps.doctors.models import DoctorAvailability, DoctorAvailabilityException


class DoctorAvailabilitySerializer(serializers.ModelSerializer):
    class Meta:
        model = DoctorAvailability
        fields = (
            "id",
            "doctor",
            "weekday",
            "start_time",
            "end_time",
            "slot_minutes",
            "is_active",
        )


class DoctorAvailabilityExceptionSerializer(serializers.ModelSerializer):
    class Meta:
        model = DoctorAvailabilityException
        fields = (
            "id",
            "doctor",
            "date",
            "start_time",
            "end_time",
            "reason",
            "note",
        )


class AppointmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Appointment
        fields = (
            "id",
            "patient",
            "doctor",
            "starts_at",
            "ends_at",
            "status",
            "token_no",
            "is_overbook",
            "reason",
            "notes",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class AppointmentLimitedSerializer(serializers.ModelSerializer):
    class Meta:
        model = Appointment
        fields = (
            "id",
            "patient",
            "doctor",
            "starts_at",
            "ends_at",
            "status",
            "token_no",
        )
        read_only_fields = fields


class BookAppointmentSerializer(serializers.Serializer):
    patient_id = serializers.UUIDField()
    doctor_id = serializers.UUIDField()
    starts_at = serializers.DateTimeField()
    ends_at = serializers.DateTimeField()
    reason = serializers.CharField(required=False, allow_blank=True, default="")
    notes = serializers.CharField(required=False, allow_blank=True, default="")
    is_overbook = serializers.BooleanField(required=False, default=False)


class RescheduleSerializer(serializers.Serializer):
    starts_at = serializers.DateTimeField()
    ends_at = serializers.DateTimeField()
