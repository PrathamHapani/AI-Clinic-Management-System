from __future__ import annotations

from apps.core.services import has_permission
from apps.staff.models import Attendance, LeaveRequest, Shift, StaffProfile


def list_staff(*, clinic, actor, clinic_roles):
    qs = StaffProfile.objects.filter(clinic=clinic).select_related("user")
    if has_permission(
        user=actor, clinic=clinic, clinic_roles=clinic_roles, code="staff.manage"
    ):
        return qs.order_by("employee_code", "user__full_name")
    return qs.filter(user=actor)


def list_shifts(*, clinic, actor, clinic_roles):
    qs = Shift.objects.filter(clinic=clinic).select_related("staff", "staff__user")
    if has_permission(
        user=actor, clinic=clinic, clinic_roles=clinic_roles, code="staff.manage"
    ):
        return qs
    return qs.filter(staff__user=actor)


def list_attendance(*, clinic, actor, clinic_roles):
    qs = Attendance.objects.filter(clinic=clinic).select_related("staff", "staff__user")
    if has_permission(
        user=actor, clinic=clinic, clinic_roles=clinic_roles, code="staff.manage"
    ):
        return qs
    return qs.filter(staff__user=actor)


def list_leave(*, clinic, actor, clinic_roles):
    qs = LeaveRequest.objects.filter(clinic=clinic).select_related("staff", "staff__user")
    if has_permission(
        user=actor, clinic=clinic, clinic_roles=clinic_roles, code="staff.manage"
    ):
        return qs
    return qs.filter(staff__user=actor)
