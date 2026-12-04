from __future__ import annotations

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.patients.models import Patient
from apps.patients.permissions import PatientAccessPermission
from apps.patients.selectors import get_patient, search_patients
from apps.patients.serializers import (
    PatientWriteSerializer,
    serializer_for_request,
)
from apps.patients.services import (
    audit_patient_read,
    create_patient,
    deactivate_patient,
    update_patient,
)


class PatientListCreateView(APIView):
    permission_classes = [PatientAccessPermission]

    def get(self, request):
        from apps.core.pagination import ClinicPageNumberPagination

        qs = search_patients(
            clinic=request.clinic,
            query=request.query_params.get("q", ""),
            active_only=request.query_params.get("active", "1") != "0",
        )
        paginator = ClinicPageNumberPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        ser = serializer_for_request(request)
        return paginator.get_paginated_response(ser(page, many=True).data)

    def post(self, request):
        serializer = PatientWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        patient = create_patient(
            clinic=request.clinic,
            actor=request.user,
            request=request,
            **serializer.validated_data,
        )
        out = serializer_for_request(request)
        return Response(out(patient).data, status=status.HTTP_201_CREATED)


class PatientDetailView(APIView):
    permission_classes = [PatientAccessPermission]

    def get(self, request, patient_id):
        patient = get_patient(clinic=request.clinic, patient_id=patient_id)
        if patient is None:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)
        audit_patient_read(
            clinic=request.clinic,
            actor=request.user,
            patient=patient,
            request=request,
        )
        out = serializer_for_request(request)
        return Response(out(patient).data)

    def patch(self, request, patient_id):
        serializer = PatientWriteSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        try:
            patient = update_patient(
                clinic=request.clinic,
                actor=request.user,
                patient_id=patient_id,
                request=request,
                **serializer.validated_data,
            )
        except Patient.DoesNotExist:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)
        out = serializer_for_request(request)
        return Response(out(patient).data)

    def delete(self, request, patient_id):
        """Soft-deactivate (no hard delete of patient rows)."""
        try:
            patient = deactivate_patient(
                clinic=request.clinic,
                actor=request.user,
                patient_id=patient_id,
                request=request,
            )
        except Patient.DoesNotExist:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)
        return Response({"detail": "ok", "id": str(patient.id), "is_active": False})
