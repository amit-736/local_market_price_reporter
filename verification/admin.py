from django.contrib import admin

from .models import Comment, Verification

admin.site.register(Verification, list_display=["report", "user", "decision", "verified_at"])
admin.site.register(Comment, list_display=["report", "user", "created_at"])
