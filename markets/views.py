from django.contrib.auth.decorators import login_required
from django.db.models import Count, Max, Q
from django.shortcuts import get_object_or_404, render

from price_reports.models import PriceReport

from .models import Area, Market


def map_point(m, **extra):
    d = {"id": m.pk, "name": m.name, "area": f"{m.area}, {m.city}", "lat": float(m.latitude), "lng": float(m.longitude),
         "url": m.get_absolute_url()}
    d.update(extra)
    return d


@login_required
def market_list(request):
    """Markets in Dhaka Division with a map ("view location" use case)."""
    q = (request.GET.get("q") or "").strip()
    area = (request.GET.get("area") or "").strip()
    qs = Market.objects.filter(is_active=True).annotate(
        approved=Count("price_reports", filter=Q(price_reports__status=PriceReport.Status.ACTIVE)),
        last_report=Max("price_reports__report_date", filter=Q(price_reports__status=PriceReport.Status.ACTIVE)),
    )
    if q:
        qs = qs.filter(Q(name__icontains=q) | Q(area__name__icontains=q) | Q(address__icontains=q) | Q(city__icontains=q))
    if area:
        qs = qs.filter(area__name__iexact=area)
    markets = list(qs)
    areas = Area.objects.filter(markets__is_active=True).distinct().order_by("name").values_list("name", flat=True)
    points = [map_point(m) for m in markets if m.has_location]
    return render(request, "markets/list.html", {"markets": markets, "points": points, "areas": areas, "q": q, "area": area})


@login_required
def market_detail(request, pk):
    market = get_object_or_404(Market, pk=pk)
    reports = market.get_price_reports().order_by("product__name", "-report_date", "-submitted_at")
    latest = {}
    for r in reports:
        latest.setdefault(r.product_id, r)
    rows = sorted(latest.values(), key=lambda r: r.product.name)
    points = [map_point(market)] if market.has_location else []
    return render(request, "markets/detail.html", {"market": market, "rows": rows, "points": points,
                                                   "total": reports.count()})
