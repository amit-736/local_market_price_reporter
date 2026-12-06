from datetime import timedelta

from django.db.models import Avg, Count, Q
from django.shortcuts import render
from django.utils import timezone

from accounts.models import User
from markets.models import Market
from price_reports.models import PriceReport
from products.models import Product


def home(request):
    since = timezone.localdate() - timedelta(days=30)
    approved = Q(price_reports__status=PriceReport.Status.ACTIVE, price_reports__report_date__gte=since)
    popular = (
        Product.objects.filter(is_active=True)
        .annotate(avg_price=Avg("price_reports__price", filter=approved), n=Count("price_reports", filter=approved))
        .filter(n__gt=0).order_by("-n")[:8]
    )
    stats = {
        "products": Product.objects.filter(is_active=True).count(),
        "markets": Market.objects.filter(is_active=True).count(),
        "reports": PriceReport.objects.approved().count(),
        "contributors": User.objects.filter(price_reports__isnull=False).distinct().count(),
    }
    return render(request, "core/home.html", {"popular": popular, "stats": stats})


def permission_denied(request, exception=None):
    return render(request, "core/403.html", {"reason": str(exception or "")}, status=403)


def page_not_found(request, exception=None):
    return render(request, "core/404.html", status=404)
