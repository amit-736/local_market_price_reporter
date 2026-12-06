from django.contrib import admin

from .models import Complaint

admin.site.register(Complaint, list_display=["id", "report", "user", "reason", "status", "created_at"], list_filter=["status"])
