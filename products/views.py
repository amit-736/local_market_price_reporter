from datetime import timedelta

from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Avg, Count, Q
from django.shortcuts import get_object_or_404, render
from django.utils import timezone

from markets.models import Market
from price_reports.models import PriceReport

from . import stats as S
from .forms import CompareFilterForm, ProductSearchForm, StatsFilterForm
from .models import Product


def _with_recent_prices(qs, days=30):
    since = timezone.localdate() - timedelta(days=days)
    approved_recent = Q(price_reports__status=PriceReport.Status.ACTIVE, price_reports__report_date__gte=since)
    return qs.annotate(
        avg_price=Avg("price_reports__price", filter=approved_recent),
        recent_reports=Count("price_reports", filter=approved_recent),
    )


def _with_default_dates(query, since, today):
    """Filter data with the default date range filled in when the user hasn't chosen one."""
    data = query.copy()
    data.setdefault("date_from", since.isoformat())
    data.setdefault("date_to", today.isoformat())
    return data


@login_required
def product_list(request):
    """searchProducts(keyword) -> showProductList()"""
    form = ProductSearchForm(request.GET or None)
    qs = Product.objects.filter(is_active=True)
    q = category = ""
    if form.is_valid():
        q = form.cleaned_data["q"]
        category = form.cleaned_data["category"]
        qs = Product.search(q)
        if category:
            qs = qs.filter(category=category)
    qs = _with_recent_prices(qs.select_related("category")).order_by("category__name", "name")
    page = Paginator(qs, 24).get_page(request.GET.get("page"))
    return render(request, "products/list.html", {"form": form, "page_obj": page, "q": q, "category": category})


@login_required
def product_detail(request, pk):
    """Review Product sequence: selectProduct() -> getPriceReports() -> showPriceReports()."""
    product = get_object_or_404(Product, pk=pk, is_active=True)
    market_id = request.GET.get("market") or ""
    reports = product.get_price_reports().with_vote_counts().annotate(n_comments=Count("comments", distinct=True))
    if market_id.isdigit():
        reports = reports.filter(market_id=int(market_id))
    page = Paginator(reports, 10).get_page(request.GET.get("page"))
    my_votes = dict(
        request.user.verifications.filter(report__in=[r.pk for r in page]).values_list("report_id", "decision")
    )
    since, today = S.default_range(30)
    recent = S.filtered_history(product, date_from=since, date_to=today)
    summary = S.calculate_stats(recent)
    markets_rows = S.by_market(recent)
    cheapest = markets_rows[0] if markets_rows else None
    market_ids = {r["market_id"] for r in markets_rows}
    map_markets = [m for m in Market.objects.filter(pk__in=market_ids) if m.has_location]
    return render(request, "products/detail.html", {
        "product": product,
        "page_obj": page,
        "my_votes": my_votes,
        "summary": summary,
        "cheapest": cheapest,
        "market_rows": markets_rows[:5],
        "markets": Market.objects.filter(is_active=True),
        "market_id": market_id,
        "map_markets": map_markets,
        "map_points": [
            {"id": m.pk, "name": m.name, "area": m.area.name, "lat": float(m.latitude), "lng": float(m.longitude),
             "url": m.get_absolute_url()} for m in map_markets
        ],
    })


@login_required
def stats_search(request):
    """View Price Stats entry: searchProducts(keyword) -> showProducts()."""
    form = ProductSearchForm(request.GET or None)
    qs = Product.objects.filter(is_active=True)
    if form.is_valid():
        qs = Product.search(form.cleaned_data["q"])
        if form.cleaned_data["category"]:
            qs = qs.filter(category=form.cleaned_data["category"])
    qs = _with_recent_prices(qs).order_by("name")
    page = Paginator(qs, 25).get_page(request.GET.get("page"))
    return render(request, "products/stats_search.html", {"form": form, "page_obj": page})


@login_required
def price_history(request, pk):
    """viewPriceStats(productId) -> getPriceHistory() -> calculateStats() -> showPriceStats() / noDataMessage()."""
    product = get_object_or_404(Product, pk=pk)
    since, today = S.default_range(60)
    form = StatsFilterForm(_with_default_dates(request.GET, since, today))
    market = None
    date_from, date_to = since, today
    if form.is_valid():
        market = form.cleaned_data["market"]
        date_from = form.cleaned_data["date_from"]
        date_to = form.cleaned_data["date_to"]
    qs = S.filtered_history(product, market=market, date_from=date_from, date_to=date_to)
    summary = S.calculate_stats(qs)
    page = Paginator(qs.order_by("-report_date", "-submitted_at"), 15).get_page(request.GET.get("page"))
    return render(request, "products/history.html", {
        "product": product,
        "form": form,
        "summary": summary,
        "timeline": S.timeline(qs) if summary["count"] else None,
        "page_obj": page,
        "market": market,
        "date_from": date_from,
        "date_to": date_to,
    })


@login_required
def compare(request, pk):
    """comparePrices(productId, area) -> getPriceReports() -> showComparison()."""
    product = get_object_or_404(Product, pk=pk)
    since, today = S.default_range(30)
    form = CompareFilterForm(_with_default_dates(request.GET, since, today))
    area, date_from, date_to = "", since, today
    if form.is_valid():
        area = form.cleaned_data["area"]
        date_from = form.cleaned_data["date_from"]
        date_to = form.cleaned_data["date_to"]
    qs = S.filtered_history(product, area=area, date_from=date_from, date_to=date_to)
    rows = S.by_market(qs)
    chart = {
        "labels": [r["market__name"] for r in rows],
        "avg": [round(float(r["avg"]), 2) for r in rows],
    }
    return render(request, "products/compare.html", {
        "product": product,
        "form": form,
        "rows": rows,
        "cheapest": rows[0] if rows else None,
        "dearest": rows[-1] if len(rows) > 1 else None,
        "chart": chart,
        "area": area,
        "date_from": date_from,
        "date_to": date_to,
    })
