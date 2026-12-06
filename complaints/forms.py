from django import forms

from core.forms import StyledFormMixin

from .models import ComplaintReason


class ComplaintForm(StyledFormMixin, forms.Form):
    """reportIncorrectPrice(reportId, reason, details)"""

    reason = forms.ChoiceField(choices=[("", "Choose a reason")] + list(ComplaintReason.choices))
    details = forms.CharField(max_length=2000, widget=forms.Textarea(attrs={"rows": 4, "placeholder": "What is wrong with this price? What did you see?"}),
                              help_text="Be specific. Admins use this to check the report.")

    def clean_details(self):
        d = self.cleaned_data["details"].strip()
        if len(d) < 10:
            raise forms.ValidationError("Add a little more detail (at least 10 characters).")
        return d


class ComplaintDecisionForm(StyledFormMixin, forms.Form):
    decision = forms.ChoiceField(choices=[("resolve", "Valid: block the price report and resolve"),
                                          ("dismiss", "Not valid: keep the price report and dismiss")],
                                 widget=forms.RadioSelect)
    resolution = forms.CharField(label="Message to the person who complained", max_length=1000,
                                 widget=forms.Textarea(attrs={"rows": 3}))
