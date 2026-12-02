from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import F, Q
from django.utils import timezone
from django.utils.text import slugify

from accounts.models import phone_validator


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
    contact_phone = models.CharField(max_length=20, blank=True, validators=[phone_validator])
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
        validators=[MinValueValidator(Decimal("1.00")), MaxValueValidator(Decimal("999999.99"))],
    )
    quantity = models.PositiveIntegerField(
        "available units",
        default=1,
        validators=[MinValueValidator(1), MaxValueValidator(10000)],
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
        constraints = [
            models.CheckConstraint(
                condition=Q(daily_rate__gte=Decimal("1.00")),
                name="rentalitem_daily_rate_gte_1",
            ),
            models.CheckConstraint(
                condition=Q(quantity__gte=1),
                name="rentalitem_quantity_gte_1",
            ),
        ]

    def __str__(self):
        return f"{self.title} (₱{self.daily_rate}/day)"

    @staticmethod
    def _peak_concurrent_units(qs, range_start=None, range_end=None):
        """Return peak concurrent booked units across bookings in qs (clamped to optional range)."""
        overlaps = list(qs.values_list("start_date", "end_date", "quantity"))
        if not overlaps:
            return 0
        events = []
        for b_start, b_end, qty in overlaps:
            eff_start = max(b_start, range_start) if range_start else b_start
            eff_end = min(b_end, range_end) if range_end else b_end
            if eff_start <= eff_end:
                events.append((eff_start, 1, qty))
                events.append((eff_end + timedelta(days=1), -1, qty))
        events.sort(key=lambda ev: (ev[0], ev[1]))
        current = 0
        peak = 0
        for _, sign, qty in events:
            current += sign * qty
            if current > peak:
                peak = current
        return peak

    def booked_quantity_for_range(self, start_date, end_date, exclude_booking_pk=None):
        """Return peak concurrent units already reserved (pending or confirmed) within [start_date, end_date]."""
        qs = self.bookings.filter(
            status__in=[Booking.Status.PENDING, Booking.Status.CONFIRMED],
            start_date__lte=end_date,
            end_date__gte=start_date,
        )
        if exclude_booking_pk:
            qs = qs.exclude(pk=exclude_booking_pk)
        return self._peak_concurrent_units(qs, range_start=start_date, range_end=end_date)

    def available_quantity_for_range(self, start_date, end_date, exclude_booking_pk=None):
        """Return remaining unbooked units for [start_date, end_date]."""
        booked = self.booked_quantity_for_range(start_date, end_date, exclude_booking_pk=exclude_booking_pk)
        return max(0, self.quantity - booked)

    def peak_active_booked_quantity(self):
        """Return peak concurrent units across active upcoming/ongoing reservations."""
        qs = self.bookings.filter(
            status__in=[Booking.Status.PENDING, Booking.Status.CONFIRMED],
            end_date__gte=timezone.localdate(),
        )
        return self._peak_concurrent_units(qs)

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
    quantity = models.PositiveIntegerField(
        default=1,
        validators=[MinValueValidator(1), MaxValueValidator(10000)],
    )
    total_price = models.DecimalField("total price (PHP)", max_digits=12, decimal_places=2)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    notes = models.TextField(blank=True, help_text="Pickup time, event details, or questions for the owner.")
    owner_notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(end_date__gte=F("start_date")),
                name="booking_end_date_gte_start_date",
            ),
            models.CheckConstraint(
                condition=Q(quantity__gte=1),
                name="booking_quantity_gte_1",
            ),
            models.CheckConstraint(
                condition=Q(total_price__gte=Decimal("0.00")),
                name="booking_total_price_gte_0",
            ),
        ]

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
