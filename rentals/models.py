from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Sum
from django.utils import timezone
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

    def booked_quantity_for_range(self, start_date, end_date, exclude_booking_pk=None):
        """Return total units already reserved (pending or confirmed) overlapping [start_date, end_date]."""
        qs = self.bookings.filter(
            status__in=[Booking.Status.PENDING, Booking.Status.CONFIRMED],
            start_date__lte=end_date,
            end_date__gte=start_date,
        )
        if exclude_booking_pk:
            qs = qs.exclude(pk=exclude_booking_pk)
        return qs.aggregate(total=Sum("quantity"))["total"] or 0

    def available_quantity_for_range(self, start_date, end_date, exclude_booking_pk=None):
        """Return remaining unbooked units for [start_date, end_date]."""
        booked = self.booked_quantity_for_range(start_date, end_date, exclude_booking_pk=exclude_booking_pk)
        return max(0, self.quantity - booked)

    def upcoming_bookings(self):
        """Active upcoming reservations used to display live availability."""
        return self.bookings.filter(
            status__in=[Booking.Status.PENDING, Booking.Status.CONFIRMED],
            end_date__gte=timezone.localdate(),
        ).order_by("start_date")


class Booking(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        CONFIRMED = "confirmed", "Confirmed"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"
        REJECTED = "rejected", "Rejected"

    item = models.ForeignKey(
        RentalItem,
        on_delete=models.PROTECT,
        related_name="bookings",
    )
    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="bookings",
    )
    start_date = models.DateField()
    end_date = models.DateField()
    quantity = models.PositiveIntegerField(default=1, validators=[MinValueValidator(1)])
    total_price = models.DecimalField("total price (PHP)", max_digits=12, decimal_places=2)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    notes = models.TextField(blank=True, help_text="Pickup time, event details, or questions for the owner.")
    owner_notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    @property
    def rental_days(self):
        return (self.end_date - self.start_date).days + 1

    def compute_total_price(self):
        return Decimal(self.rental_days) * self.item.daily_rate * Decimal(self.quantity)

    def save(self, *args, **kwargs):
        if self.item_id and self.start_date and self.end_date:
            self.total_price = self.compute_total_price()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Booking #{self.pk} - {self.item.title} ({self.start_date} to {self.end_date})"
