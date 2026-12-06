from django.urls import path

from . import staff_views as v

app_name = "staff"
urlpatterns = [
    path("", v.staff_dashboard, name="dashboard"),
    path("pending/", v.pending_reports, name="pending"),
    path("review/<int:pk>/", v.review_report, name="review"),
    path("collect/", v.collect_data, name="collect"),
    path("collect/api/", v.collect_data_api, name="collect_api"),
]
