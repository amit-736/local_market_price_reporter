from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils import timezone


class ComplaintStatus(models.TextChoices):
    OPEN = "OPEN", "Open"
    UNDER_REVIEW = "UNDER_REVIEW", "Under review"
    RESOLVED = "RESOLVED", "Resolved"
    DISMISSED = "DISMISSED", "Dismissed"


class ComplaintReason(models.TextChoices):
    TOO_HIGH = "Price is too high", "Price is too high"
    TOO_LOW = "Price is too low", "Price is too low"
    WRONG_PRODUCT = "Wrong product", "Wrong product"
    WRONG_MARKET = "Wrong market", "Wrong market"
    FAKE_EVIDENCE = "Misleading evidence", "Misleading evidence"
    OUTDATED = "Outdated price", "Outdated price"
    OTHER = "Other", "Other"


class Complaint(models.Model):
    """Class diagram: Complaint (complaintId, reason, details, createdAt, status, resolution)."""

    OPEN_STATES = (ComplaintStatus.OPEN, ComplaintStatus.UNDER_REVIEW)

    report = models.ForeignKey("price_reports.PriceReport", on_delete=models.CASCADE, related_name="complaints")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="complaints")
    reason = models.CharField(max_length=40, choices=ComplaintReason.choices)
    details = models.TextField(max_length=2000)
    created_at = models.DateTimeField(default=timezone.now)
    status = models.CharField(max_length=15, choices=ComplaintStatus.choices, default=ComplaintStatus.OPEN)
    resolution = models.TextField(blank=True)
    handled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="handled_complaints"
    )
    handled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Complaint #{self.pk} on report #{self.report_id}"

    @property
    def complaint_id(self):
        return self.pk

    @property
    def is_open(self):
        return self.status in self.OPEN_STATES

    def get_absolute_url(self):
        return reverse("complaints:mine")

    # ---- class diagram operations ---------------------------------------
    def submit(self):
        """Review Product sequence: submit() -> Notification.send() -> notifyAdmin()."""
        from accounts.models import AccountStatus, Role, User
        from notifications.models import Notification, NotificationType

        self.full_clean()
        self.save()
        admins = User.objects.filter(role=Role.ADMIN, account_status=AccountStatus.ACTIVE)
        for admin in admins:
            Notification.send(
                admin,
                f"New complaint #{self.pk} about {self.report.product.name} at {self.report.market.name}: {self.reason}.",
                NotificationType.COMPLAINT_SUBMITTED,
                link=reverse("manage:complaint_detail", args=[self.pk]),
            )
        return True

    def update_status(self, status, by=None):
        self.status = status
        if by is not None:
            self.handled_by = by
            self.handled_at = timezone.now()
        self.save(update_fields=["status", "handled_by", "handled_at"])
        return True

    def resolve(self, resolution, by=None):
        self.resolution = resolution
        self.save(update_fields=["resolution"])
        return self.update_status(ComplaintStatus.RESOLVED, by=by)

    def dismiss(self, resolution, by=None):
        self.resolution = resolution
        self.save(update_fields=["resolution"])
        return self.update_status(ComplaintStatus.DISMISSED, by=by)
