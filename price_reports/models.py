import os
from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
from django.db.models import Count, Q
from django.urls import reverse
from django.utils import timezone


class PriceReportQuerySet(models.QuerySet):
    def approved(self):
        return self.filter(status=PriceReport.Status.ACTIVE)

    def pending(self):
        return self.filter(status=PriceReport.Status.PENDING)

    def visible(self):
        return self.filter(status__in=PriceReport.VISIBLE_STATES)

    def with_vote_counts(self):
        qs = self.annotate(
            accurate_votes=Count("verifications", filter=Q(verifications__decision="ACCURATE"), distinct=True),
            inaccurate_votes=Count("verifications", filter=Q(verifications__decision="INACCURATE"), distinct=True),
        )
        # Django ignores Meta.ordering in GROUP BY queries, so keep newest-first explicitly.
        return qs if self.query.order_by else qs.order_by("-report_date", "-submitted_at")


class PriceReport(models.Model):
    """Class diagram: PriceReport (reportId, price, description, reportDate, submittedAt, status).

    ReportStatus in the class diagram is ACTIVE / BLOCKED / INACTIVE. PENDING is
    added for a report that has been submitted but not yet rechecked by staff
    (Recheck Information sequence: "viewPendingReports").
      PENDING  - submitted, waiting for staff review
      ACTIVE   - approved (staff approval, or collected by staff)
      BLOCKED  - rejected by staff, or blocked after a valid complaint
      INACTIVE - removed by admin as incorrect information
    """

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending review"
        ACTIVE = "ACTIVE", "Approved"
        BLOCKED = "BLOCKED", "Blocked"
        INACTIVE = "INACTIVE", "Removed"

    class Source(models.TextChoices):
        USER = "USER", "Community report"
        STAFF = "STAFF", "Collected by staff"

    VISIBLE_STATES = (Status.PENDING, Status.ACTIVE)

    submitted_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="price_reports")
    product = models.ForeignKey("products.Product", on_delete=models.PROTECT, related_name="price_reports")
    market = models.ForeignKey("markets.Market", on_delete=models.PROTECT, related_name="price_reports")
    price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01")), MaxValueValidator(Decimal("1000000"))],
        help_text="Price in BDT (৳)",
    )
    description = models.TextField(blank=True)
    report_date = models.DateField(default=timezone.localdate, help_text="Date the price was observed")
    submitted_at = models.DateTimeField(default=timezone.now)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    source = models.CharField(max_length=10, choices=Source.choices, default=Source.USER)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="reviewed_reports"
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_note = models.CharField(max_length=255, blank=True)

    objects = PriceReportQuerySet.as_manager()

    class Meta:
        ordering = ["-report_date", "-submitted_at"]
        indexes = [
            models.Index(fields=["product", "status", "report_date"]),
            models.Index(fields=["market", "status"]),
        ]

    def __str__(self):
        return f"#{self.pk} {self.product.name} @ {self.market.name}: ৳{self.price}"

    @property
    def report_id(self):
        return self.pk

    def get_absolute_url(self):
        return reverse("price_reports:detail", args=[self.pk])

    @property
    def is_visible(self):
        return self.status in self.VISIBLE_STATES

    # ---- class diagram operations ---------------------------------------
    def submit(self):
        self.full_clean(exclude=["submitted_by"])
        self.save()
        return True

    def add_evidence(self, evidence):
        if evidence.report_id != self.pk:
            evidence.report = self
            evidence.save()
        return True

    def change_status(self, status, by=None, note=""):
        self.status = status
        self.reviewed_by = by
        self.reviewed_at = timezone.now()
        if note:
            self.review_note = note[:255]
        self.save(update_fields=["status", "reviewed_by", "reviewed_at", "review_note"])
        return True

    def get_verification_count(self):
        counts = self.verifications.aggregate(
            accurate=Count("id", filter=Q(decision="ACCURATE")),
            inaccurate=Count("id", filter=Q(decision="INACCURATE")),
        )
        counts["total"] = counts["accurate"] + counts["inaccurate"]
        counts["accuracy"] = round(100 * counts["accurate"] / counts["total"]) if counts["total"] else None
        return counts


def evidence_upload_to(instance, filename):
    ext = os.path.splitext(filename)[1].lower() or ".jpg"
    now = timezone.now()
    return f"evidence/{now:%Y/%m}/report-{instance.report_id or 'new'}-{now:%H%M%S%f}{ext}"


class PriceEvidence(models.Model):
    """Class diagram: PriceEvidence (evidenceId, filePath, fileType, caption, uploadedAt)."""

    report = models.ForeignKey(PriceReport, on_delete=models.CASCADE, related_name="evidence")
    file = models.ImageField(upload_to=evidence_upload_to)
    file_type = models.CharField(max_length=20, blank=True)
    caption = models.CharField(max_length=150, blank=True)
    uploaded_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["uploaded_at"]

    def __str__(self):
        return f"Evidence #{self.pk} for report #{self.report_id}"

    @property
    def file_path(self):
        return self.file.name

    def upload(self, uploaded_file, caption=""):
        self.file_type = (getattr(uploaded_file, "content_type", "") or "").replace("image/", "").upper()[:20]
        self.caption = caption
        self.file.save(os.path.basename(uploaded_file.name), uploaded_file, save=False)
        self.save()
        return True

    def delete(self, *args, **kwargs):
        storage, name = self.file.storage, self.file.name
        result = super().delete(*args, **kwargs)
        still_used = name and PriceEvidence.objects.filter(file=name).exists()
        if name and not still_used and storage.exists(name):
            storage.delete(name)
        return result
