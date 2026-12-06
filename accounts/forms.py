import re

from django import forms
from django.contrib.auth import password_validation
from django.contrib.auth.forms import PasswordChangeForm

from core.forms import StyledFormMixin

from .models import AccountStatus, Role, User

BD_PHONE = re.compile(r"^(?:\+?88)?01[3-9]\d{8}$")


def clean_bd_phone(value, required=True):
    raw = (value or "").strip()
    if not raw:
        if required:
            raise forms.ValidationError("Enter your phone number.")
        return ""
    digits = re.sub(r"[\s\-]", "", raw)
    if not BD_PHONE.match(digits):
        raise forms.ValidationError("Enter a Bangladeshi mobile number, for example 01712-345678.")
    return digits[-11:]


class RegistrationForm(StyledFormMixin, forms.ModelForm):
    password1 = forms.CharField(label="Password", strip=False, widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
                                help_text="At least 8 characters. Avoid common or all-number passwords.")
    password2 = forms.CharField(label="Confirm password", strip=False, widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))

    class Meta:
        model = User
        fields = ["full_name", "email", "phone"]
        labels = {"full_name": "Full name", "email": "Email", "phone": "Phone number"}
        widgets = {
            "full_name": forms.TextInput(attrs={"autocomplete": "name"}),
            "email": forms.EmailInput(attrs={"autocomplete": "email"}),
            "phone": forms.TextInput(attrs={"autocomplete": "tel", "inputmode": "tel"}),
        }
        help_texts = {"phone": "Bangladeshi mobile number, for example 01712-345678. Never shown publicly."}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["phone"].required = True
        self.fields["phone"].error_messages["required"] = "Enter your phone number."

    def clean_full_name(self):
        name = " ".join(self.cleaned_data["full_name"].split())
        if len(name) < 3:
            raise forms.ValidationError("Enter your full name.")
        return name

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email already exists. Try logging in instead.")
        return email

    def clean_phone(self):
        return clean_bd_phone(self.cleaned_data.get("phone"))

    def clean(self):
        cleaned = super().clean()
        p1, p2 = cleaned.get("password1"), cleaned.get("password2")
        if p1 and p2 and p1 != p2:
            self.add_error("password2", "The two passwords don't match.")
        if p1:
            probe = User(email=cleaned.get("email", ""), full_name=cleaned.get("full_name", ""))
            try:
                password_validation.validate_password(p1, probe)
            except forms.ValidationError as e:
                self.add_error("password1", e)
        return cleaned

    def save(self, commit=True):
        d = self.cleaned_data
        return User.register(d["full_name"], d["email"], d["password1"], d["phone"])


class LoginForm(StyledFormMixin, forms.Form):
    email = forms.EmailField(widget=forms.EmailInput(attrs={"autocomplete": "email", "autofocus": True}))
    password = forms.CharField(strip=False, widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}))
    remember = forms.BooleanField(required=False, initial=True, label="Keep me signed in on this computer")


class ProfileForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = User
        fields = ["full_name", "phone"]
        labels = {"full_name": "Full name", "phone": "Phone number"}

    def clean_phone(self):
        return clean_bd_phone(self.cleaned_data.get("phone"), required=False)


class StyledPasswordChangeForm(StyledFormMixin, PasswordChangeForm):
    pass


class UserManageForm(StyledFormMixin, forms.Form):
    role = forms.ChoiceField(choices=Role.choices)
    account_status = forms.ChoiceField(choices=AccountStatus.choices, label="Account status")


class CreateAccountForm(StyledFormMixin, forms.Form):
    """Admin: create Staff or Admin accounts (or plain users)."""

    full_name = forms.CharField(max_length=120, label="Full name")
    email = forms.EmailField()
    phone = forms.CharField(max_length=20, required=False, label="Phone number")
    role = forms.ChoiceField(choices=Role.choices, initial=Role.STAFF)
    password = forms.CharField(strip=False, widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
                               help_text="Share it with the person; they can change it from their profile.")

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email already exists.")
        return email

    def clean_phone(self):
        return clean_bd_phone(self.cleaned_data.get("phone"), required=False)

    def clean_password(self):
        p = self.cleaned_data["password"]
        password_validation.validate_password(p)
        return p
