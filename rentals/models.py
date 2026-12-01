from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils.text import slugify


class Category(models.Model):
    name = models.CharField(max_length=80, unique=True)
    slug = models.SlugField(max_length=90, unique=True, blank=True)
    description = models.TextField(blank=True)

    class Meta:
        verbose_name_plural = "categories"
        ordering = ["name"]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class Storefront(models.Model):
    owner = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="storefront",
    )
    name = models.CharField(max_length=120)
    tagline = models.CharField(max_length=180, blank=True)
    description = models.TextField(blank=True)
    location = models.CharField(max_length=120, help_text="City or area (e.g., Cebu City, Mandaue City)")
    contact_phone = models.CharField(max_length=20, blank=True)
    banner = models.ImageField(upload_to="storefronts/", blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class RentalItem(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="rental_items",
    )
    storefront = models.ForeignKey(
        Storefront,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="items",
    )
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name="items",
    )
    title = models.CharField(max_length=140)
    description = models.TextField()
    daily_rate = models.DecimalField(
        "daily rate (PHP)",
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("1.00"))],
    )
    quantity = models.PositiveIntegerField(
        "available units",
        default=1,
        validators=[MinValueValidator(1)],
    )
    location = models.CharField(max_length=120)
    rental_terms = models.TextField(
        blank=True,
        help_text="Pickup/handover instructions, ID requirements, late-return rules, etc.",
    )
    photo = models.ImageField(upload_to="rental_items/", blank=True, null=True)
    is_active = models.BooleanField("active listing", default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.title} (₱{self.daily_rate}/day)"
