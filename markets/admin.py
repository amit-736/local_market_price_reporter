from django.contrib import admin

from .models import Area, Market


@admin.register(Area)
class AreaAdmin(admin.ModelAdmin):
    list_display = ["name", "city", "is_active"]
    search_fields = ["name", "city"]


@admin.register(Market)
class MarketAdmin(admin.ModelAdmin):
    list_display = ["name", "area", "city", "is_active"]
    list_filter = ["area", "is_active"]
    search_fields = ["name", "area__name", "address"]
