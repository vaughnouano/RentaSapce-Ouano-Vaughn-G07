from django.contrib import admin

from .models import Category, RentalItem, Storefront


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Storefront)
class StorefrontAdmin(admin.ModelAdmin):
    list_display = ("name", "owner", "location", "updated_at")
    search_fields = ("name", "location", "owner__username")


@admin.register(RentalItem)
class RentalItemAdmin(admin.ModelAdmin):
    list_display = ("title", "owner", "category", "daily_rate", "quantity", "location", "is_active")
    list_filter = ("category", "is_active")
    search_fields = ("title", "location", "owner__username", "owner__business_name")
