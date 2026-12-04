from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path


def health(request):
    return JsonResponse({"status": "ok"})


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", health),
    path("api/", include("apps.accounts.urls")),
    path("api/", include("apps.patients.urls")),
    path("api/", include("apps.appointments.urls")),
    path("api/", include("apps.medical_records.urls")),
    path("api/", include("apps.prescriptions.urls")),
    path("api/", include("apps.laboratory.urls")),
    path("api/", include("apps.billing.urls")),
    path("api/", include("apps.inventory.urls")),
    path("api/", include("apps.pharmacy.urls")),
    path("api/", include("apps.staff.urls")),
    path("api/", include("apps.reports.urls")),
    path("api/", include("apps.patient_portal.urls")),
    path("api/", include("apps.ai_assistant.urls")),
]
