"""Price statistics (View Price Stats sequence: getPriceHistory() -> calculateStats())."""
from datetime import timedelta

from django.db.models import Avg, Count, Max, Min
from django.utils import timezone


def filtered_history(product, market=None, date_from=None, date_to=None, area=None):
    qs = product.get_price_history()
    if market:
        qs = qs.filter(market=market)
    if area:
        qs = qs.filter(market__area__name__iexact=area)
    if date_from:
        qs = qs.filter(report_date__gte=date_from)
    if date_to:
        qs = qs.filter(report_date__lte=date_to)
    return qs


def calculate_stats(qs):
    """Summary numbers from approved reports only."""
    agg = qs.aggregate(count=Count("id"), low=Min("price"), high=Max("price"), avg=Avg("price"))
    latest = qs.order_by("-report_date", "-submitted_at").first()
    agg["latest"] = latest
    return agg


def timeline(qs):
    rows = qs.values("report_date").annotate(avg=Avg("price"), low=Min("price"), high=Max("price"), n=Count("id")).order_by("report_date")
    return {
        "labels": [r["report_date"].strftime("%d %b") for r in rows],
        "avg": [round(float(r["avg"]), 2) for r in rows],
        "low": [round(float(r["low"]), 2) for r in rows],
        "high": [round(float(r["high"]), 2) for r in rows],
    }


def by_market(qs):
    """Average price per market, cheapest first, plus each market's latest reported price."""
    rows = list(
        qs.values("market_id", "market__name", "market__area__name")
        .annotate(avg=Avg("price"), low=Min("price"), high=Max("price"), n=Count("id"), last_date=Max("report_date"))
        .order_by("avg")
    )
    latest = {}
    for r in qs.order_by("market_id", "-report_date", "-submitted_at").values("market_id", "price", "report_date"):
        latest.setdefault(r["market_id"], r)
    for r in rows:
        lr = latest.get(r["market_id"])
        r["latest_price"] = lr["price"] if lr else None
        r["latest_date"] = lr["report_date"] if lr else None
    return rows


def default_range(days=30):
    today = timezone.localdate()
    return today - timedelta(days=days), today
