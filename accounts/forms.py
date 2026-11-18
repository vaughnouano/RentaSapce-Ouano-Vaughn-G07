from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm

from .models import User

MAX_UPLOAD = 5 * 1024 * 1024
ALLOWED_EXT = {"pdf", "jpg", "jpeg", "png"}


def validate_document(f):
    ext = f.name.rsplit(".", 1)[-1].lower() if "." in f.name else ""
    if ext not in ALLOWED_EXT:
        raise forms.ValidationError("Upload a PDF, JPG or PNG file.")
    if f.size > MAX_UPLOAD:
        raise forms.ValidationError("File is too large (max 5 MB).")


def _email_taken(email, exclude_pk=None):
    qs = User.objects.filter(email__iexact=email)
    if exclude_pk:
        qs = qs.exclude(pk=exclude_pk)
    return qs.exists()


class RegistrationForm(UserCreationForm):
    ROLE_CHOICES = [
        (User.Role.CUSTOMER, "Customer / Renter - I want to rent items"),
        (User.Role.OWNER, "Rental Business Owner - I want to list items for rent"),
    ]
    role = forms.ChoiceField(choices=ROLE_CHOICES, initial=User.Role.CUSTOMER, label="I am a")
    valid_id = forms.FileField(required=False, validators=[validate_document], label="Valid government ID",
                               help_text="PDF, JPG or PNG, max 5 MB.")
    proof_of_ownership = forms.FileField(required=False, validators=[validate_document],
                                         label="Proof of inventory ownership",
                                         help_text="Receipts, photos of inventory, etc. PDF/JPG/PNG, max 5 MB.")

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "first_name", "last_name", "email", "phone", "role", "business_name")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ("first_name", "last_name", "email"):
            self.fields[name].required = True
        for name in ("business_name", "valid_id", "proof_of_ownership"):
            self.fields[name].widget.attrs["data-owner"] = "1"
        self.fields["business_name"].label = "Business name"
        for f in self.fields.values():
            if not isinstance(f.widget, (forms.FileInput, forms.Select)):
                f.widget.attrs.setdefault("class", "input")
            elif isinstance(f.widget, forms.Select):
                f.widget.attrs.setdefault("class", "input")

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if _email_taken(email):
            raise forms.ValidationError("An account with this email already exists.")
        return email

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("role") == User.Role.OWNER:
            for name, msg in (("business_name", "Business name is required for business owners."),
                              ("valid_id", "A valid ID is required for business owners."),
                              ("proof_of_ownership", "Proof of inventory ownership is required.")):
                if not cleaned.get(name):
                    self.add_error(name, msg)
        return cleaned

    def save(self, commit=True):
        user = super().save(commit=False)
        user.role = self.cleaned_data["role"]
        if user.role == User.Role.OWNER:
            user.verification_status = User.Verification.PENDING
            user.valid_id = self.cleaned_data["valid_id"]
            user.proof_of_ownership = self.cleaned_data["proof_of_ownership"]
        else:
            user.business_name = ""
        if commit:
            user.save()
        return user


class LoginForm(AuthenticationForm):
    username = forms.CharField(label="Username or email", widget=forms.TextInput(attrs={"autofocus": True, "class": "input"}))
    password = forms.CharField(widget=forms.PasswordInput(attrs={"class": "input"}))


class ProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ("first_name", "last_name", "email", "phone", "business_name", "profile_photo")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ("first_name", "last_name", "email"):
            self.fields[name].required = True
        if not self.instance.is_owner:
            del self.fields["business_name"]
        else:
            self.fields["business_name"].required = True
        for f in self.fields.values():
            if not isinstance(f.widget, forms.FileInput):
                f.widget.attrs.setdefault("class", "input")

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if _email_taken(email, exclude_pk=self.instance.pk):
            raise forms.ValidationError("Another account already uses this email.")
        return email

    def clean_profile_photo(self):
        photo = self.cleaned_data.get("profile_photo")
        if photo and hasattr(photo, "size") and photo.size > MAX_UPLOAD:
            raise forms.ValidationError("Image is too large (max 5 MB).")
        return photo
