"""Admin pages: Remove Incorrect Info, Manage Product Information, Manage Issue,
market and user management, report generation."""
from datetime import timedelta

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import Count, F, Q
from django.db.models.functions import TruncDate
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.decorators import admin_required
from accounts.forms import CreateAccountForm, UserManageForm
from accounts.models import AccountStatus, Role, User
from complaints.forms import ComplaintDecisionForm
from complaints.models import Complaint, ComplaintStatus
from markets.models import Area, Market
from markets.views import map_point
from price_reports.models import PriceReport
from price_reports.validity import check_validity
from products.forms import CategoryForm, ProductForm
from products.models import Category, Product

from .forms import AreaForm, MarketForm, ReportRangeForm
from .models import ActivityLog, ReportSummary


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------
@admin_required
def admin_dashboard(request):
    S = PriceReport.Status
    today = timezone.localdate()
    start = today - timedelta(days=29)
    stats = {
        "users": User.objects.count(),
        "products": Product.objects.filter(is_active=True).count(),
        "markets": Market.objects.filter(is_active=True).count(),
        "reports": PriceReport.objects.count(),
        "pending_complaints": Complaint.objects.filter(status__in=Complaint.OPEN_STATES).count(),
        "pending_reports": PriceReport.objects.filter(status=S.PENDING).count(),
        "approved": PriceReport.objects.filter(status=S.ACTIVE).count(),
        "blocked_users": User.objects.exclude(account_status=AccountStatus.ACTIVE).count(),
    }
    per_day = dict(
        PriceReport.objects.filter(submitted_at__date__gte=start)
        .annotate(d=TruncDate("submitted_at")).values("d").annotate(n=Count("id")).values_list("d", "n")
    )
    days = [start + timedelta(days=i) for i in range(30)]
    activity_chart = {"labels": [d.strftime("%d %b") for d in days], "values": [per_day.get(d, 0) for d in days]}
    status_counts = dict(PriceReport.objects.values("status").annotate(n=Count("id")).values_list("status", "n"))
    status_chart = {
        "labels": [label for _, label in S.choices],
        "values": [status_counts.get(v, 0) for v in S.values],
        "colors": ["#d9a441", "#15803d", "#c2410c", "#9aa59d"],
    }
    top_products = (
        Product.objects.annotate(n=Count("price_reports", filter=Q(price_reports__submitted_at__date__gte=start)))
        .filter(n__gt=0).order_by("-n")[:5]
    )
    return render(request, "manage/dashboard.html", {
        "stats": stats,
        "activity_chart": activity_chart,
        "status_chart": status_chart,
        "activities": ActivityLog.objects.select_related("actor")[:10],
        "open_complaints": Complaint.objects.filter(status__in=Complaint.OPEN_STATES).select_related("report__product", "user")[:5],
        "top_products": top_products,
    })


@admin_required
def activity_log(request):
    page = Paginator(ActivityLog.objects.select_related("actor"), 30).get_page(request.GET.get("page"))
    return render(request, "manage/activity.html", {"page_obj": page})


# ---------------------------------------------------------------------------
# Manage Product Information
# ---------------------------------------------------------------------------
@admin_required
def products(request):
    """openProductManagement() -> retrieveProducts() -> showProductList()"""
    q = (request.GET.get("q") or "").strip()
    show = request.GET.get("show", "all")
    qs = Product.search(q, include_inactive=True).annotate(n=Count("price_reports"))
    if show == "active":
        qs = qs.filter(is_active=True)
    elif show == "inactive":
        qs = qs.filter(is_active=False)
    page = Paginator(qs.order_by("name", "brand"), 25).get_page(request.GET.get("page"))
    return render(request, "manage/products.html", {"page_obj": page, "q": q, "show": show})


