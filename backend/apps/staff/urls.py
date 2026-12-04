from django.urls import path

from apps.staff import views

urlpatterns = [
    path("staff/", views.StaffListInviteView.as_view()),
    path("staff/role/", views.StaffRoleAssignView.as_view()),
    path("staff/<uuid:user_id>/deactivate/", views.StaffDeactivateView.as_view()),
    path("shifts/", views.ShiftListCreateView.as_view()),
    path("attendance/", views.AttendanceListView.as_view()),
    path("attendance/check-in/", views.AttendanceCheckInView.as_view()),
    path("attendance/check-out/", views.AttendanceCheckOutView.as_view()),
    path("leave/", views.LeaveListCreateView.as_view()),
    path("leave/<uuid:leave_id>/approve/", views.LeaveApproveView.as_view()),
    path("leave/<uuid:leave_id>/reject/", views.LeaveRejectView.as_view()),
    path("leave/<uuid:leave_id>/cancel/", views.LeaveCancelView.as_view()),
]
