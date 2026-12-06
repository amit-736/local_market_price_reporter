from django import forms
from django.db.models import Q
from django.utils import timezone

from core.forms import StyledFormMixin, validate_evidence_image
from markets.models import Area, Market

from .models import Category, Product


class ProductForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Product
        fields = ["name", "brand", "category", "unit", "image", "description", "is_active"]
        labels = {"is_active": "Active (shown to users and available for price reports)", "image": "Product photo"}
        widgets = {"description": forms.Textarea(attrs={"rows": 3}),
                   "image": forms.ClearableFileInput(attrs={"accept": "image/jpeg,image/png,image/webp"})}
        help_texts = {"brand": "Use “Local / Loose” for unbranded products sold by weight.",
                      "category": "Missing a category? Add it on the Categories page."}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        qs = Category.objects.filter(is_active=True)
        if self.instance and self.instance.category_id:  # keep the current category even if it was deactivated
            qs = Category.objects.filter(Q(is_active=True) | Q(pk=self.instance.category_id))
        self.fields["category"].queryset = qs
        self.fields["category"].empty_label = "Choose a category"

    def clean_image(self):
        img = self.cleaned_data.get("image")
        if img and hasattr(img, "content_type"):  # a newly uploaded file
            validate_evidence_image(img)
        return img


class CategoryForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Category
        fields = ["name", "icon", "is_active"]
        labels = {"name": "Category name", "is_active": "Active (available when adding products)"}
        widgets = {"name": forms.TextInput(attrs={"placeholder": "e.g. Bakery"})}


class StatsFilterForm(StyledFormMixin, forms.Form):
    market = forms.ModelChoiceField(queryset=Market.objects.filter(is_active=True), required=False, empty_label="All markets")
    date_from = forms.DateField(required=False, label="From", widget=forms.DateInput(attrs={"type": "date"}))
    date_to = forms.DateField(required=False, label="To", widget=forms.DateInput(attrs={"type": "date"}))

    def clean(self):
        c = super().clean()
        f, t = c.get("date_from"), c.get("date_to")
        if f and t and f > t:
            self.add_error("date_to", "The end date must be on or after the start date.")
        if t and t > timezone.localdate():
            self.add_error("date_to", "The end date can't be in the future.")
        return c


class CompareFilterForm(StyledFormMixin, forms.Form):
    area = forms.ChoiceField(required=False, label="Area")
    date_from = forms.DateField(required=False, label="From", widget=forms.DateInput(attrs={"type": "date"}))
    date_to = forms.DateField(required=False, label="To", widget=forms.DateInput(attrs={"type": "date"}))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        areas = Area.objects.filter(markets__is_active=True).distinct().order_by("name").values_list("name", flat=True)
        self.fields["area"].choices = [("", "All areas")] + [(a, a) for a in areas]


class ProductSearchForm(StyledFormMixin, forms.Form):
    q = forms.CharField(required=False, label="Search", widget=forms.TextInput(attrs={"type": "search", "placeholder": "Name, brand or category"}))
    category = forms.ModelChoiceField(required=False, queryset=Category.objects.filter(is_active=True), empty_label="All categories")
