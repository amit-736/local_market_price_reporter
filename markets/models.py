from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models
from django.urls import reverse
from django.utils import timezone

phone_validator = RegexValidator(r"^\+?[0-9\- ]{6,20}$", "Enter a valid phone number, for example 01712-345678.")


class Area(models.Model):
    """Neighbourhood or thana inside Dhaka Division. Admins can add new areas from the Areas page."""

    name = models.CharField(max_length=80, unique=True, help_text="Neighbourhood or thana, e.g. Karwan Bazar")
    city = models.CharField(max_length=80, default="Dhaka", help_text="City or district inside Dhaka Division")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    def clean(self):
        self.name = " ".join((self.name or "").split())
        if Area.objects.filter(name__iexact=self.name).exclude(pk=self.pk).exists():
            raise ValidationError({"name": f"An area named “{self.name}” already exists."})


class Market(models.Model):
    """Class diagram: Market (marketId, name, address, area, city, contactNumber, isActive).

    latitude/longitude were added so markets can be shown on the Dhaka Division map
    ("view location" use case).
    """

    name = models.CharField(max_length=120)
    address = models.CharField(max_length=255)
    area = models.ForeignKey(Area, on_delete=models.PROTECT, related_name="markets",
                             help_text="Add a missing area on the Areas page first.")
    city = models.CharField(max_length=80, default="Dhaka", help_text="City or district inside Dhaka Division")
    contact_number = models.CharField(max_length=20, blank=True, validators=[phone_validator])
    is_active = models.BooleanField(default=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name}, {self.area}"

    @property
    def market_id(self):
        return self.pk

    @property
    def has_location(self):
        return self.latitude is not None and self.longitude is not None

    def get_absolute_url(self):
        return reverse("markets:detail", args=[self.pk])

    def clean(self):
        if (self.latitude is None) != (self.longitude is None):
            raise ValidationError("Enter both latitude and longitude, or leave both empty.")
        if self.has_location:
            b = settings.DHAKA_DIVISION_BOUNDS
            if not (b["south"] <= float(self.latitude) <= b["north"] and b["west"] <= float(self.longitude) <= b["east"]):
                raise ValidationError("The location must be inside Dhaka Division.")
        if not self.area_id:
            return
        dup = Market.objects.filter(name__iexact=self.name.strip(), area_id=self.area_id).exclude(pk=self.pk)
        if dup.exists():
            raise ValidationError({"name": "A market with this name already exists in this area."})

    # ---- class diagram operations ---------------------------------------
    def update_details(self, name, address, area, **extra):
        self.name, self.address, self.area = name, address, area
        for k, v in extra.items():
            setattr(self, k, v)
        self.full_clean()
        self.save()
        return True

    def get_price_reports(self):
        return self.price_reports.approved().select_related("product")
