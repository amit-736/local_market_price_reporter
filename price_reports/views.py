from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db import IntegrityError
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from accounts.models import AccountStatus
from dashboard.models import ActivityLog
from markets.models import Market
from products.models import Product
from verification.forms import CommentForm, VoteForm
from verification.models import Comment

from .forms import PriceReportForm
from .models import PriceReport


def _next_or(request, fallback):
    nxt = request.POST.get("next") or request.GET.get("next")
    if nxt and url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()}):
        return nxt
    return fallback


@login_required
def submit(request):
    """Upload Information sequence diagram.

    searchProducts(keyword) -> showProductList() -> selectMarket(area) -> showMarketList()
    -> submitPriceReport(...) -> validateInput()
       [all fields valid]  submit() -> upload() + addEvidence() -> storeData() -> successMessage()
       [missing/invalid]   ErrorMessage()

    Every active product is listed (grouped by category, with a filter box). The area and at
    least one evidence photo are required.
    """
    if request.user.account_status != AccountStatus.ACTIVE:
        raise PermissionDenied("Blocked accounts can't submit reports.")

    if request.method == "POST":
        form = PriceReportForm(request.POST, request.FILES)
        if form.is_valid():
            d = form.cleaned_data
            report = request.user.submit_price_report(
                product=d["product"], market=d["market"], price=d["price"], description=d["description"],
                report_date=d["report_date"], evidence_files=d["evidence"],
            )
            ActivityLog.log(request.user, "report_submitted",
                            f"{request.user.full_name} reported {report.product.name} at ৳{report.price} in {report.market.name}.")
            n = len(d["evidence"])
            messages.success(request, f"Thanks! Your price for {report.product.name} was saved with {n} photo{'s' if n != 1 else ''} "
                                      "and is waiting for staff review.")
            return redirect(report.get_absolute_url())
        messages.error(request, "Your report wasn't saved. Fix the highlighted fields, then choose your photos again.")
    else:
        initial = {}
        pid = request.GET.get("product")
        if pid and pid.isdigit() and Product.objects.filter(pk=pid, is_active=True).exists():
            initial["product"] = int(pid)
        mid = request.GET.get("market")
        market = Market.objects.filter(pk=mid, is_active=True).first() if mid and mid.isdigit() else None
        if market:
            initial.update(market=market.pk, area=market.area_id)
        form = PriceReportForm(initial=initial)

    products = Product.objects.filter(is_active=True).select_related("category").order_by("category__name", "name", "brand")
    markets = Market.objects.filter(is_active=True).select_related("area").order_by("name")
    return render(request, "price_reports/submit.html", {
        "form": form,
        "products": products,
        "categories": sorted({p.category.name for p in products}),
        "markets": markets,
        "selected_product": str(form["product"].value() or ""),
        "selected_area": str(form["area"].value() or ""),
        "selected_market": str(form["market"].value() or ""),
    })


@login_required
def my_reports(request):
    status = request.GET.get("status", "")
    qs = request.user.price_reports.select_related("product", "market").with_vote_counts()
    if status in PriceReport.Status.values:
        qs = qs.filter(status=status)
    counts = {s: request.user.price_reports.filter(status=s).count() for s in PriceReport.Status.values}
    page = Paginator(qs, 15).get_page(request.GET.get("page"))
    return render(request, "price_reports/mine.html", {"page_obj": page, "status": status, "counts": counts,
                                                       "statuses": PriceReport.Status.choices})


@login_required
def detail(request, pk):
    report = get_object_or_404(PriceReport.objects.select_related("product", "market", "submitted_by", "reviewed_by"), pk=pk)
    is_owner = report.submitted_by_id == request.user.pk
    if not report.is_visible and not (is_owner or request.user.is_staff_role):
        raise PermissionDenied("This report is no longer available.")
    my_vote = report.verifications.filter(user=request.user).first()
    can_vote = report.status == PriceReport.Status.ACTIVE and not is_owner and my_vote is None
    return render(request, "price_reports/detail.html", {
        "report": report,
        "is_owner": is_owner,
        "counts": report.get_verification_count(),
        "evidence": report.evidence.all(),
        "comments": report.comments.select_related("user"),
        "votes": report.verifications.select_related("user")[:20],
        "my_vote": my_vote,
        "can_vote": can_vote,
        "vote_form": VoteForm(),
        "comment_form": CommentForm(),
        "my_complaints": report.complaints.filter(user=request.user),
    })


@login_required
@require_POST
def vote(request, pk):
    """verifyPriceReport(reportId, decision) -> saveVote() -> getVerificationCount() -> showUpdatedReview()"""
    report = get_object_or_404(PriceReport, pk=pk)
    form = VoteForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Choose Accurate or Inaccurate to vote.")
    else:
        try:
            request.user.verify_price_report(report, form.cleaned_data["decision"], form.cleaned_data["comment"])
            c = report.get_verification_count()
            messages.success(request, f"Thanks for checking. This report now has {c['accurate']} accurate and {c['inaccurate']} inaccurate vote{'s' if c['inaccurate'] != 1 else ''}.")
        except ValidationError as e:
            messages.error(request, " ".join(e.messages))
        except IntegrityError:
            messages.error(request, "You have already voted on this report.")
    return redirect(_next_or(request, report.get_absolute_url()))


@login_required
@require_POST
def add_comment(request, pk):
    """addComment(reportId, content) -> saveComment(content) -> commentSaved()"""
    report = get_object_or_404(PriceReport, pk=pk)
    if not report.is_visible:
        messages.error(request, "Comments are closed on this report.")
        return redirect(report.get_absolute_url())
    form = CommentForm(request.POST)
    if form.is_valid():
        request.user.add_comment(report, form.cleaned_data["content"])
        messages.success(request, "Your comment was posted.")
    else:
        messages.error(request, " ".join(form.errors.get("content", ["Write a comment before posting."])))
    return redirect(report.get_absolute_url() + "#comments")


@login_required
@require_POST
def edit_comment(request, pk):
    comment = get_object_or_404(Comment, pk=pk)
    if comment.user_id != request.user.pk:
        raise PermissionDenied
    form = CommentForm(request.POST)
    if form.is_valid():
        comment.edit(form.cleaned_data["content"])
        messages.success(request, "Your comment was updated.")
    else:
        messages.error(request, "A comment can't be empty.")
    return redirect(comment.report.get_absolute_url() + "#comments")


@login_required
@require_POST
def delete_comment(request, pk):
    comment = get_object_or_404(Comment, pk=pk)
    if comment.user_id != request.user.pk and not request.user.is_admin_role:
        raise PermissionDenied
    url = comment.report.get_absolute_url() + "#comments"
    comment.delete()
    messages.success(request, "The comment was deleted.")
    return redirect(url)