@admin_required
def product_add(request):
    """[add new product] addProduct() -> checkDuplicate(name, brand) -> create() -> storeData() -> productAddedMessage()"""
    form = ProductForm(request.POST or None, request.FILES or None, initial={"brand": "Local / Loose", "is_active": True})
    if request.method == "POST":
        if form.is_valid():
            d = form.cleaned_data
            admin = request.user.as_admin()
            try:
                product = admin.add_product(d["name"], d["brand"], d["category"], d["unit"], d["description"], image=d.get("image"))
                if not d["is_active"]:
                    product.is_active = False
                    product.save(update_fields=["is_active"])
            except ValidationError as e:
                for field, errs in e.message_dict.items():
                    form.add_error(field if field in form.fields else None, errs)
            else:
                ActivityLog.log(request.user, "product_added", f"{request.user.full_name} added product {product}.")
                messages.success(request, f"{product.name} was added.")
                return redirect("manage:products")
        messages.error(request, "The product wasn't saved. Check the highlighted fields.")
    return render(request, "manage/product_form.html", {"form": form, "is_new": True})


@admin_required
def product_edit(request, pk):
    """[update existing product] updateProduct() -> updateDetails() -> updateStorage() -> productUpdatedMessage()"""
    product = get_object_or_404(Product, pk=pk)
    form = ProductForm(request.POST or None, request.FILES or None, instance=product)
    if request.method == "POST":
        if form.is_valid():
            d = form.cleaned_data
            try:
                request.user.as_admin().update_product(
                    product, name=d["name"], brand=d["brand"], category=d["category"], unit=d["unit"],
                    description=d["description"], is_active=d["is_active"],
                    image="" if d.get("image") is False else d.get("image"),
                )
            except ValidationError as e:
                for field, errs in e.message_dict.items():
                    form.add_error(field if field in form.fields else None, errs)
            else:
                ActivityLog.log(request.user, "product_updated", f"{request.user.full_name} updated product {product}.")
                messages.success(request, f"{product.name} was updated.")
                return redirect("manage:products")
        messages.error(request, "The changes weren't saved. Check the highlighted fields.")
    return render(request, "manage/product_form.html", {"form": form, "product": product, "is_new": False})


# ---------------------------------------------------------------------------
# Add and manage market
# ---------------------------------------------------------------------------
@admin_required
def markets(request):
    q = (request.GET.get("q") or "").strip()
    qs = Market.objects.annotate(n=Count("price_reports"))
    if q:
        qs = qs.filter(Q(name__icontains=q) | Q(area__name__icontains=q) | Q(city__icontains=q))
    page = Paginator(qs.order_by("-is_active", "name"), 25).get_page(request.GET.get("page"))
    return render(request, "manage/markets.html", {"page_obj": page, "q": q})


@admin_required
def market_add(request):
    initial = {"is_active": True}
    if (request.GET.get("area") or "").isdigit():
        initial["area"] = int(request.GET["area"])
    form = MarketForm(request.POST or None, initial=initial)
    if request.method == "POST":
        if form.is_valid():
            market = form.save()
            ActivityLog.log(request.user, "market_added", f"{request.user.full_name} added market {market.name}.")
            messages.success(request, f"{market.name} was added.")
            return redirect("manage:markets")
        messages.error(request, "The market wasn't saved. Check the highlighted fields.")
    return render(request, "manage/market_form.html", {"form": form, "is_new": True, "points": []})


@admin_required
def market_edit(request, pk):
    market = get_object_or_404(Market, pk=pk)
    form = MarketForm(request.POST or None, instance=market)
    if request.method == "POST":
        if form.is_valid():
            form.save()
            ActivityLog.log(request.user, "market_updated", f"{request.user.full_name} updated market {market.name}.")
            messages.success(request, f"{market.name} was updated.")
            return redirect("manage:markets")
        messages.error(request, "The changes weren't saved. Check the highlighted fields.")
    points = [map_point(market)] if market.has_location else []
    return render(request, "manage/market_form.html", {"form": form, "market": market, "is_new": False, "points": points})


@admin_required
@require_POST
def market_toggle(request, pk):
    market = get_object_or_404(Market, pk=pk)
    if market.is_active:
        request.user.as_admin().deactivate_market(market)
        ActivityLog.log(request.user, "market_deactivated", f"{request.user.full_name} deactivated market {market.name}.")
        messages.success(request, f"{market.name} was deactivated. It no longer appears when reporting prices.")
    else:
        market.is_active = True
        market.save(update_fields=["is_active"])
        messages.success(request, f"{market.name} is active again.")
    return redirect("manage:markets")


