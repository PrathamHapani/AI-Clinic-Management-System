from __future__ import annotations

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.db import set_clinic_context
from apps.staff.permissions import StaffManagePermission, StaffSelfOrManagePermission
from apps.staff.selectors import list_attendance, list_leave, list_shifts, list_staff
from apps.staff.serializers import (
    LeaveCreateSerializer,
    RoleAssignSerializer,
    ShiftCreateSerializer,
    StaffInviteSerializer,
)
from apps.staff.services import (
    StaffError,
    approve_leave,
    assign_role,
    cancel_leave,
    check_in,
    check_out,
    create_shift,
    deactivate_staff,
    invite_staff,
    reject_leave,
    request_leave,
)


class StaffListInviteView(APIView):
    permission_classes = [StaffSelfOrManagePermission]

    def get(self, request):
        set_clinic_context(request.clinic.id)
        rows = list_staff(
            clinic=request.clinic, actor=request.user, clinic_roles=request.clinic_roles
        )
        return Response(
            [
                {
                    "id": str(s.id),
                    "user_id": str(s.user_id),
                    "email": s.user.email,
                    "full_name": s.user.full_name,
                    "employee_code": s.employee_code,
                    "designation": s.designation,
                    "is_active": s.is_active,
                }
                for s in rows
            ]
        )

    def post(self, request):
        if not StaffManagePermission().has_permission(request, self):
            return Response({"detail": "Forbidden."}, status=403)
        ser = StaffInviteSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            profile = invite_staff(
                clinic=request.clinic, actor=request.user, request=request, **ser.validated_data
            )
        except StaffError as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response({"id": str(profile.id), "user_id": str(profile.user_id)}, status=201)


class StaffRoleAssignView(APIView):
    permission_classes = [StaffManagePermission]

    def post(self, request):
        ser = RoleAssignSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            m = assign_role(
                clinic=request.clinic, actor=request.user, request=request, **ser.validated_data
            )
        except StaffError as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response({"membership_id": str(m.id), "role": m.role})


class StaffDeactivateView(APIView):
    permission_classes = [StaffManagePermission]

    def post(self, request, user_id):
        try:
            profile = deactivate_staff(
                clinic=request.clinic,
                actor=request.user,
                user_id=user_id,
                request=request,
            )
        except StaffError as exc:
            return Response({"detail": str(exc)}, status=400)
        except Exception:
            return Response({"detail": "Not found."}, status=404)
        return Response({"id": str(profile.id), "is_active": False})


class ShiftListCreateView(APIView):
    permission_classes = [StaffSelfOrManagePermission]
    allow_own_write = False

    def get(self, request):
        set_clinic_context(request.clinic.id)
        rows = list_shifts(
            clinic=request.clinic, actor=request.user, clinic_roles=request.clinic_roles
        )
        return Response(
            [
                {
                    "id": str(s.id),
                    "staff_id": str(s.staff_id),
                    "starts_at": s.starts_at.isoformat(),
                    "ends_at": s.ends_at.isoformat(),
                    "status": s.status,
                }
                for s in rows
            ]
        )

    def post(self, request):
        if not StaffManagePermission().has_permission(request, self):
            return Response({"detail": "Forbidden."}, status=403)
        ser = ShiftCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            shift = create_shift(
                clinic=request.clinic, actor=request.user, request=request, **ser.validated_data
            )
        except StaffError as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response({"id": str(shift.id)}, status=201)


class AttendanceListView(APIView):
    permission_classes = [StaffSelfOrManagePermission]
    allow_own_write = True

    def get(self, request):
        set_clinic_context(request.clinic.id)
        rows = list_attendance(
            clinic=request.clinic, actor=request.user, clinic_roles=request.clinic_roles
        )
        return Response(
            [
                {
                    "id": str(a.id),
                    "staff_id": str(a.staff_id),
                    "check_in": a.check_in.isoformat(),
                    "check_out": a.check_out.isoformat() if a.check_out else None,
                    "source": a.source,
                }
                for a in rows
            ]
        )


