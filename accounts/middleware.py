from django.contrib import messages
from django.contrib.auth import logout
from django.shortcuts import redirect

from .models import AccountStatus


class AccountStatusMiddleware:
    """Log out a signed-in user whose account was BLOCKED or set INACTIVE after they logged in."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated and user.account_status != AccountStatus.ACTIVE:
            status = user.get_account_status_display().lower()
            logout(request)
            messages.error(request, f"Your account is {status}. Contact an administrator if you think this is a mistake.")
            return redirect("accounts:login")
        return self.get_response(request)
