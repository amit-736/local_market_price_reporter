"""Staff pages: Recheck Information and Collect Data sequence diagrams."""
import json

from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.decorators import staff_required
from markets.models import Market
from price_reports.forms import CollectDataForm, RejectForm
from price_reports.models import PriceReport
from price_reports.validity import check_validity
from products.models import Product

from .models import ActivityLog


@staff_required
def staff_dashboard(request):
    S = PriceReport.Status
    today = timezone.localdate()
    stats = {
        "pending": PriceReport.objects.filter(status=S.PENDING).count(),
        "approved": PriceReport.objects.filter(status=S.ACTIVE).count(),
        "rejected": PriceReport.objects.filter(status=S.BLOCKED).count(),
        "my_reviews": PriceReport.objects.filter(reviewed_by=request.user, source=PriceReport.Source.USER).count(),
        "collected_today": PriceReport.objects.filter(submitted_by=request.user, source=PriceReport.Source.STAFF,
                                                      submitted_at__date=today).count(),
    }
    recent = PriceReport.objects.select_related("product", "market", "submitted_by").with_vote_counts().order_by("-submitted_at")[:8]
    oldest_pending = PriceReport.objects.pending().select_related("product", "market").order_by("submitted_at")[:5]
    return render(request, "staff/dashboard.html", {"stats": stats, "recent": recent, "oldest_pending": oldest_pending})


@staff_required
def pending_reports(request):
    """viewPendingReports() -> retrievePendingReports() -> showPendingReports()"""
    qs = (
        PriceReport.objects.pending().select_related("product", "market", "submitted_by").with_vote_counts()
        .annotate(n_evidence=Count("evidence", distinct=True),
                  n_complaints=Count("complaints", filter=Q(complaints__status__in=("OPEN", "UNDER_REVIEW")), distinct=True))
    )
    product = request.GET.get("product", "")
    market = request.GET.get("market", "")
    if product.isdigit():
        qs = qs.filter(product_id=product)
    if market.isdigit():
        qs = qs.filter(market_id=market)
    order = request.GET.get("order", "oldest")
    qs = qs.order_by("submitted_at" if order == "oldest" else "-submitted_at")
    page = Paginator(qs, 20).get_page(request.GET.get("page"))
    return render(request, "staff/pending.html", {
        "page_obj": page, "order": order, "product": product, "market": market,
        "products": Product.objects.filter(price_reports__status=PriceReport.Status.PENDING).distinct(),
        "markets": Market.objects.filter(price_reports__status=PriceReport.Status.PENDING).distinct(),
    })


@staff_required
def review_report(request, pk):
    """Recheck Information sequence.

    reviewPriceReport(reportId) -> getVerificationCount() -> checkEvidence(reportId) -> checkValidity()
    -> showValidityResult()
       [price matches evidence and votes]  approvePriceReport() -> changeStatus(ACTIVE) -> approvedMessage()
       [price does not match]              rejectPriceReport(reason) -> changeStatus(BLOCKED) -> rejectedMessage()
    """
    report = get_object_or_404(PriceReport.objects.select_related("product", "market", "submitted_by"), pk=pk)
    staff = request.user.as_staff()
    reject_form = RejectForm()
    if request.method == "POST":
        if report.status != PriceReport.Status.PENDING:
            messages.error(request, "This report was already reviewed by someone else.")
            return redirect("staff:review", pk=pk)
        action = request.POST.get("action")
        if action == "approve":
            staff.approve_price_report(report)
            ActivityLog.log(request.user, "report_approved", f"{request.user.full_name} approved report #{report.pk} ({report.product.name}).")
            messages.success(request, f"Report #{report.pk} was approved and now counts in the price statistics.")
            return redirect(_next_pending(report))
        if action == "reject":
            reject_form = RejectForm(request.POST)
            if reject_form.is_valid():
                staff.reject_price_report(report, reject_form.cleaned_data["reason"])
                ActivityLog.log(request.user, "report_rejected", f"{request.user.full_name} rejected report #{report.pk} ({report.product.name}).")
                messages.success(request, f"Report #{report.pk} was rejected. The reporter has been notified.")
                return redirect(_next_pending(report))
            messages.error(request, "Add a reason so the reporter knows why the report was rejected.")
    staff.review_price_report(report)
    return render(request, "staff/review.html", {
        "report": report,
        "validity": check_validity(report),
        "evidence": staff.check_evidence(report),
        "votes": report.verifications.select_related("user"),
        "comments": report.comments.select_related("user"),
        "complaints": report.complaints.select_related("user"),
        "reject_form": reject_form,
    })


def _next_pending(done):
    nxt = PriceReport.objects.pending().exclude(pk=done.pk).order_by("submitted_at").first()
    return reverse("staff:review", args=[nxt.pk]) if nxt else reverse("staff:pending")


def _collect(request, form):
    staff = request.user.as_staff()
    d = form.cleaned_data
    report = staff.collect_market_data(d["product"], d["market"], d["price"], d["report_date"], d["description"])
    ActivityLog.log(request.user, "data_collected",
                    f"{request.user.full_name} collected {report.product.name} at ৳{report.price} in {report.market.name}.")
    return report


@staff_required
def collect_data(request):
    """Collect Data sequence.

    selectMarket(marketId) -> getPriceReports() -> showMarketProducts()
    -> collectMarketData(productId, marketId, price) -> validateData()
       [data valid] submit() -> updateStorage() -> dataSavedMessage()   [invalid or duplicate] ErrorMessage()
       [if internet fail] temporarySave() (browser)   [connection restored] syncData() -> resumeCollection()
    """
    market = None
    mid = request.POST.get("market") or request.GET.get("market")
    if mid and str(mid).isdigit():
        market = Market.objects.filter(pk=mid, is_active=True).first()
    if request.method == "POST":
        form = CollectDataForm(request.POST)
        if form.is_valid():
            report = _collect(request, form)
            messages.success(request, f"Saved {report.product.name} at ৳{report.price} for {report.market.name}.")
            return redirect(f"{request.path}?market={report.market_id}")
        messages.error(request, "The price wasn't saved. Check the highlighted fields.")
    else:
        form = CollectDataForm(initial={"market": market.pk if market else None})
    latest = []
    if market:
        seen = {}
        for r in market.get_price_reports().order_by("product__name", "-report_date", "-submitted_at"):
            seen.setdefault(r.product_id, r)
        latest = sorted(seen.values(), key=lambda r: r.product.name)
    collected_today = (
        PriceReport.objects.filter(submitted_by=request.user, source=PriceReport.Source.STAFF, submitted_at__date=timezone.localdate())
        .select_related("product", "market").order_by("-submitted_at")[:10]
    )
    return render(request, "staff/collect.html", {
        "form": form, "market": market, "markets": Market.objects.filter(is_active=True), "latest": latest,
        "collected_today": collected_today,
    })


@staff_required
@require_POST
def collect_data_api(request):
    """JSON endpoint used by the collect page to save, and to sync entries saved while offline."""
    try:
        payload = json.loads(request.body or "{}")
    except json.JSONDecodeError:
        return JsonResponse({"ok": False, "errors": {"__all__": ["The data couldn't be read."]}}, status=400)
    form = CollectDataForm(payload)
    if not form.is_valid():
        return JsonResponse({"ok": False, "errors": {k: [str(e) for e in v] for k, v in form.errors.items()}}, status=422)
    report = _collect(request, form)
    return JsonResponse({"ok": True, "id": report.pk, "message": f"Saved {report.product.name} at ৳{report.price} for {report.market.name}."})
