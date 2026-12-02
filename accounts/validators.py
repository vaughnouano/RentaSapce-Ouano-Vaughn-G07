from io import BytesIO

from django import forms
from django.core.files.uploadedfile import UploadedFile
from PIL import Image, UnidentifiedImageError

MAX_UPLOAD_SIZE = 5 * 1024 * 1024
ALLOWED_IMAGE_EXT = {"jpg", "jpeg", "png", "webp"}
ALLOWED_DOC_EXT = {"pdf", "jpg", "jpeg", "png"}


def _verify_image_bytes(file_obj):
    try:
        file_obj.seek(0)
        data = file_obj.read()
        file_obj.seek(0)
        with Image.open(BytesIO(data)) as img:
            img.verify()
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise forms.ValidationError("Upload a valid, non-corrupted JPG, PNG, or WEBP image.") from exc


def validate_image_upload(file_obj):
    """Verify uploaded image extension, size (<= 5 MB), and image integrity via Pillow."""
    if not file_obj or not isinstance(file_obj, UploadedFile):
        return file_obj
    ext = file_obj.name.rsplit(".", 1)[-1].lower() if "." in file_obj.name else ""
    if ext not in ALLOWED_IMAGE_EXT:
        raise forms.ValidationError("Upload a JPG, PNG, or WEBP image.")
    if hasattr(file_obj, "size") and file_obj.size > MAX_UPLOAD_SIZE:
        raise forms.ValidationError("Image is too large (max 5 MB).")
    _verify_image_bytes(file_obj)
    return file_obj


def validate_document_upload(file_obj):
    """Verify onboarding document extension, size (<= 5 MB), and PDF/image header."""
    if not file_obj or not isinstance(file_obj, UploadedFile):
        return file_obj
    ext = file_obj.name.rsplit(".", 1)[-1].lower() if "." in file_obj.name else ""
    if ext not in ALLOWED_DOC_EXT:
        raise forms.ValidationError("Upload a PDF, JPG or PNG file.")
    if hasattr(file_obj, "size") and file_obj.size > MAX_UPLOAD_SIZE:
        raise forms.ValidationError("File is too large (max 5 MB).")
    if ext == "pdf":
        file_obj.seek(0)
        header = file_obj.read(4)
        file_obj.seek(0)
        if header != b"%PDF":
            raise forms.ValidationError("Upload a valid PDF document.")
    else:
        _verify_image_bytes(file_obj)
    return file_obj
