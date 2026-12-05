from django.urls import path

from . import views

urlpatterns = [
    path("my/", views.my_sales, name="my_sales"),
    path("my/cart/add/", views.add_to_cart, name="sales_cart_add"),
    path("my/cart/update/<int:variant_id>/", views.update_cart_quantity, name="sales_cart_update"),
    path("my/cart/remove/<int:variant_id>/", views.remove_from_cart, name="sales_cart_remove"),
    path("my/complete/", views.complete_sale, name="sales_complete"),
    path("admin/", views.admin_sales, name="admin_sales"),
    path("payment/<int:payment_id>/check/", views.check_mpesa_status, name="sales_check_mpesa"),
]
