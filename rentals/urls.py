from django.urls import path

from . import views

urlpatterns = [
    path("browse/", views.browse_items, name="browse_items"),
    path("items/<int:pk>/", views.item_detail, name="item_detail"),
    path("items/<int:item_pk>/book/", views.booking_create, name="booking_create"),
    path("storefront/<int:owner_pk>/", views.storefront_detail, name="storefront_detail"),
    path("storefront/edit/", views.storefront_edit, name="storefront_edit"),
    path("my-items/", views.my_items, name="my_items"),
    path("items/new/", views.item_create, name="item_create"),
    path("items/<int:pk>/edit/", views.item_edit, name="item_edit"),
    path("items/<int:pk>/delete/", views.item_delete, name="item_delete"),
    path("bookings/", views.my_bookings, name="my_bookings"),
    path("bookings/<int:pk>/", views.booking_detail, name="booking_detail"),
    path("bookings/<int:pk>/edit/", views.booking_edit, name="booking_edit"),
    path("bookings/<int:pk>/delete/", views.booking_delete, name="booking_delete"),
    path("owner/bookings/", views.owner_bookings, name="owner_bookings"),
    path("owner/bookings/<int:pk>/<str:action>/", views.booking_update_status, name="booking_update_status"),
]
