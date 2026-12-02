from datetime import timedelta
from decimal import Decimal

from django import forms
from django.utils import timezone

from accounts.models import User
from accounts.validators import validate_image_upload

from .models import Booking, RentalItem, Storefront

MAX_BOOKING_DAYS = 365
MAX_ADVANCE_DAYS = 730
MAX_TOTAL_PRICE = Decimal("9999999999.99")


def _style_fields(form):
    for field in form.fields.values():
        if isinstance(field.widget, forms.CheckboxInput):
            continue
        if not isinstance(field.widget, forms.FileInput):
            field.widget.attrs.setdefault("class", "input")


def _clean_required_text(value, label):
    text = (value or "").strip()
    if not text:
        raise forms.ValidationError(f"{label} cannot be blank.")
    return text


class StorefrontForm(forms.ModelForm):
    class Meta:
        model = Storefront
        fields = ("name", "tagline", "description", "location", "contact_phone", "banner")
        widgets = {
            "description": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["name"].required = True
        self.fields["location"].required = True
        _style_fields(self)

    def clean_name(self):
        return _clean_required_text(self.cleaned_data.get("name"), "Storefront name")

    def clean_location(self):
        return _clean_required_text(self.cleaned_data.get("location"), "Location")

    def clean_banner(self):
        return validate_image_upload(self.cleaned_data.get("banner"))


class RentalItemForm(forms.ModelForm):
    class Meta:
        model = RentalItem
        fields = (
            "title",
            "category",
            "daily_rate",
            "quantity",
            "location",
            "description",
            "rental_terms",
            "photo",
            "is_active",
        )
        widgets = {
            "description": forms.Textarea(attrs={"rows": 4}),
            "rental_terms": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ("title", "category", "daily_rate", "quantity", "location", "description"):
            self.fields[name].required = True
        _style_fields(self)

    def clean_title(self):
        return _clean_required_text(self.cleaned_data.get("title"), "Title")

    def clean_location(self):
        return _clean_required_text(self.cleaned_data.get("location"), "Location")

    def clean_description(self):
        return _clean_required_text(self.cleaned_data.get("description"), "Description")

    def clean_daily_rate(self):
        rate = self.cleaned_data.get("daily_rate")
        if rate is not None and rate < Decimal("1.00"):
            raise forms.ValidationError("Daily rate must be at least ₱1.00.")
        if rate is not None and rate > Decimal("999999.99"):
            raise forms.ValidationError("Daily rate cannot exceed ₱999,999.99.")
        return rate

    def clean_quantity(self):
        qty = self.cleaned_data.get("quantity")
        if qty is not None and qty < 1:
            raise forms.ValidationError("Quantity must be at least 1 unit.")
        if qty is not None and qty > 10000:
            raise forms.ValidationError("Quantity cannot exceed 10,000 units.")
        if qty is not None and self.instance and self.instance.pk:
            peak_booked = self.instance.peak_active_booked_quantity()
            if qty < peak_booked:
                raise forms.ValidationError(
                    f"Cannot reduce units to {qty}: {peak_booked} unit(s) are already reserved in active bookings."
                )
        return qty

    def clean_photo(self):
        return validate_image_upload(self.cleaned_data.get("photo"))


class BookingForm(forms.ModelForm):
    class Meta:
        model = Booking
        fields = ("start_date", "end_date", "quantity", "notes")
        widgets = {
            "start_date": forms.DateInput(attrs={"type": "date"}),
            "end_date": forms.DateInput(attrs={"type": "date"}),
            "notes": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, item=None, **kwargs):
        self.item = item
        super().__init__(*args, **kwargs)
        if not self.item and self.instance and self.instance.item_id:
            self.item = self.instance.item
        for name in ("start_date", "end_date", "quantity"):
            self.fields[name].required = True
        _style_fields(self)

    def clean(self):
        cleaned = super().clean()
        start_date = cleaned.get("start_date")
        end_date = cleaned.get("end_date")
        quantity = cleaned.get("quantity")

        today = timezone.localdate()
        max_future_date = today + timedelta(days=MAX_ADVANCE_DAYS)

        if start_date and start_date < today:
            self.add_error("start_date", "Start date cannot be in the past.")
        elif start_date and start_date > max_future_date:
            self.add_error("start_date", f"Start date cannot be more than {MAX_ADVANCE_DAYS} days in the future.")

        if start_date and end_date and end_date < start_date:
            self.add_error("end_date", "End date must be on or after the start date.")
        elif start_date and end_date and (end_date - start_date).days + 1 > MAX_BOOKING_DAYS:
            self.add_error("end_date", f"Reservations cannot exceed {MAX_BOOKING_DAYS} days.")

        if quantity is not None and quantity < 1:
            self.add_error("quantity", "Quantity must be at least 1 unit.")
        elif quantity is not None and quantity > 10000:
            self.add_error("quantity", "Quantity cannot exceed 10,000 units.")

        if self.item:
            if not self.item.is_active or self.item.owner.verification_status != User.Verification.APPROVED:
                raise forms.ValidationError("This rental item is currently unavailable for booking.")

        if (
            self.item
            and start_date
            and end_date
            and not self.errors
            and end_date >= start_date
            and quantity
            and quantity >= 1
        ):
            days = (end_date - start_date).days + 1
            estimated_total = Decimal(days) * self.item.daily_rate * Decimal(quantity)
            if estimated_total > MAX_TOTAL_PRICE:
                raise forms.ValidationError("Reservation total exceeds the maximum allowed amount.")

            exclude_pk = self.instance.pk if self.instance and self.instance.pk else None
            available = self.item.available_quantity_for_range(
                start_date, end_date, exclude_booking_pk=exclude_pk
            )
            if quantity > available:
                raise forms.ValidationError(
                    f"Only {available} unit(s) available from {start_date} to {end_date}. "
                    "Please choose different dates or fewer units."
                )
        return cleaned
