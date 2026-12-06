def role_counts(request):
    """Badge counts for the staff/admin sidebar."""
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated or not user.is_staff_role:
        return {}
    from complaints.models import Complaint
    from price_reports.models import PriceReport

    data = {"nav_pending_reports": PriceReport.objects.pending().count()}
    if user.is_admin_role:
        data["nav_open_complaints"] = Complaint.objects.filter(status__in=Complaint.OPEN_STATES).count()
    return data
