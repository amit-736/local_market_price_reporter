from django.conf import settings
from django.db import models
from django.utils import timezone


class NotificationType(models.TextChoices):
    COMPLAINT_SUBMITTED = "COMPLAINT_SUBMITTED", "Complaint submitted"
    COMPLAINT_RESOLVED = "COMPLAINT_RESOLVED", "Complaint resolved"
    COMPLAINT_DISMISSED = "COMPLAINT_DISMISSED", "Complaint dismissed"
    REPORT_APPROVED = "REPORT_APPROVED", "Report approved"
    REPORT_REJECTED = "REPORT_REJECTED", "Report rejected"
    REPORT_REMOVED = "REPORT_REMOVED", "Report removed"
    GENERAL = "GENERAL", "General"


ICONS = {
    NotificationType.COMPLAINT_SUBMITTED: "fa-flag",
    NotificationType.COMPLAINT_RESOLVED: "fa-circle-check",
    NotificationType.COMPLAINT_DISMISSED: "fa-circle-minus",
    NotificationType.REPORT_APPROVED: "fa-circle-check",
    NotificationType.REPORT_REJECTED: "fa-circle-xmark",
    NotificationType.REPORT_REMOVED: "fa-trash-can",
    NotificationType.GENERAL: "fa-bell",
}


class Notification(models.Model):
    """Class diagram: Notification (notificationId, message, notificationType, createdAt, isRead)."""

    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    message = models.CharField(max_length=300)
    notification_type = models.CharField(max_length=30, choices=NotificationType.choices, default=NotificationType.GENERAL)
    link = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    is_read = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"To {self.recipient}: {self.message[:40]}"

    @property
    def icon(self):
        return ICONS.get(self.notification_type, "fa-bell")

    @classmethod
    def send(cls, recipient, message, notification_type=NotificationType.GENERAL, link=""):
        return cls.objects.create(recipient=recipient, message=message[:300], notification_type=notification_type, link=link)

    def mark_as_read(self):
        if not self.is_read:
            self.is_read = True
            self.save(update_fields=["is_read"])
