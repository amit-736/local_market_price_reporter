"""Category becomes a table (admins can add categories) and products get a photo.

Existing products keep their category: each old text value becomes a Category row.
"""
import django.db.models.deletion
import django.utils.timezone
from django.db import migrations, models

import products.models

ICONS = {
    "Rice & Grains": "fa-wheat-awn",
    "Vegetables": "fa-carrot",
    "Lentils & Pulses": "fa-seedling",
    "Cooking Oil": "fa-bottle-droplet",
    "Eggs, Fish & Meat": "fa-egg",
    "Spices": "fa-pepper-hot",
    "Sugar & Salt": "fa-cubes-stacked",
    "Dairy": "fa-cow",
    "Fruits": "fa-apple-whole",
}


def text_to_category(apps, schema_editor):
    Category = apps.get_model("products", "Category")
    Product = apps.get_model("products", "Product")
    for p in Product.objects.all():
        name = (p.category or "Other").strip() or "Other"
        cat, _ = Category.objects.get_or_create(name=name, defaults={"icon": ICONS.get(name, "fa-basket-shopping")})
        p.category_ref = cat
        p.save(update_fields=["category_ref"])


def category_to_text(apps, schema_editor):
    Product = apps.get_model("products", "Product")
    for p in Product.objects.select_related("category_ref"):
        p.category = p.category_ref.name if p.category_ref_id else "Other"
        p.save(update_fields=["category"])


class Migration(migrations.Migration):
    dependencies = [("products", "0001_initial")]

    operations = [
        migrations.CreateModel(
            name="Category",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=40, unique=True)),
                ("icon", models.CharField(choices=products.models.CategoryIcon.choices, default="fa-basket-shopping",
                                          help_text="Shown next to products in this category.", max_length=30)),
                ("is_active", models.BooleanField(default=True)),
                ("created_at", models.DateTimeField(default=django.utils.timezone.now)),
            ],
            options={"ordering": ["name"], "verbose_name_plural": "categories"},
        ),
        migrations.AddField(
            model_name="product",
            name="category_ref",
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.PROTECT, related_name="+",
                                    to="products.category"),
        ),
        migrations.RunPython(text_to_category, category_to_text),
        migrations.RemoveField(model_name="product", name="category"),
        migrations.RenameField(model_name="product", old_name="category_ref", new_name="category"),
        migrations.AlterField(
            model_name="product",
            name="category",
            field=models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="products",
                                    to="products.category"),
        ),
        migrations.AddField(
            model_name="product",
            name="image",
            field=models.ImageField(blank=True, help_text="A clear photo of the product. JPG, PNG or WEBP, up to 5 MB.",
                                    upload_to=products.models.product_image_upload_to),
        ),
    ]