# ---------------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------------
@admin_required
def users(request):
    q = (request.GET.get("q") or "").strip()
    role = request.GET.get("role", "")
    status = request.GET.get("status", "")
    qs = User.objects.annotate(n_reports=Count("price_reports", distinct=True))
    if q:
        qs = qs.filter(Q(full_name__icontains=q) | Q(email__icontains=q) | Q(phone__icontains=q))
    if role in Role.values:
        qs = qs.filter(role=role)
    if status in AccountStatus.values:
        qs = qs.filter(account_status=status)
    page = Paginator(qs.order_by("full_name"), 25).get_page(request.GET.get("page"))
    return render(request, "manage/users.html", {"page_obj": page, "q": q, "role": role, "status": status,
                                                 "roles": Role.choices, "statuses": AccountStatus.choices})


@admin_required
def user_edit(request, pk):
    target = get_object_or_404(User, pk=pk)
    form = UserManageForm(request.POST or None, initial={"role": target.role, "account_status": target.account_status})
    if request.method == "POST" and form.is_valid():
        new_role, new_status = form.cleaned_data["role"], form.cleaned_data["account_status"]
        if target.pk == request.user.pk and (new_role != Role.ADMIN or new_status != AccountStatus.ACTIVE):
            messages.error(request, "You can't remove your own admin role or block your own account.")
        else:
            request.user.as_admin().manage_user(target, status=new_status, role=new_role)
            ActivityLog.log(request.user, "user_updated",
                            f"{request.user.full_name} set {target.full_name} to {target.get_role_display()} / {target.get_account_status_display()}.")
            messages.success(request, f"{target.full_name} is now {target.get_role_display()} ({target.get_account_status_display().lower()}).")
            return redirect("manage:users")
    stats = {
        "reports": target.price_reports.count(),
        "approved": target.price_reports.approved().count(),
        "blocked": target.price_reports.filter(status__in=("BLOCKED", "INACTIVE")).count(),
        "complaints": target.complaints.count(),
        "votes": target.verifications.count(),
    }
    return render(request, "manage/user_edit.html", {"target": target, "form": form, "stats": stats,
                                                     "recent": target.price_reports.select_related("product", "market")[:8]})


@admin_required
def user_add(request):
    form = CreateAccountForm(request.POST or None)
    if request.method == "POST":
        if form.is_valid():
            d = form.cleaned_data
            u = User.objects.create_user(email=d["email"], password=d["password"], full_name=d["full_name"], phone=d["phone"],
                                         role=d["role"], is_staff=d["role"] == Role.ADMIN)
            ActivityLog.log(request.user, "user_created", f"{request.user.full_name} created a {u.get_role_display()} account for {u.full_name}.")
            messages.success(request, f"{u.get_role_display()} account created for {u.full_name}.")
            return redirect("manage:users")
        messages.error(request, "The account wasn't created. Check the highlighted fields.")
    return render(request, "manage/user_add.html", {"form": form})


# ---------------------------------------------------------------------------
# Manage Issue (complaints)
# ---------------------------------------------------------------------------
@admin_required
def complaints(request):
    """viewComplaints() -> retrieveOpenComplaints() -> markAsRead() -> showComplaintList()"""
    status = request.GET.get("status", "open")
    qs = Complaint.objects.select_related("report__product", "report__market", "user")
    if status == "open":
        qs = qs.filter(status__in=Complaint.OPEN_STATES)
    elif status in ComplaintStatus.values:
        qs = qs.filter(status=status)
    request.user.notifications.filter(notification_type="COMPLAINT_SUBMITTED", is_read=False).update(is_read=True)
    page = Paginator(qs, 20).get_page(request.GET.get("page"))
    counts = {s: Complaint.objects.filter(status=s).count() for s in ComplaintStatus.values}
    counts["open"] = counts["OPEN"] + counts["UNDER_REVIEW"]
    return render(request, "manage/complaints.html", {"page_obj": page, "status": status, "counts": counts})


