from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.core.files.storage import FileSystemStorage
from django.core.validators import FileExtensionValidator, RegexValidator
from django.db import models


def private_storage():
    """Verification documents are stored outside MEDIA_ROOT (never publicly served)."""
    return FileSystemStorage(location=settings.PRIVATE_MEDIA_ROOT)


phone_validator = RegexValidator(
    r"^\+?[0-9\s\-]{7,15}$", "Enter a valid contact number (7-15 digits, may start with +)."
)


class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = "admin", "Platform Admin"
        OWNER = "owner", "Rental Business Owner"
        CUSTOMER = "customer", "Customer / Renter"

    class Verification(models.TextChoices):
        NOT_REQUIRED = "n/a", "Not required"
        PENDING = "pending", "Pending review"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"

    email = models.EmailField("email address", unique=True)
    role = models.CharField(max_length=10, choices=Role.choices, default=Role.CUSTOMER)
    phone = models.CharField("contact number", max_length=20, blank=True, validators=[phone_validator])
    profile_photo = models.ImageField(upload_to="profiles/", blank=True, null=True)

    # Business-owner onboarding (charter: valid ID + proof of inventory ownership)
    business_name = models.CharField(max_length=120, blank=True)
    valid_id = models.FileField(upload_to="verification/ids/", storage=private_storage, blank=True, null=True)
    proof_of_ownership = models.FileField(upload_to="verification/proof/", storage=private_storage, blank=True, null=True)
    verification_status = models.CharField(max_length=10, choices=Verification.choices, default=Verification.NOT_REQUIRED)

    def save(self, *args, **kwargs):
        self.email = (self.email or "").strip().lower()
        if self.is_superuser:
            self.role = self.Role.ADMIN
        super().save(*args, **kwargs)

    @property
    def is_admin_role(self):
        return self.role == self.Role.ADMIN

    @property
    def is_owner(self):
        return self.role == self.Role.OWNER

    @property
    def is_customer(self):
        return self.role == self.Role.CUSTOMER

    @property
    def display_name(self):
        return self.get_full_name() or self.username

    def __str__(self):
        return f"{self.username} ({self.get_role_display()})"
