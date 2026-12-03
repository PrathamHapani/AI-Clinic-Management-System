from django.urls import path

from apps.pharmacy import views

urlpatterns = [
    path("pharmacy/dispense/", views.DispenseCreateView.as_view()),
]
