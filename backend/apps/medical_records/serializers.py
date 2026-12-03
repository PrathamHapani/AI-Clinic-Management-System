from rest_framework import serializers

from apps.medical_records.models import (
    Diagnosis,
    Encounter,
    EncounterAddendum,
    VitalSign,
)


class EncounterSerializer(serializers.ModelSerializer):
    class Meta:
        model = Encounter
        fields = (
            "id",
            "patient",
            "doctor",
            "appointment",
            "chief_complaint",
            "examination",
            "assessment",
            "plan",
            "status",
            "signed_at",
            "signed_by",
            "created_at",
        )
        read_only_fields = fields


class EncounterWriteSerializer(serializers.Serializer):
    patient_id = serializers.UUIDField()
    doctor_id = serializers.UUIDField()
    appointment_id = serializers.UUIDField(required=False, allow_null=True)
    chief_complaint = serializers.CharField(required=False, allow_blank=True, default="")
    examination = serializers.CharField(required=False, allow_blank=True, default="")
    assessment = serializers.CharField(required=False, allow_blank=True, default="")
    plan = serializers.CharField(required=False, allow_blank=True, default="")


class EncounterUpdateSerializer(serializers.Serializer):
    chief_complaint = serializers.CharField(required=False)
    examination = serializers.CharField(required=False)
    assessment = serializers.CharField(required=False)
    plan = serializers.CharField(required=False)


class AddendumSerializer(serializers.ModelSerializer):
    class Meta:
        model = EncounterAddendum
        fields = ("id", "text", "author", "created_at")
        read_only_fields = fields


class VitalSignSerializer(serializers.ModelSerializer):
    class Meta:
        model = VitalSign
        fields = (
            "id",
            "height_cm",
            "weight_kg",
            "systolic_bp",
            "diastolic_bp",
            "pulse",
            "temperature_c",
            "spo2",
            "recorded_at",
        )
        read_only_fields = ("id", "recorded_at")


class DiagnosisSerializer(serializers.ModelSerializer):
    class Meta:
        model = Diagnosis
        fields = ("id", "code", "text", "diagnosis_type")
