"""Area becomes a table so admins can add new areas. Existing markets keep their area."""
import django.db.models.deletion
import django.utils.timezone
from django.db import migrations, models


def text_to_area(apps, schema_editor):
    Area = apps.get_model("markets", "Area")
    Market = apps.get_model("markets", "Market")
    for m in Market.objects.all():
        name = (m.area or "Other").strip() or "Other"
        area, _ = Area.objects.get_or_create(name=name, defaults={"city": m.city or "Dhaka"})
        m.area_ref = area
        m.save(update_fields=["area_ref"])


def area_to_text(apps, schema_editor):
    Market = apps.get_model("markets", "Market")
    for m in Market.objects.select_related("area_ref"):
        m.area = m.area_ref.name if m.area_ref_id else ""
        m.save(update_fields=["area"])


class Migration(migrations.Migration):
    dependencies = [("markets", "0001_initial")]

    operations = [
        migrations.CreateModel(
            name="Area",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(help_text="Neighbourhood or thana, e.g. Karwan Bazar", max_length=80, unique=True)),
                ("city", models.CharField(default="Dhaka", help_text="City or district inside Dhaka Division", max_length=80)),
                ("is_active", models.BooleanField(default=True)),
                ("created_at", models.DateTimeField(default=django.utils.timezone.now)),
            ],
            options={"ordering": ["name"]},
        ),
        migrations.AddField(
            model_name="market",
            name="area_ref",
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.PROTECT, related_name="+", to="markets.area"),
        ),
        migrations.RunPython(text_to_area, area_to_text),
        migrations.RemoveField(model_name="market", name="area"),
        migrations.RenameField(model_name="market", old_name="area_ref", new_name="area"),
        migrations.AlterField(
            model_name="market",
            name="area",
            field=models.ForeignKey(help_text="Add a missing area on the Areas page first.",
                                    on_delete=django.db.models.deletion.PROTECT, related_name="markets", to="markets.area"),
        ),
    ]
