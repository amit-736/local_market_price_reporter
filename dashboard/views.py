from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from accounts.views import dashboard_url_for
from price_reports.models import PriceReport


@login_required
def home(request):
    """Send each role to its own dashboard."""
    return redirect(dashboard_url_for(request.user))


@login_required
def user_dashboard(request):
    u = request.user
    mine = u.price_reports.all()
    S = PriceReport.Status
    stats = {
        "total": mine.count(),
        "approved": mine.filter(status=S.ACTIVE).count(),
        "pending": mine.filter(status=S.PENDING).count(),
        "rejected": mine.filter(status__in=(S.BLOCKED, S.INACTIVE)).count(),
    }
    recent = mine.select_related("product", "market")[:6]
    notifications = u.notifications.all()[:6]
    latest_prices = (
        PriceReport.objects.approved().select_related("product", "market").order_by("-report_date", "-submitted_at")[:6]
    )
    to_verify = (
        PriceReport.objects.pending().exclude(submitted_by=u).exclude(verifications__user=u)
        .select_related("product", "market").order_by("-submitted_at")[:5]
    )
    return render(request, "dashboard/user.html", {
        "stats": stats, "recent": recent, "notifications": notifications, "latest_prices": latest_prices,
        "to_verify": to_verify,
    })
