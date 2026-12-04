from __future__ import annotations

from datetime import date

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.appointments.models import Appointment
from apps.appointments.permissions import AppointmentAccessPermission
from apps.appointments.selectors import available_slots, get_appointment, todays_queue
from apps.appointments.serializers import (
    AppointmentLimitedSerializer,
    AppointmentSerializer,
    BookAppointmentSerializer,
    DoctorAvailabilityExceptionSerializer,
    DoctorAvailabilitySerializer,
    RescheduleSerializer,
)
from apps.appointments.services import (
    AppointmentError,
    book_appointment,
    cancel_appointment,
    check_in_appointment,
    complete_appointment,
    mark_no_show,
    reschedule_appointment,
    start_consultation,
)
from apps.audit.services import log_event
from apps.accounts.services import client_ip
from apps.core.db import set_clinic_context
from apps.core.services import has_permission
from apps.doctors.models import DoctorAvailability, DoctorAvailabilityException, DoctorProfile
from apps.patients.models import Patient


def _ser(request):
    if has_permission(
        user=request.user,
        clinic=request.clinic,
        clinic_roles=getattr(request, "clinic_roles", frozenset()),
        code="appointments.manage",
    ):
        return AppointmentSerializer
    return AppointmentLimitedSerializer


class AvailabilityListCreateView(APIView):
    permission_classes = [AppointmentAccessPermission]

    def get(self, request):
        set_clinic_context(request.clinic.id)
        qs = DoctorAvailability.objects.filter(clinic=request.clinic)
        doctor_id = request.query_params.get("doctor")
        if doctor_id:
            qs = qs.filter(doctor_id=doctor_id)
        return Response(DoctorAvailabilitySerializer(qs, many=True).data)

    def post(self, request):
        if not has_permission(
            user=request.user,
            clinic=request.clinic,
            clinic_roles=request.clinic_roles,
            code="appointments.manage",
        ):
            return Response({"detail": "Forbidden."}, status=403)
        ser = DoctorAvailabilitySerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        set_clinic_context(request.clinic.id)
        obj = DoctorAvailability.objects.create(
            clinic=request.clinic,
            created_by=request.user,
            **ser.validated_data,
        )
        return Response(DoctorAvailabilitySerializer(obj).data, status=201)


class AvailabilityExceptionListCreateView(APIView):
    permission_classes = [AppointmentAccessPermission]

    def get(self, request):
        set_clinic_context(request.clinic.id)
        qs = DoctorAvailabilityException.objects.filter(clinic=request.clinic)
        return Response(DoctorAvailabilityExceptionSerializer(qs, many=True).data)

    def post(self, request):
        if not has_permission(
            user=request.user,
            clinic=request.clinic,
            clinic_roles=request.clinic_roles,
            code="appointments.manage",
        ):
            return Response({"detail": "Forbidden."}, status=403)
        ser = DoctorAvailabilityExceptionSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        set_clinic_context(request.clinic.id)
        obj = DoctorAvailabilityException.objects.create(
            clinic=request.clinic,
            created_by=request.user,
            **ser.validated_data,
        )
        return Response(DoctorAvailabilityExceptionSerializer(obj).data, status=201)


class SlotListView(APIView):
    permission_classes = [AppointmentAccessPermission]

    def get(self, request):
        doctor_id = request.query_params.get("doctor")
        day = request.query_params.get("date")
        if not doctor_id or not day:
            return Response({"detail": "doctor and date are required."}, status=400)
        set_clinic_context(request.clinic.id)
        doctor = DoctorProfile.objects.filter(clinic=request.clinic, id=doctor_id).first()
        if doctor is None:
            return Response({"detail": "Doctor not found."}, status=404)
        slots = available_slots(
            clinic=request.clinic, doctor=doctor, on_date=date.fromisoformat(day)
        )
        return Response({"slots": slots})


