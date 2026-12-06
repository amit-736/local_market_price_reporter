from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class VerificationDecision(models.TextChoices):
    ACCURATE = "ACCURATE", "Accurate"
    INACCURATE = "INACCURATE", "Inaccurate"


class Verification(models.Model):
    """Class diagram: Verification (verificationId, decision, verifiedAt, comment)."""

    report = models.ForeignKey("price_reports.PriceReport", on_delete=models.CASCADE, related_name="verifications")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="verifications")
    decision = models.CharField(max_length=10, choices=VerificationDecision.choices)
    verified_at = models.DateTimeField(default=timezone.now)
    comment = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-verified_at"]
        constraints = [models.UniqueConstraint(fields=["report", "user"], name="one_vote_per_user_per_report")]

    def __str__(self):
        return f"{self.user} voted {self.decision} on #{self.report_id}"

    def clean(self):
        if self.report.submitted_by_id == self.user_id:
            raise ValidationError("You cannot verify your own price report.")
        if self.report.status == self.report.Status.PENDING:
            raise ValidationError("You can vote once staff have approved this report.")
        if self.report.status != self.report.Status.ACTIVE:
            raise ValidationError("This report is no longer open for voting.")
        if Verification.objects.filter(report=self.report, user=self.user).exclude(pk=self.pk).exists():
            raise ValidationError("You have already voted on this report.")

    def save_vote(self):
        self.full_clean()
        self.save()
        return True


class Comment(models.Model):
    """Class diagram: Comment (commentId, content, createdAt, updatedAt)."""

    report = models.ForeignKey("price_reports.PriceReport", on_delete=models.CASCADE, related_name="comments")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="comments")
    content = models.TextField(max_length=1000)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"Comment by {self.user} on #{self.report_id}"

    @property
    def was_edited(self):
        return bool(self.updated_at and (self.updated_at - self.created_at).total_seconds() > 60)

    def edit(self, new_content):
        self.content = new_content
        self.save(update_fields=["content", "updated_at"])
        return True
