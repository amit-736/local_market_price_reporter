from datetime import timedelta

from django import forms
from django.utils import timezone

from core.forms import StyledFormMixin
from markets.models import Area, Market


class AreaForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Area
        fields = ["name", "city", "is_active"]
        labels = {"name": "Area name", "city": "City / district", "is_active": "Active (available for markets and filters)"}
        widgets = {"name": forms.TextInput(attrs={"placeholder": "e.g. Uttara"}),
                   "city": forms.TextInput(attrs={"placeholder": "e.g. Dhaka"})}


class MarketForm(StyledFormMixin, forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        qs = Area.objects.filter(is_active=True)
        if self.instance and self.instance.area_id:
            qs = Area.objects.filter(pk=self.instance.area_id) | qs
        self.fields["area"].queryset = qs.distinct().order_by("name")
        self.fields["area"].empty_label = "Choose an area"
        self.fields["area"].help_text = "The city is taken from the area. Missing an area? Add it on the Areas page."

    def save(self, commit=True):
        market = super().save(commit=False)
        market.city = market.area.city  # city/district is inferred from the chosen area
        if commit:
            market.save()
        return market

    class Meta:
        model = Market
        fields = ["name", "address", "area", "contact_number", "latitude", "longitude", "is_active"]
        labels = {"contact_number": "Contact number", "is_active": "Active (available when reporting prices)"}
        widgets = {
            "latitude": forms.NumberInput(attrs={"step": "0.000001", "placeholder": "e.g. 23.750900"}),
            "longitude": forms.NumberInput(attrs={"step": "0.000001", "placeholder": "e.g. 90.393200"}),
        }
        help_texts = {"latitude": "Must be inside Dhaka Division.", "longitude": "Must be inside Dhaka Division."}


class ReportRangeForm(StyledFormMixin, forms.Form):
    start_date = forms.DateField(label="Start date", widget=forms.DateInput(attrs={"type": "date"}))
    end_date = forms.DateField(label="End date", widget=forms.DateInput(attrs={"type": "date"}))

    def clean(self):
        c = super().clean()
        s, e = c.get("start_date"), c.get("end_date")
        if s and e:
            if s > e:
                self.add_error("end_date", "The end date must be on or after the start date.")
            elif e > timezone.localdate():
                self.add_error("end_date", "The end date can't be in the future.")
            elif (e - s) > timedelta(days=366):
                self.add_error("start_date", "Choose a period of one year or less.")
        return c