class AttendanceCheckInView(APIView):
    permission_classes = [StaffSelfOrManagePermission]
    allow_own_write = True

    def post(self, request):
        staff_id = request.data.get("staff_id")
        if staff_id and not StaffManagePermission().has_permission(request, self):
            return Response({"detail": "Forbidden."}, status=403)
        try:
            row = check_in(
                clinic=request.clinic,
                actor=request.user,
                staff_id=staff_id,
                request=request,
            )
        except StaffError as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response({"id": str(row.id), "check_in": row.check_in.isoformat()}, status=201)


class AttendanceCheckOutView(APIView):
    permission_classes = [StaffSelfOrManagePermission]
    allow_own_write = True

    def post(self, request):
        staff_id = request.data.get("staff_id")
        if staff_id and not StaffManagePermission().has_permission(request, self):
            return Response({"detail": "Forbidden."}, status=403)
        try:
            row = check_out(
                clinic=request.clinic,
                actor=request.user,
                staff_id=staff_id,
                request=request,
            )
        except StaffError as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response(
            {
                "id": str(row.id),
                "check_out": row.check_out.isoformat() if row.check_out else None,
            }
        )


class LeaveListCreateView(APIView):
    permission_classes = [StaffSelfOrManagePermission]
    allow_own_write = True

    def get(self, request):
        set_clinic_context(request.clinic.id)
        rows = list_leave(
            clinic=request.clinic, actor=request.user, clinic_roles=request.clinic_roles
        )
        return Response(
            [
                {
                    "id": str(r.id),
                    "staff_id": str(r.staff_id),
                    "leave_type": r.leave_type,
                    "starts_on": r.starts_on.isoformat(),
                    "ends_on": r.ends_on.isoformat(),
                    "status": r.status,
                }
                for r in rows
            ]
        )

    def post(self, request):
        ser = LeaveCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        manage = StaffManagePermission().has_permission(request, self)
        from apps.staff.models import StaffProfile

        set_clinic_context(request.clinic.id)
        own = StaffProfile.objects.filter(clinic=request.clinic, user=request.user).first()
        if not manage and (
            own is None or str(own.id) != str(ser.validated_data["staff_id"])
        ):
            return Response({"detail": "Forbidden."}, status=403)
        try:
            leave = request_leave(
                clinic=request.clinic, actor=request.user, request=request, **ser.validated_data
            )
        except StaffError as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response({"id": str(leave.id), "status": leave.status}, status=201)


class LeaveApproveView(APIView):
    permission_classes = [StaffManagePermission]

    def post(self, request, leave_id):
        try:
            leave, conflicts = approve_leave(
                clinic=request.clinic,
                actor=request.user,
                leave_id=leave_id,
                request=request,
            )
        except StaffError as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response(
            {"id": str(leave.id), "status": leave.status, "conflicting_appointments": conflicts}
        )


class LeaveRejectView(APIView):
    permission_classes = [StaffManagePermission]

    def post(self, request, leave_id):
        try:
            leave = reject_leave(
                clinic=request.clinic, actor=request.user, leave_id=leave_id, request=request
            )
        except StaffError as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response({"id": str(leave.id), "status": leave.status})


class LeaveCancelView(APIView):
    permission_classes = [StaffSelfOrManagePermission]
    allow_own_write = True

    def post(self, request, leave_id):
        set_clinic_context(request.clinic.id)
        from apps.staff.models import LeaveRequest, StaffProfile

        leave = LeaveRequest.objects.filter(clinic=request.clinic, id=leave_id).first()
        if leave is None:
            return Response({"detail": "Not found."}, status=404)
        manage = StaffManagePermission().has_permission(request, self)
        own = StaffProfile.objects.filter(clinic=request.clinic, user=request.user).first()
        if not manage and (own is None or leave.staff_id != own.id):
            return Response({"detail": "Forbidden."}, status=403)
        try:
            leave = cancel_leave(
                clinic=request.clinic, actor=request.user, leave_id=leave_id, request=request
            )
        except StaffError as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response({"id": str(leave.id), "status": leave.status})