@admin_required
def complaint_detail(request, pk):
    """selectComplaint() -> updateStatus(UNDER_REVIEW) -> getVerificationCount() -> showComplaintDetails()
       [valid] resolveComplaint() -> resolve() -> changeStatus(BLOCKED) -> send() -> issueResolvedMessage()
       [not valid] updateStatus(DISMISSED) -> send() -> issueDismissedMessage()"""
    complaint = get_object_or_404(Complaint.objects.select_related("report__product", "report__market", "report__submitted_by", "user"), pk=pk)
    admin = request.user.as_admin()
    if complaint.status == ComplaintStatus.OPEN:
        complaint.update_status(ComplaintStatus.UNDER_REVIEW, by=request.user)
    form = ComplaintDecisionForm(request.POST or None)
    if request.method == "POST":
        if not complaint.is_open:
            messages.error(request, "This complaint has already been handled.")
            return redirect("manage:complaint_detail", pk=pk)
        if form.is_valid():
            resolution = form.cleaned_data["resolution"].strip()
            if form.cleaned_data["decision"] == "resolve":
                admin.resolve_complaint(complaint, resolution)
                ActivityLog.log(request.user, "complaint_resolved", f"{request.user.full_name} resolved complaint #{complaint.pk} and blocked report #{complaint.report_id}.")
                messages.success(request, f"Complaint #{complaint.pk} was resolved and the price report was blocked.")
            else:
                admin.dismiss_complaint(complaint, resolution)
                ActivityLog.log(request.user, "complaint_dismissed", f"{request.user.full_name} dismissed complaint #{complaint.pk}.")
                messages.success(request, f"Complaint #{complaint.pk} was dismissed. The price report was kept.")
            return redirect("manage:complaints")
        messages.error(request, "Choose a decision and write a message to the person who complained.")
    report = complaint.report
    return render(request, "manage/complaint_detail.html", {
        "complaint": complaint, "report": report, "form": form, "validity": check_validity(report),
        "evidence": report.evidence.all(), "other_complaints": report.complaints.exclude(pk=complaint.pk).select_related("user"),
    })


# ---------------------------------------------------------------------------
# Remove Incorrect Info (flagged reports)
# ---------------------------------------------------------------------------
@admin_required
def flagged(request):
    """viewFlaggedReports() -> retrieveFlaggedReports() -> showFlaggedReports()

    A report is flagged when it has an open complaint, or when at least two votes
    say it is inaccurate and those outnumber the accurate votes."""
    qs = (
        PriceReport.objects.visible().with_vote_counts()
        .annotate(n_open=Count("complaints", filter=Q(complaints__status__in=Complaint.OPEN_STATES), distinct=True))
        .filter(Q(n_open__gt=0) | Q(inaccurate_votes__gte=2, inaccurate_votes__gt=F("accurate_votes")))
        .select_related("product", "market", "submitted_by").order_by("-n_open", "-inaccurate_votes", "-submitted_at")
    )
    page = Paginator(qs, 20).get_page(request.GET.get("page"))
    return render(request, "manage/flagged.html", {"page_obj": page})


@admin_required
def flagged_detail(request, pk):
    """selectReport() -> getVerificationCount() -> checkValidity() -> showValidityResult()
       [incorrect] removeIncorrectReport() -> changeStatus(INACTIVE) -> updateStatus(RESOLVED) -> send() -> removedMessage()
       [correct]   updateStatus(DISMISSED) -> reportKeptMessage()"""
    report = get_object_or_404(PriceReport.objects.select_related("product", "market", "submitted_by"), pk=pk)
    admin = request.user.as_admin()
    if request.method == "POST":
        action = request.POST.get("action")
        if not report.is_visible:
            messages.error(request, "This report has already been taken down.")
        elif action == "remove":
            admin.remove_incorrect_report(report)
            ActivityLog.log(request.user, "report_removed", f"{request.user.full_name} removed incorrect report #{report.pk} ({report.product.name}).")
            messages.success(request, f"Report #{report.pk} was removed. Related complaints were resolved and people were notified.")
            return redirect("manage:flagged")
        elif action == "keep":
            admin.keep_report(report)
            ActivityLog.log(request.user, "report_kept", f"{request.user.full_name} kept report #{report.pk} after review.")
            messages.success(request, f"Report #{report.pk} was kept. Open complaints about it were dismissed.")
            return redirect("manage:flagged")
    return render(request, "manage/flagged_detail.html", {
        "report": report, "validity": check_validity(report), "evidence": report.evidence.all(),
        "complaints": report.complaints.select_related("user"), "votes": report.verifications.select_related("user"),
    })


