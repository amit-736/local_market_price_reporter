from datetime import timedelta
from decimal import Decimal

from django import forms
from django.utils import timezone

from core.forms import MultipleImageField, StyledFormMixin
from markets.models import Area, Market
from products.models import Product

MAX_AGE_DAYS = 60


def check_report_date(d):
    today = timezone.localdate()
    if d > today:
        raise forms.ValidationError("The date can't be in the future.")
    if d < today - timedelta(days=MAX_AGE_DAYS):
        raise forms.ValidationError(f"Only prices seen in the last {MAX_AGE_DAYS} days can be reported.")
    return d


class MarketChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, m):
        return f"{m.name} — {m.area}"


class PriceReportForm(StyledFormMixin, forms.Form):
    """Upload Information: submitPriceReport(productId, marketId, price, description) + evidence.

    The area and at least one evidence photo are required."""

    product = forms.ModelChoiceField(queryset=Product.objects.filter(is_active=True), widget=forms.RadioSelect,
                                     error_messages={"required": "Choose the product you saw.",
                                                     "invalid_choice": "Choose a product from the list."})
    area = forms.ModelChoiceField(queryset=Area.objects.filter(is_active=True, markets__is_active=True).distinct(),
                                  empty_label="Choose an area", label="Area",
                                  error_messages={"required": "Choose the area of the market."})
    market = MarketChoiceField(queryset=Market.objects.filter(is_active=True).select_related("area"), empty_label="Choose a market",
                               error_messages={"required": "Choose the market where you saw this price."})
    price = forms.DecimalField(label="Price (BDT)", min_value=Decimal("0.01"), max_value=Decimal("1000000"), decimal_places=2,
                               widget=forms.NumberInput(attrs={"step": "0.01", "inputmode": "decimal", "placeholder": "e.g. 75",
                                                               "data-required-message": "Enter the price you saw."}),
                               error_messages={"required": "Enter the price you saw."})
    report_date = forms.DateField(label="Date you saw this price",
                                  widget=forms.DateInput(attrs={"type": "date", "data-required-message": "Enter the date you saw this price."}),
                                  initial=timezone.localdate)
    description = forms.CharField(label="Description", max_length=500,
                                  widget=forms.Textarea(attrs={"rows": 3, "placeholder": "e.g. shop near the north gate, price on the board",
                                                               "data-required-message": "Add a short description, like where in the market you saw it."}),
                                  help_text="Where in the market, the shop, or anything that helps others check the price.")
    evidence = MultipleImageField(label="Evidence photos", max_files=3, required=True,
                                  error_messages={"required": "Add at least one photo of the product or its price tag."},
                                  help_text="1 to 3 photos of the product or price tag. JPG, PNG or WEBP, up to 5 MB each.")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["report_date"].widget.attrs["max"] = timezone.localdate().isoformat()

    def clean_report_date(self):
        return check_report_date(self.cleaned_data["report_date"])

    def clean(self):
        c = super().clean()
        area, market = c.get("area"), c.get("market")
        if area and market and market.area_id != area.pk:
            self.add_error("market", f"{market.name} isn't in {area.name}. Choose a market in that area.")
        return c

    def clean_description(self):
        d = " ".join(self.cleaned_data["description"].split())
        if len(d) < 5:
            raise forms.ValidationError("Add a short description (at least 5 characters).")
        return d


class RejectForm(StyledFormMixin, forms.Form):
    reason = forms.CharField(label="Reason for rejecting", max_length=255,
                             widget=forms.Textarea(attrs={"rows": 2, "placeholder": "e.g. Price doesn't match the photo of the price tag"}))


class CollectDataForm(StyledFormMixin, forms.Form):
    """Collect Data: collectMarketData(productId, marketId, price)."""

    market = MarketChoiceField(queryset=Market.objects.filter(is_active=True), empty_label="Choose a market")
    product = forms.ModelChoiceField(queryset=Product.objects.filter(is_active=True), empty_label="Choose a product")
    price = forms.DecimalField(label="Price (BDT)", min_value=Decimal("0.01"), max_value=Decimal("1000000"), decimal_places=2,
                               widget=forms.NumberInput(attrs={"step": "0.01", "inputmode": "decimal"}))
    report_date = forms.DateField(label="Date collected", widget=forms.DateInput(attrs={"type": "date"}), initial=timezone.localdate)
    description = forms.CharField(label="Note (optional)", max_length=500, required=False, widget=forms.TextInput(attrs={"placeholder": "e.g. Wholesale row, shop 14"}))

    def clean_report_date(self):
        return check_report_date(self.cleaned_data["report_date"])

    def clean(self):
        c = super().clean()
        from .models import PriceReport

        if all(c.get(k) for k in ("market", "product", "price", "report_date")):
            dup = PriceReport.objects.filter(market=c["market"], product=c["product"], price=c["price"],
                                             report_date=c["report_date"], source=PriceReport.Source.STAFF,
                                             status=PriceReport.Status.ACTIVE)
            if dup.exists():
                raise forms.ValidationError("This exact price was already collected for this product, market and date.")
        return c
