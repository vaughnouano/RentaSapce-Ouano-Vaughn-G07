from django.urls import path

from . import views

urlpatterns = [
    path("browse/", views.browse_items, name="browse_items"),
    path("items/<int:pk>/", views.item_detail, name="item_detail"),
    path("storefront/<int:owner_pk>/", views.storefront_detail, name="storefront_detail"),
    path("storefront/edit/", views.storefront_edit, name="storefront_edit"),
    path("my-items/", views.my_items, name="my_items"),
    path("items/new/", views.item_create, name="item_create"),
    path("items/<int:pk>/edit/", views.item_edit, name="item_edit"),
    path("items/<int:pk>/delete/", views.item_delete, name="item_delete"),
]
