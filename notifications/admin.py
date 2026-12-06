from django.contrib import admin

from .models import Notification

admin.site.register(Notification, list_display=["recipient", "notification_type", "is_read", "created_at"], list_filter=["notification_type", "is_read"])
