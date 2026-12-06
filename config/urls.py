from django.conf import settings
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.static import serve

from core import views as core_views

admin.site.site_header = "Local Market Price Reporter – Django admin"

urlpatterns = [
    path("", core_views.home, name="home"),
    path("accounts/", include("accounts.urls")),
    path("dashboard/", include("dashboard.urls")),
    path("products/", include("products.urls")),
    path("markets/", include("markets.urls")),
    path("reports/", include("price_reports.urls")),
    path("complaints/", include("complaints.urls")),
    path("notifications/", include("notifications.urls")),
    path("staff/", include("dashboard.staff_urls")),
    path("manage/", include("dashboard.admin_urls")),
    path("django-admin/", admin.site.urls),
]

handler403 = "core.views.permission_denied"
handler404 = "core.views.page_not_found"

# Uploaded photos (product photos and price evidence). Django serves them itself, also when
# DEBUG is off, so the project works on simple hosts such as Render without extra setup.
urlpatterns += [
    re_path(r"^media/(?P<path>.*)$", serve, {"document_root": settings.MEDIA_ROOT}),
]