# ---------------------------------------------------------------------------
# All price reports
# ---------------------------------------------------------------------------
@admin_required
def all_reports(request):
    qs = PriceReport.objects.select_related("product", "market", "submitted_by").with_vote_counts()
    status = request.GET.get("status", "")
    q = (request.GET.get("q") or "").strip()
    source = request.GET.get("source", "")
    if status in PriceReport.Status.values:
        qs = qs.filter(status=status)
    if source in PriceReport.Source.values:
        qs = qs.filter(source=source)
    if q:
        qs = qs.filter(Q(product__name__icontains=q) | Q(market__name__icontains=q) | Q(submitted_by__full_name__icontains=q))
    page = Paginator(qs, 25).get_page(request.GET.get("page"))
    return render(request, "manage/reports.html", {"page_obj": page, "status": status, "q": q, "source": source,
                                                   "statuses": PriceReport.Status.choices, "sources": PriceReport.Source.choices})


# ---------------------------------------------------------------------------
# Generate report
# ---------------------------------------------------------------------------
@admin_required
def generate(request):
    today = timezone.localdate()
    form = ReportRangeForm(request.POST or None, initial={"start_date": today - timedelta(days=29), "end_date": today})
    if request.method == "POST":
        if form.is_valid():
            summary = request.user.as_admin().generate_report(form.cleaned_data["start_date"], form.cleaned_data["end_date"])
            ActivityLog.log(request.user, "report_generated", f"{request.user.full_name} generated a report for {summary.start_date} to {summary.end_date}.")
            messages.success(request, "The report is ready. Download it as PDF or CSV below.")
            return redirect("manage:summary", pk=summary.pk)
        messages.error(request, "Check the dates and try again.")
    return render(request, "manage/generate.html", {"form": form, "history": ReportSummary.objects.select_related("generated_by")[:10]})


@admin_required
def summary(request, pk):
    s = get_object_or_404(ReportSummary, pk=pk)
    return render(request, "manage/summary.html", {"s": s, "products": s.product_breakdown(), "markets": s.market_breakdown()})


@admin_required
def summary_csv(request, pk):
    s = get_object_or_404(ReportSummary, pk=pk)
    resp = HttpResponse("﻿" + s.export_csv(), content_type="text/csv; charset=utf-8")
    resp["Content-Disposition"] = f'attachment; filename="price-report-{s.start_date}-to-{s.end_date}.csv"'
    return resp


@admin_required
def summary_pdf(request, pk):
    s = get_object_or_404(ReportSummary, pk=pk)
    resp = HttpResponse(s.export_pdf(), content_type="application/pdf")
    resp["Content-Disposition"] = f'attachment; filename="price-report-{s.start_date}-to-{s.end_date}.pdf"'
    return resp


# ---------------------------------------------------------------------------
# Categories (admins can create new product categories)
# ---------------------------------------------------------------------------
@admin_required
def categories(request):
    form = CategoryForm(request.POST or None, initial={"is_active": True})
    if request.method == "POST":
        if form.is_valid():
            d = form.cleaned_data
            try:
                cat = request.user.as_admin().add_category(d["name"], d["icon"])
            except ValidationError as e:
                for field, errs in e.message_dict.items():
                    form.add_error(field if field in form.fields else None, errs)
            else:
                if not d["is_active"]:
                    cat.is_active = False
                    cat.save(update_fields=["is_active"])
                ActivityLog.log(request.user, "category_added", f"{request.user.full_name} added category {cat.name}.")
                messages.success(request, f"Category “{cat.name}” was added. You can now use it for products.")
                return redirect("manage:categories")
        messages.error(request, "The category wasn't added. Check the highlighted field.")
    qs = Category.objects.annotate(n=Count("products")).order_by("-is_active", "name")
    return render(request, "manage/categories.html", {"form": form, "categories": qs})


