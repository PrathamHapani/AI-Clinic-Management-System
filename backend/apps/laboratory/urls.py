from django.urls import path

from apps.laboratory import views

urlpatterns = [
    path("lab/tests/", views.LabTestCatalogView.as_view()),
    path("lab/orders/", views.LabOrderListCreateView.as_view()),
    path("lab/orders/<uuid:order_id>/collect-sample/", views.LabCollectView.as_view()),
    path("lab/orders/<uuid:order_id>/verify/", views.LabVerifyView.as_view()),
    path("lab/orders/<uuid:order_id>/results/", views.LabOrderResultsView.as_view()),
    path("lab/order-items/<uuid:order_item_id>/enter-results/", views.LabEnterResultsView.as_view()),
]
