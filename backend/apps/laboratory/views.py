from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.db import set_clinic_context
from apps.core.permissions import IsClinicMember
from apps.core.services import has_permission
from apps.doctors.models import DoctorProfile
from apps.laboratory.models import LabOrder, LabOrderItem, LabOrderStatus, LabTest, LabTestParameter
from apps.laboratory.services import (
    LabError,
    create_lab_order,
    enter_results,
    transition_order,
    verify_results,
    visible_results,
)
from apps.patients.models import Patient


class LabAccess(IsClinicMember):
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
            for c in (
                "laboratory.manage",
                "laboratory.view",
                "laboratory.view_limited",
                "laboratory.view_own",
            )
        )


class LabTestCatalogView(APIView):
    permission_classes = [LabAccess]

    def get(self, request):
        set_clinic_context(request.clinic.id)
        tests = LabTest.objects.filter(clinic=request.clinic, is_active=True)
        return Response(
            [{"id": str(t.id), "code": t.code, "name": t.name, "price": str(t.price)} for t in tests]
        )

    def post(self, request):
        if not has_permission(
            user=request.user,
            clinic=request.clinic,
            clinic_roles=request.clinic_roles,
            code="laboratory.manage",
        ) and "clinic_admin" not in request.clinic_roles:
            # catalogue managed by lab tech / clinic admin via manage or admin role
            if "lab_tech" not in request.clinic_roles and "clinic_admin" not in request.clinic_roles:
                return Response({"detail": "Forbidden"}, status=403)
        set_clinic_context(request.clinic.id)
        t = LabTest.objects.create(
            clinic=request.clinic,
            created_by=request.user,
            code=request.data["code"],
            name=request.data["name"],
            price=request.data.get("price", 0),
            sample_type=request.data.get("sample_type", ""),
        )
        for p in request.data.get("parameters") or []:
            LabTestParameter.objects.create(
                clinic=request.clinic,
                created_by=request.user,
                test=t,
                name=p["name"],
                unit=p.get("unit", ""),
                ref_low=p.get("ref_low"),
                ref_high=p.get("ref_high"),
            )
        return Response({"id": str(t.id), "code": t.code}, status=201)


class LabOrderListCreateView(APIView):
    permission_classes = [LabAccess]

    def get(self, request):
        from apps.core.list_helpers import paginated_response

        set_clinic_context(request.clinic.id)
        qs = (
            LabOrder.objects.filter(clinic=request.clinic)
            .select_related("patient", "doctor")
            .order_by("-created_at")
        )
        return paginated_response(
            request=request,
            view=self,
            queryset=qs,
            serialize_many=lambda page: [
                {"id": str(o.id), "status": o.status, "patient": str(o.patient_id)} for o in page
            ],
        )

    def post(self, request):
        set_clinic_context(request.clinic.id)
        patient = Patient.objects.filter(clinic=request.clinic, id=request.data.get("patient_id")).first()
        doctor = DoctorProfile.objects.filter(clinic=request.clinic, id=request.data.get("doctor_id")).first()
        try:
            order = create_lab_order(
                clinic=request.clinic,
                actor=request.user,
                patient=patient,
                doctor=doctor,
                test_ids=request.data.get("test_ids") or [],
                clinic_roles=request.clinic_roles,
                request=request,
            )
        except Exception as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response({"id": str(order.id), "status": order.status}, status=201)


class LabCollectView(APIView):
    permission_classes = [LabAccess]

    def post(self, request, order_id):
        try:
            order = transition_order(
                clinic=request.clinic,
                actor=request.user,
                order_id=order_id,
                to_status=LabOrderStatus.SAMPLE_COLLECTED,
                clinic_roles=request.clinic_roles,
                request=request,
            )
        except Exception as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response({"id": str(order.id), "status": order.status})


class LabEnterResultsView(APIView):
    permission_classes = [LabAccess]

    def post(self, request, order_item_id):
        try:
            rows = enter_results(
                clinic=request.clinic,
                actor=request.user,
                order_item_id=order_item_id,
                values=request.data.get("values") or {},
                clinic_roles=request.clinic_roles,
                request=request,
            )
        except Exception as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response(
            [{"id": str(r.id), "flag": r.flag, "value": str(r.value)} for r in rows],
            status=201,
        )


class LabVerifyView(APIView):
    permission_classes = [LabAccess]

    def post(self, request, order_id):
        try:
            order = verify_results(
                clinic=request.clinic,
                actor=request.user,
                order_id=order_id,
                allow_same_user=bool(request.data.get("allow_same_user")),
                clinic_roles=request.clinic_roles,
                request=request,
            )
        except Exception as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response({"id": str(order.id), "status": order.status})


class LabOrderResultsView(APIView):
    permission_classes = [LabAccess]

    def get(self, request, order_id):
        set_clinic_context(request.clinic.id)
        order = LabOrder.objects.filter(clinic=request.clinic, id=order_id).first()
        if order is None:
            return Response({"detail": "Not found"}, status=404)
        rows = visible_results(
            clinic=request.clinic, order=order, viewer_roles=request.clinic_roles
        )
        return Response(
            [
                {
                    "id": str(r.id),
                    "parameter": r.parameter.name,
                    "value": str(r.value),
                    "flag": r.flag,
                    "verified": r.verified_at is not None,
                    "preliminary": r.verified_at is None,
                }
                for r in rows
            ]
        )