class AppointmentListCreateView(APIView):
    permission_classes = [AppointmentAccessPermission]

    def get(self, request):
        from apps.core.list_helpers import paginated_response

        set_clinic_context(request.clinic.id)
        qs = (
            Appointment.objects.filter(clinic=request.clinic)
            .select_related("patient", "doctor", "doctor__user")
            .order_by("starts_at")
        )
        doctor_id = request.query_params.get("doctor")
        if doctor_id:
            qs = qs.filter(doctor_id=doctor_id)
        ser = _ser(request)
        return paginated_response(
            request=request, view=self, queryset=qs, serialize_many=lambda page: ser(page, many=True).data
        )

    def post(self, request):
        ser = BookAppointmentSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = ser.validated_data
        set_clinic_context(request.clinic.id)
        patient = Patient.objects.filter(
            clinic=request.clinic, id=data["patient_id"]
        ).first()
        doctor = DoctorProfile.objects.filter(
            clinic=request.clinic, id=data["doctor_id"]
        ).first()
        if patient is None or doctor is None:
            return Response({"detail": "Patient or doctor not found."}, status=404)
        try:
            appt = book_appointment(
                clinic=request.clinic,
                actor=request.user,
                patient=patient,
                doctor=doctor,
                starts_at=data["starts_at"],
                ends_at=data["ends_at"],
                reason=data.get("reason", ""),
                notes=data.get("notes", ""),
                is_overbook=data.get("is_overbook", False),
                clinic_roles=request.clinic_roles,
                request=request,
            )
        except AppointmentError as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response(_ser(request)(appt).data, status=201)


class AppointmentDetailView(APIView):
    permission_classes = [AppointmentAccessPermission]

    def get(self, request, appointment_id):
        set_clinic_context(request.clinic.id)
        appt = get_appointment(clinic=request.clinic, appointment_id=appointment_id)
        if appt is None:
            return Response({"detail": "Not found."}, status=404)
        log_event(
            action="appointment.read",
            actor=request.user,
            clinic=request.clinic,
            entity_type="appointment",
            entity_id=str(appt.id),
            ip=client_ip(request),
        )
        return Response(_ser(request)(appt).data)


class AppointmentActionView(APIView):
    permission_classes = [AppointmentAccessPermission]
    appointment_action = None
    handler = None

    def post(self, request, appointment_id):
        try:
            if self.handler is reschedule_appointment:
                ser = RescheduleSerializer(data=request.data)
                ser.is_valid(raise_exception=True)
                appt = reschedule_appointment(
                    clinic=request.clinic,
                    actor=request.user,
                    appointment_id=appointment_id,
                    starts_at=ser.validated_data["starts_at"],
                    ends_at=ser.validated_data["ends_at"],
                    request=request,
                )
            else:
                appt = self.handler(
                    clinic=request.clinic,
                    actor=request.user,
                    appointment_id=appointment_id,
                    request=request,
                )
        except Appointment.DoesNotExist:
            return Response({"detail": "Not found."}, status=404)
        except AppointmentError as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response(_ser(request)(appt).data)


class CheckInView(AppointmentActionView):
    appointment_action = "check_in"
    handler = staticmethod(check_in_appointment)


class StartView(AppointmentActionView):
    appointment_action = "start"
    handler = staticmethod(start_consultation)


class CompleteView(AppointmentActionView):
    appointment_action = "complete"
    handler = staticmethod(complete_appointment)


class CancelView(AppointmentActionView):
    appointment_action = "cancel"
    handler = staticmethod(cancel_appointment)


class NoShowView(AppointmentActionView):
    appointment_action = "no_show"
    handler = staticmethod(mark_no_show)


class RescheduleView(AppointmentActionView):
    appointment_action = "reschedule"
    handler = staticmethod(reschedule_appointment)


class TodayQueueView(APIView):
    permission_classes = [AppointmentAccessPermission]

    def get(self, request):
        set_clinic_context(request.clinic.id)
        qs = todays_queue(
            clinic=request.clinic,
            doctor_id=request.query_params.get("doctor"),
        )
        return Response(_ser(request)(qs, many=True).data)