@admin_required
def category_edit(request, pk):
    cat = get_object_or_404(Category, pk=pk)
    form = CategoryForm(request.POST or None, instance=cat)
    if request.method == "POST":
        if form.is_valid():
            form.save()
            ActivityLog.log(request.user, "category_updated", f"{request.user.full_name} updated category {cat.name}.")
            messages.success(request, f"Category “{cat.name}” was updated.")
            return redirect("manage:categories")
        messages.error(request, "The changes weren't saved. Check the highlighted fields.")
    return render(request, "manage/category_form.html", {"form": form, "category": cat, "n_products": cat.products.count()})


# ---------------------------------------------------------------------------
# Areas (admins can create new areas for markets)
# ---------------------------------------------------------------------------
@admin_required
def areas(request):
    form = AreaForm(request.POST or None, initial={"city": "Dhaka", "is_active": True})
    if request.method == "POST":
        if form.is_valid():
            d = form.cleaned_data
            try:
                area = request.user.as_admin().add_area(d["name"], d["city"])
            except ValidationError as e:
                for field, errs in e.message_dict.items():
                    form.add_error(field if field in form.fields else None, errs)
            else:
                if not d["is_active"]:
                    area.is_active = False
                    area.save(update_fields=["is_active"])
                ActivityLog.log(request.user, "area_added", f"{request.user.full_name} added area {area.name}.")
                messages.success(request, f"Area “{area.name}” was added. You can now add markets in it.")
                return redirect("manage:areas")
        messages.error(request, "The area wasn't added. Check the highlighted fields.")
    qs = Area.objects.annotate(n=Count("markets")).order_by("-is_active", "name")
    return render(request, "manage/areas.html", {"form": form, "areas": qs})


@admin_required
def area_edit(request, pk):
    area = get_object_or_404(Area, pk=pk)
    form = AreaForm(request.POST or None, instance=area)
    if request.method == "POST":
        if form.is_valid():
            area = form.save()
            area.markets.update(city=area.city)  # keep each market's city in step with its area
            ActivityLog.log(request.user, "area_updated", f"{request.user.full_name} updated area {area.name}.")
            messages.success(request, f"Area “{area.name}” was updated.")
            return redirect("manage:areas")
        messages.error(request, "The changes weren't saved. Check the highlighted fields.")
    return render(request, "manage/area_form.html", {"form": form, "area": area, "markets": area.markets.all()})


# ---------------------------------------------------------------------------
# Staff list
# ---------------------------------------------------------------------------
@admin_required
def staff_list(request):
    S = PriceReport.Status
    qs = (
        User.objects.filter(role__in=[Role.STAFF, Role.ADMIN])
        .annotate(
            n_reviewed=Count("reviewed_reports", filter=Q(reviewed_reports__source=PriceReport.Source.USER), distinct=True),
            n_approved=Count("reviewed_reports", filter=Q(reviewed_reports__source=PriceReport.Source.USER,
                                                          reviewed_reports__status=S.ACTIVE), distinct=True),
            n_collected=Count("price_reports", filter=Q(price_reports__source=PriceReport.Source.STAFF), distinct=True),
        )
        .order_by("role", "full_name")
    )
    role = request.GET.get("role", "")
    if role in (Role.STAFF, Role.ADMIN):
        qs = qs.filter(role=role)
    return render(request, "manage/staff.html", {"staff": qs, "role": role,
                                                 "pending": PriceReport.objects.filter(status=S.PENDING).count()})


# ---------------------------------------------------------------------------
# Delete any price report
# ---------------------------------------------------------------------------
@admin_required
@require_POST
def report_delete(request, pk):
    report = get_object_or_404(PriceReport.objects.select_related("product", "market", "submitted_by"), pk=pk)
    label = request.user.as_admin().delete_price_report(report)
    ActivityLog.log(request.user, "report_deleted", f"{request.user.full_name} deleted price report {label}.")
    messages.success(request, f"Price report {label} was deleted.")
    nxt = request.POST.get("next", "")
    if nxt and url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()}) and f"/{pk}/" not in nxt:
        return redirect(nxt)
    return redirect("manage:reports")
