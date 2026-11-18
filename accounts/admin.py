from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class RentaUserAdmin(UserAdmin):
    list_display = ("username", "email", "role", "verification_status", "is_active", "date_joined")
    list_filter = ("role", "verification_status", "is_active")
    fieldsets = UserAdmin.fieldsets + (
        ("RentaSpace", {"fields": ("role", "phone", "profile_photo", "business_name", "valid_id", "proof_of_ownership", "verification_status")}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (("RentaSpace", {"fields": ("email", "role")}),)
