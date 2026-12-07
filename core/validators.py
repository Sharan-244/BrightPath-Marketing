"""Shared validation and safe file-handling utilities."""
from __future__ import annotations

import os
import uuid
from io import BytesIO
from urllib.parse import urlparse

from django import forms
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import InMemoryUploadedFile
from django.core.validators import URLValidator
from django.utils.deconstruct import deconstructible
from PIL import Image, UnidentifiedImageError

ALLOWED_PIL_FORMATS = {
    "JPEG": ".jpg",
    "PNG": ".png",
    "WEBP": ".webp",
}


@deconstructible
class SafeUploadPath:
    """Generate randomized UUID-based storage paths for uploaded files."""

    def __init__(self, subdir: str):
        self.subdir = subdir.strip("/")

    def __call__(self, instance, filename: str) -> str:
        ext = os.path.splitext(filename or "")[1].lower()
        if ext not in settings.ALLOWED_IMAGE_EXTENSIONS:
            ext = ".png"
        return f"{self.subdir}/{uuid.uuid4().hex}{ext}"


def validate_safe_http_url(value: str) -> str:
    """Validate that a URL uses http or https only and normalize whitespace."""
    if not value:
        return ""
    cleaned = value.strip()
    validator = URLValidator(schemes=["http", "https"])
    validator(cleaned)
    parsed = urlparse(cleaned)
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
        raise ValidationError("Enter a valid http:// or https:// URL.")
    return cleaned


def validate_and_sanitize_image(uploaded_file) -> InMemoryUploadedFile:
    """
    Validate file size, extension, and genuine raster image content via Pillow.
    Re-saves image bytes without arbitrary metadata to prevent payload smuggling.
    """
    if not uploaded_file:
        return uploaded_file

    max_bytes = getattr(settings, "MAX_IMAGE_UPLOAD_BYTES", 2 * 1024 * 1024)
    if uploaded_file.size > max_bytes:
        max_mb = max_bytes / (1024 * 1024)
        raise ValidationError(
            f"Image file is too large ({uploaded_file.size // 1024} KB). "
            f"Maximum allowed size is {max_mb:.1f} MB."
        )

    ext = os.path.splitext(getattr(uploaded_file, "name", "") or "")[1].lower()
    if ext not in settings.ALLOWED_IMAGE_EXTENSIONS:
        raise ValidationError(
            "Unsupported image file type. Allowed formats: JPG, JPEG, PNG, and WebP."
        )

    try:
        uploaded_file.seek(0)
        with Image.open(uploaded_file) as img:
            img.verify()

        uploaded_file.seek(0)
        with Image.open(uploaded_file) as img:
            fmt = (img.format or "").upper()
            if fmt not in ALLOWED_PIL_FORMATS:
                raise ValidationError(
                    "Invalid image format. Allowed formats: JPEG, PNG, and WebP."
                )

            # Re-encode cleanly into memory without metadata/EXIF scripts
            out_buffer = BytesIO()
            clean_ext = ALLOWED_PIL_FORMATS[fmt]
            save_format = fmt
            if fmt == "JPEG" and img.mode in ("RGBA", "P", "LA"):
                img = img.convert("RGB")
            img.save(out_buffer, format=save_format)
            out_buffer.seek(0)
    except ValidationError:
        raise
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise ValidationError(
            "The uploaded file could not be verified as a valid image."
        ) from exc

    safe_name = f"{uuid.uuid4().hex}{clean_ext}"
    content_type = f"image/{'jpeg' if fmt == 'JPEG' else fmt.lower()}"
    return InMemoryUploadedFile(
        file=out_buffer,
        field_name=getattr(uploaded_file, "field_name", "image"),
        name=safe_name,
        content_type=content_type,
        size=out_buffer.getbuffer().nbytes,
        charset=None,
    )


class SafeImageField(forms.ImageField):
    """
    ImageField that enforces file size and extension limits BEFORE Pillow parses bytes,
    and re-encodes valid raster uploads with UUID filenames.
    """

    def to_python(self, data):
        if data in self.empty_values:
            return None
        if hasattr(data, "size"):
            max_bytes = getattr(settings, "MAX_IMAGE_UPLOAD_BYTES", 2 * 1024 * 1024)
            if data.size > max_bytes:
                max_mb = max_bytes / (1024 * 1024)
                raise ValidationError(
                    f"Image file is too large ({data.size // 1024} KB). "
                    f"Maximum allowed size is {max_mb:.1f} MB."
                )
        ext = os.path.splitext(getattr(data, "name", "") or "")[1].lower()
        if ext and ext not in settings.ALLOWED_IMAGE_EXTENSIONS:
            raise ValidationError(
                "Unsupported image file type. Allowed formats: JPG, JPEG, PNG, and WebP."
            )
        parsed = super().to_python(data)
        if parsed and hasattr(parsed, "read"):
            return validate_and_sanitize_image(parsed)
        return parsed
