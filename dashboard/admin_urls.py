from django.urls import path

from . import admin_views as v

app_name = "manage"
urlpatterns = [
    path("", v.admin_dashboard, name="dashboard"),
    path("activity/", v.activity_log, name="activity"),
    path("products/", v.products, name="products"),
    path("products/add/", v.product_add, name="product_add"),
    path("products/<int:pk>/edit/", v.product_edit, name="product_edit"),
    path("categories/", v.categories, name="categories"),
    path("categories/<int:pk>/edit/", v.category_edit, name="category_edit"),
    path("areas/", v.areas, name="areas"),
    path("areas/<int:pk>/edit/", v.area_edit, name="area_edit"),
    path("staff/", v.staff_list, name="staff"),
    path("price-reports/<int:pk>/delete/", v.report_delete, name="report_delete"),
    path("markets/", v.markets, name="markets"),
    path("markets/add/", v.market_add, name="market_add"),
    path("markets/<int:pk>/edit/", v.market_edit, name="market_edit"),
    path("markets/<int:pk>/toggle/", v.market_toggle, name="market_toggle"),
    path("users/", v.users, name="users"),
    path("users/add/", v.user_add, name="user_add"),
    path("users/<int:pk>/", v.user_edit, name="user_edit"),
    path("complaints/", v.complaints, name="complaints"),
    path("complaints/<int:pk>/", v.complaint_detail, name="complaint_detail"),
    path("flagged/", v.flagged, name="flagged"),
    path("flagged/<int:pk>/", v.flagged_detail, name="flagged_detail"),
    path("price-reports/", v.all_reports, name="reports"),
    path("reports/", v.generate, name="generate"),
    path("reports/<int:pk>/", v.summary, name="summary"),
    path("reports/<int:pk>/csv/", v.summary_csv, name="summary_csv"),
    path("reports/<int:pk>/pdf/", v.summary_pdf, name="summary_pdf"),
]
