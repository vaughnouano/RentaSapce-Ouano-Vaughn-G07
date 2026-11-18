from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("register/", views.register, name="register"),
    path("login/", views.RoleLoginView.as_view(), name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("dashboard/admin/", views.dashboard_admin, name="dashboard_admin"),
    path("dashboard/owner/", views.dashboard_owner, name="dashboard_owner"),
    path("dashboard/customer/", views.dashboard_customer, name="dashboard_customer"),
    path("dashboard/admin/verify/<int:pk>/<str:action>/", views.verify_owner, name="verify_owner"),
    path("dashboard/admin/documents/<int:pk>/<str:kind>/", views.verification_document, name="verification_document"),
    path("profile/", views.profile, name="profile"),
    path("profile/edit/", views.profile_edit, name="profile_edit"),
    path("profile/password/", views.password_change, name="password_change"),
]
