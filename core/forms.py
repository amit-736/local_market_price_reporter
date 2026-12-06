from django import forms
from django.conf import settings
from django.core.exceptions import ValidationError
from PIL import Image, UnidentifiedImageError


class StyledFormMixin:
    """Adds Bootstrap classes to every widget and marks fields with errors."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            w = field.widget
            if isinstance(w, (forms.CheckboxInput, forms.RadioSelect)):
                css = "form-check-input"
            elif isinstance(w, (forms.Select, forms.SelectMultiple)):
                css = "form-select"
            else:
                css = "form-control"
            existing = w.attrs.get("class", "")
            w.attrs["class"] = f"{existing} {css}".strip()

    def full_clean(self):
        # Mark invalid fields after validation (never validate inside __init__: subclasses
        # still adjust fields, e.g. choices or required, after calling super().__init__()).
        super().full_clean()
        for name in self.errors:
            if name in self.fields:
                w = self.fields[name].widget
                if "is-invalid" not in w.attrs.get("class", ""):
                    w.attrs["class"] = (w.attrs.get("class", "") + " is-invalid").strip()
                w.attrs["aria-invalid"] = "true"


def validate_evidence_image(f):
    """Evidence must be a real JPEG/PNG/WEBP image no larger than EVIDENCE_MAX_BYTES."""
    max_bytes = settings.EVIDENCE_MAX_BYTES
    if f.size > max_bytes:
        raise ValidationError(f"“{f.name}” is larger than {max_bytes // (1024 * 1024)} MB. Choose a smaller photo.")
    try:
        pos = f.tell() if hasattr(f, "tell") else 0
        img = Image.open(f)
        fmt = img.format
        img.verify()
        f.seek(pos)
    except (UnidentifiedImageError, OSError, SyntaxError):
        raise ValidationError(f"“{f.name}” is not a readable image. Upload a JPG, PNG or WEBP photo.")
    if fmt not in settings.EVIDENCE_ALLOWED_FORMATS:
        raise ValidationError(f"“{f.name}” is a {fmt} file. Upload a JPG, PNG or WEBP photo.")


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleImageField(forms.FileField):
    """Optional multi-file image field (Django pattern for multiple uploads)."""

    def __init__(self, *args, max_files=3, **kwargs):
        self.max_files = max_files
        kwargs.setdefault("widget", MultipleFileInput(attrs={"accept": "image/jpeg,image/png,image/webp"}))
        kwargs.setdefault("required", False)
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        if not data or not any(data if isinstance(data, (list, tuple)) else [data]):
            if self.required:
                raise ValidationError(self.error_messages["required"], code="required")
            return []
        files = data if isinstance(data, (list, tuple)) else [data]
        files = [f for f in files if f]
        if len(files) > self.max_files:
            raise ValidationError(f"Upload at most {self.max_files} photos.")
        single = super().clean
        cleaned = [single(f, initial) for f in files]
        for f in cleaned:
            validate_evidence_image(f)
        return cleaned
