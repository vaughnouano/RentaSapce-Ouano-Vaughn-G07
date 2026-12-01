from decimal import Decimal

from django import forms

from .models import RentalItem, Storefront

MAX_IMAGE_SIZE = 5 * 1024 * 1024
ALLOWED_IMAGE_EXT = {"jpg", "jpeg", "png", "webp"}


def validate_image_upload(file_obj):
    if not file_obj:
        return file_obj
    ext = file_obj.name.rsplit(".", 1)[-1].lower() if "." in file_obj.name else ""
    if ext not in ALLOWED_IMAGE_EXT:
        raise forms.ValidationError("Upload a JPG, PNG, or WEBP image.")
    if hasattr(file_obj, "size") and file_obj.size > MAX_IMAGE_SIZE:
        raise forms.ValidationError("Image is too large (max 5 MB).")
    return file_obj


def _style_fields(form):
    for field in form.fields.values():
        if isinstance(field.widget, forms.CheckboxInput):
            continue
        if not isinstance(field.widget, forms.FileInput):
            field.widget.attrs.setdefault("class", "input")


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

    def clean_daily_rate(self):
        rate = self.cleaned_data.get("daily_rate")
        if rate is not None and rate < Decimal("1.00"):
            raise forms.ValidationError("Daily rate must be at least ₱1.00.")
        return rate

    def clean_quantity(self):
        qty = self.cleaned_data.get("quantity")
        if qty is not None and qty < 1:
            raise forms.ValidationError("Quantity must be at least 1 unit.")
        return qty

    def clean_photo(self):
        return validate_image_upload(self.cleaned_data.get("photo"))
