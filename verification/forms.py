from django import forms

from core.forms import StyledFormMixin

from .models import VerificationDecision


class VoteForm(StyledFormMixin, forms.Form):
    decision = forms.ChoiceField(choices=VerificationDecision.choices, widget=forms.RadioSelect)
    comment = forms.CharField(required=False, max_length=255, label="Why? (optional)",
                              widget=forms.TextInput(attrs={"placeholder": "e.g. I bought it at this price yesterday"}))


class CommentForm(StyledFormMixin, forms.Form):
    content = forms.CharField(label="Add a comment", max_length=1000,
                              widget=forms.Textarea(attrs={"rows": 2, "placeholder": "Share what you saw at this market"}))

    def clean_content(self):
        c = self.cleaned_data["content"].strip()
        if len(c) < 2:
            raise forms.ValidationError("Write a comment before posting.")
        return c
