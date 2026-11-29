from django.urls import path
from . import views

urlpatterns = [
    path("", views.product_list, name="product_list"),
    path("partner/", views.partner_catalogue, name="partner_catalogue"),
    path("add/", views.product_create, name="product_create"),
    path("<int:product_id>/edit/", views.product_edit, name="product_edit"),
    path("<int:product_id>/archive/", views.product_archive, name="product_archive"),
    path("<int:product_id>/restore/", views.product_restore, name="product_restore"),
]
