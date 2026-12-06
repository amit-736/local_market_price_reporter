from django.contrib import messages
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from dashboard.models import ActivityLog

from .forms import LoginForm, ProfileForm, RegistrationForm, StyledPasswordChangeForm
from .models import AccountStatus, Role


def dashboard_url_for(user):
    """showDashboard(role): each role lands on its own dashboard."""
    if user.role == Role.ADMIN:
        return "manage:dashboard"
    if user.role == Role.STAFF:
        return "staff:dashboard"
    return "dashboard:user"


def register(request):
    if request.user.is_authenticated:
        return redirect("dashboard:home")
    form = RegistrationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        ActivityLog.log(user, "register", f"{user.full_name} created an account.")
        login(request, user, backend="django.contrib.auth.backends.ModelBackend")
        messages.success(request, f"Welcome, {user.full_name}. Your account is ready.")
        return redirect("dashboard:user")
    return render(request, "accounts/register.html", {"form": form})


def login_view(request):
    """Log In sequence diagram.

    login(email, password) -> retrieveUserDetails(email) -> verifyInfo()
      [match and ACTIVE]      -> createSession() -> showDashboard(role)
      [BLOCKED or INACTIVE]   -> accountBlockedMessage()
      [invalid credentials]   -> ErrorMessage()
    """
    if request.user.is_authenticated:
        return redirect("dashboard:home")
    form = LoginForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        email = form.cleaned_data["email"].strip().lower()
        user = authenticate(request, username=email, password=form.cleaned_data["password"])
        if user is None:
            form.add_error(None, "That email and password don't match an account. Check them and try again.")
        elif user.account_status != AccountStatus.ACTIVE:
            form.add_error(
                None,
                f"Your account is {user.get_account_status_display().lower()}, so you can't log in. "
                "Contact an administrator if you think this is a mistake.",
            )
        else:
            login(request, user)
            if not form.cleaned_data.get("remember"):
                request.session.set_expiry(0)
            nxt = request.POST.get("next") or request.GET.get("next")
            if nxt and url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()}):
                return redirect(nxt)
            return redirect(dashboard_url_for(user))
    return render(request, "accounts/login.html", {"form": form, "next": request.GET.get("next", "")})


@require_POST
def logout_view(request):
    logout(request)
    messages.info(request, "You have been logged out.")
    return redirect("home")


@login_required
def profile(request):
    profile_form = ProfileForm(instance=request.user, prefix="p")
    password_form = StyledPasswordChangeForm(request.user, prefix="pw")
    if request.method == "POST":
        if "save_profile" in request.POST:
            profile_form = ProfileForm(request.POST, instance=request.user, prefix="p")
            if profile_form.is_valid():
                request.user.update_profile(profile_form.cleaned_data["full_name"], profile_form.cleaned_data["phone"])
                messages.success(request, "Your profile was updated.")
                return redirect("accounts:profile")
        elif "change_password" in request.POST:
            password_form = StyledPasswordChangeForm(request.user, request.POST, prefix="pw")
            if password_form.is_valid():
                user = password_form.save()
                update_session_auth_hash(request, user)
                messages.success(request, "Your password was changed.")
                return redirect("accounts:profile")
    u = request.user
    stats = {
        "reports": u.price_reports.count(),
        "approved": u.price_reports.approved().count(),
        "votes": u.verifications.count(),
        "complaints": u.complaints.count(),
    }
    return render(request, "accounts/profile.html", {"profile_form": profile_form, "password_form": password_form, "stats": stats})
