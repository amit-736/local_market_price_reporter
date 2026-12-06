from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.urls import reverse
from django.utils import timezone


class CategoryIcon(models.TextChoices):
    BASKET = "fa-basket-shopping", "Basket (general)"
    WHEAT = "fa-wheat-awn", "Grain"
    CARROT = "fa-carrot", "Vegetable"
    SEEDLING = "fa-seedling", "Lentils / seeds"
    BOTTLE = "fa-bottle-droplet", "Bottle / oil"
    EGG = "fa-egg", "Egg"
    FISH = "fa-fish", "Fish"
    DRUMSTICK = "fa-drumstick-bite", "Meat"
    PEPPER = "fa-pepper-hot", "Spice"
    CUBES = "fa-cubes-stacked", "Sugar / salt"
    COW = "fa-cow", "Dairy"
    APPLE = "fa-apple-whole", "Fruit"
    BREAD = "fa-bread-slice", "Bakery"
    SOAP = "fa-pump-soap", "Household"


class Category(models.Model):
    """Product category. Admins can add new categories from the Categories page."""

    name = models.CharField(max_length=40, unique=True)
    icon = models.CharField(max_length=30, choices=CategoryIcon.choices, default=CategoryIcon.BASKET,
                            help_text="Shown next to products in this category.")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "categories"

    def __str__(self):
        return self.name

    def clean(self):
        self.name = " ".join((self.name or "").split())
        if Category.objects.filter(name__iexact=self.name).exclude(pk=self.pk).exists():
            raise ValidationError({"name": f"A category named “{self.name}” already exists."})


def product_image_upload_to(instance, filename):
    import os

    ext = os.path.splitext(filename)[1].lower() or ".jpg"
    return f"products/product-{timezone.now():%Y%m%d%H%M%S%f}{ext}"


class Unit(models.TextChoices):
    KG = "per kg", "per kg"
    LITRE = "per litre", "per litre"
    DOZEN = "per dozen", "per dozen"
    PIECE = "per piece", "per piece"
    GRAM_500 = "per 500 g", "per 500 g"
    PACKET = "per packet", "per packet"


class Product(models.Model):
    """Class diagram: Product (productId, name, brand, category, unit, description, isActive).

    `image` was added so every product has a photo in lists and on the submit page."""

    name = models.CharField(max_length=100)
    brand = models.CharField(max_length=80, blank=True, default="Local / Loose")
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="products")
    unit = models.CharField(max_length=20, choices=Unit.choices, default=Unit.KG)
    description = models.TextField(blank=True)
    image = models.ImageField(upload_to=product_image_upload_to, blank=True,
                              help_text="A clear photo of the product. JPG, PNG or WEBP, up to 5 MB.")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["name", "brand"]

    def __str__(self):
        return f"{self.name} ({self.brand}, {self.unit})" if self.brand else f"{self.name} ({self.unit})"

    @property
    def product_id(self):
        return self.pk

    def get_absolute_url(self):
        return reverse("products:detail", args=[self.pk])

    def clean(self):
        # Manage Product Information: checkDuplicate(name, brand)
        name = (self.name or "").strip()
        brand = (self.brand or "").strip()
        dup = Product.objects.filter(name__iexact=name, brand__iexact=brand).exclude(pk=self.pk)
        if dup.exists():
            raise ValidationError({"name": f"A product named “{name}” with brand “{brand}” already exists."})
        self.name, self.brand = name, brand

    @classmethod
    def search(cls, keyword, include_inactive=False):
        qs = cls.objects.all() if include_inactive else cls.objects.filter(is_active=True)
        keyword = (keyword or "").strip()
        if keyword:
            qs = qs.filter(Q(name__icontains=keyword) | Q(brand__icontains=keyword) | Q(category__name__icontains=keyword))
        return qs

    # ---- class diagram operations ---------------------------------------
    def update_details(self, name, brand, category, unit=None, description=None, is_active=None, image=None):
        self.name, self.brand, self.category = name, brand, category
        if image is not None:
            self.image = image
        if unit is not None:
            self.unit = unit
        if description is not None:
            self.description = description
        if is_active is not None:
            self.is_active = is_active
        self.full_clean()
        self.save()
        return True

    def get_price_reports(self):
        """Reports visible to the community (approved and awaiting review)."""
        from price_reports.models import PriceReport

        return self.price_reports.filter(status__in=PriceReport.VISIBLE_STATES).select_related("market", "submitted_by")

    def get_price_history(self):
        """Approved reports only; these are the ones used for statistics."""
        return self.price_reports.approved().select_related("market").order_by("report_date", "submitted_at")
