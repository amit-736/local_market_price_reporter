from django.contrib import admin

from .models import ActivityLog, ReportSummary

admin.site.register(ReportSummary, list_display=["start_date", "end_date", "total_reports", "approved_reports", "generated_at"])
admin.site.register(ActivityLog, list_display=["created_at", "actor", "action", "description"])
