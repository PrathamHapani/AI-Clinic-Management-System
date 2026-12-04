from __future__ import annotations

import csv
import io
from datetime import date, timedelta

from django.http import HttpResponse
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.services import client_ip
from apps.audit.services import log_event
from apps.core.db import set_clinic_context
from apps.core.permissions import IsClinicMember
from apps.core.services import has_permission
from apps.reports import selectors


def _range(request, clinic):
    tz = selectors._clinic_tz(clinic)
    today = timezone.now().astimezone(tz).date()
    day_from = date.fromisoformat(request.query_params["from"]) if request.query_params.get("from") else today - timedelta(days=30)
    day_to = date.fromisoformat(request.query_params["to"]) if request.query_params.get("to") else today
    return day_from, day_to


class ReportAccess(IsClinicMember):
    codes = frozenset(
        {"reports.manage", "reports.view", "reports.view_limited", "reports.view_own"}
    )

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        return any(
            has_permission(
                user=request.user,
                clinic=request.clinic,
                clinic_roles=request.clinic_roles,
                code=c,
            )
            for c in self.codes
        )


class AppointmentsReportView(APIView):
    permission_classes = [ReportAccess]

    def get(self, request):
        set_clinic_context(request.clinic.id)
        day_from, day_to = _range(request, request.clinic)
        doctor_id = request.query_params.get("doctor_id")
        if has_permission(
            user=request.user,
            clinic=request.clinic,
            clinic_roles=request.clinic_roles,
            code="reports.view_own",
        ) and not has_permission(
            user=request.user,
            clinic=request.clinic,
            clinic_roles=request.clinic_roles,
            code="reports.manage",
        ):
            from apps.doctors.models import DoctorProfile

            doc = DoctorProfile.objects.filter(clinic=request.clinic, user=request.user).first()
            doctor_id = str(doc.id) if doc else doctor_id
        data = selectors.appointment_report(
            clinic=request.clinic, day_from=day_from, day_to=day_to, doctor_id=doctor_id
        )
        if request.query_params.get("format") == "csv":
            return _csv_response(
                request,
                "appointments",
                [["metric", "value"], ["total", data["total"]], ["no_show_rate", data["no_show_rate"]]],
            )
        return Response(data)


class RevenueReportView(APIView):
    permission_classes = [ReportAccess]

    def get(self, request):
        if not any(
            has_permission(
                user=request.user,
                clinic=request.clinic,
                clinic_roles=request.clinic_roles,
                code=c,
            )
            for c in ("reports.manage", "reports.view")
        ):
            return Response({"detail": "Forbidden."}, status=403)
        set_clinic_context(request.clinic.id)
        day_from, day_to = _range(request, request.clinic)
        data = selectors.revenue_report(clinic=request.clinic, day_from=day_from, day_to=day_to)
        if request.query_params.get("format") == "csv":
            return _csv_response(
                request,
                "revenue",
                [["metric", "value"]] + [[k, v] for k, v in data.items() if k != "by_method"],
            )
        return Response(data)


class PatientsReportView(APIView):
    permission_classes = [ReportAccess]

    def get(self, request):
        if not any(
            has_permission(
                user=request.user,
                clinic=request.clinic,
                clinic_roles=request.clinic_roles,
                code=c,
            )
            for c in ("reports.manage", "reports.view")
        ):
            return Response({"detail": "Forbidden."}, status=403)
        set_clinic_context(request.clinic.id)
        day_from, day_to = _range(request, request.clinic)
        return Response(
            selectors.patient_report(clinic=request.clinic, day_from=day_from, day_to=day_to)
        )


class InventoryReportView(APIView):
    permission_classes = [ReportAccess]

    def get(self, request):
        set_clinic_context(request.clinic.id)
        return Response(selectors.inventory_report(clinic=request.clinic))


class LaboratoryReportView(APIView):
    permission_classes = [ReportAccess]

    def get(self, request):
        set_clinic_context(request.clinic.id)
        day_from, day_to = _range(request, request.clinic)
        return Response(
            selectors.laboratory_report(clinic=request.clinic, day_from=day_from, day_to=day_to)
        )


class DashboardView(APIView):
    permission_classes = [ReportAccess]

    def get(self, request):
        set_clinic_context(request.clinic.id)
        day_from, day_to = _range(request, request.clinic)
        return Response(
            selectors.dashboard_for_roles(
                clinic=request.clinic,
                actor=request.user,
                clinic_roles=request.clinic_roles,
                day_from=day_from,
                day_to=day_to,
            )
        )


def _csv_response(request, name, rows):
    log_event(
        action="reports.csv_export",
        actor=request.user,
        clinic=request.clinic,
        entity_type="report",
        entity_id=name,
        ip=client_ip(request),
        metadata={"rows": len(rows)},
    )
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerows(rows)
    resp = HttpResponse(buf.getvalue(), content_type="text/csv")
    resp["Content-Disposition"] = f'attachment; filename="{name}.csv"'
    return resp
