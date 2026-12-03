from django.urls import path

from apps.inventory import views

urlpatterns = [
    path("inventory/items/", views.ItemListCreateView.as_view()),
    path("inventory/suppliers/", views.SupplierListCreateView.as_view()),
    path("inventory/purchase-orders/", views.PurchaseOrderCreateView.as_view()),
    path("inventory/purchase-orders/<uuid:po_id>/receive/", views.PurchaseOrderReceiveView.as_view()),
    path("inventory/low-stock/", views.LowStockView.as_view()),
    path("inventory/expiring/", views.ExpiringView.as_view()),
]
