from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render

from dashboard.models import ActivityLog
from price_reports.models import PriceReport

from .forms import ComplaintForm


@login_required
def new_complaint(request, report_id):
    """Review Product, opt [user finds the price incorrect]:
    reportIncorrectPrice(reportId, reason, details) -> submit() -> send() -> notifyAdmin() -> complaintSubmitted()"""
    report = get_object_or_404(PriceReport.objects.select_related("product", "market"), pk=report_id)
    if report.submitted_by_id == request.user.pk:
        messages.error(request, "You can't complain about your own report. You can add a comment instead.")
        return redirect(report.get_absolute_url())
    if not report.is_visible:
        messages.error(request, "This report has already been taken down.")
        return redirect(report.get_absolute_url())
    existing = report.complaints.filter(user=request.user, status__in=("OPEN", "UNDER_REVIEW")).first()
    form = ComplaintForm(request.POST or None)
    if request.method == "POST" and not existing and form.is_valid():
        complaint = request.user.report_incorrect_price(report, form.cleaned_data["reason"], form.cleaned_data["details"])
        ActivityLog.log(request.user, "complaint", f"{request.user.full_name} complained about report #{report.pk} ({report.product.name}).")
        messages.success(request, f"Complaint #{complaint.pk} was sent to the admins. You'll get a notification when it's handled.")
        return redirect("complaints:mine")
    return render(request, "complaints/new.html", {"report": report, "form": form, "existing": existing})


@login_required
def my_complaints(request):
    qs = request.user.complaints.select_related("report__product", "report__market")
    page = Paginator(qs, 15).get_page(request.GET.get("page"))
    return render(request, "complaints/mine.html", {"page_obj": page})
