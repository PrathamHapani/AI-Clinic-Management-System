from django.urls import path

from apps.appointments import views

urlpatterns = [
    path("doctors/availability/", views.AvailabilityListCreateView.as_view()),
    path(
        "doctors/availability-exceptions/",
        views.AvailabilityExceptionListCreateView.as_view(),
    ),
    path("appointments/slots/", views.SlotListView.as_view()),
    path("appointments/", views.AppointmentListCreateView.as_view()),
    path("appointments/today/", views.TodayQueueView.as_view()),
    path("appointments/<uuid:appointment_id>/", views.AppointmentDetailView.as_view()),
    path("appointments/<uuid:appointment_id>/check-in/", views.CheckInView.as_view()),
    path("appointments/<uuid:appointment_id>/start/", views.StartView.as_view()),
    path("appointments/<uuid:appointment_id>/complete/", views.CompleteView.as_view()),
    path("appointments/<uuid:appointment_id>/cancel/", views.CancelView.as_view()),
    path("appointments/<uuid:appointment_id>/no-show/", views.NoShowView.as_view()),
    path(
        "appointments/<uuid:appointment_id>/reschedule/",
        views.RescheduleView.as_view(),
    ),
]
