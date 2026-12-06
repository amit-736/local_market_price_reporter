from django.contrib import admin

from .models import PriceEvidence, PriceReport


class EvidenceInline(admin.TabularInline):
    model = PriceEvidence
    extra = 0


@admin.register(PriceReport)
class PriceReportAdmin(admin.ModelAdmin):
    list_display = ["id", "product", "market", "price", "report_date", "status", "source", "submitted_by"]
    list_filter = ["status", "source", "market"]
    search_fields = ["product__name", "market__name", "submitted_by__email"]
    inlines = [EvidenceInline]
