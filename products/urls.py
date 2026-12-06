from django.urls import path

from . import views

app_name = "products"
urlpatterns = [
    path("", views.product_list, name="list"),
    path("stats/", views.stats_search, name="stats_search"),
    path("<int:pk>/", views.product_detail, name="detail"),
    path("<int:pk>/history/", views.price_history, name="history"),
    path("<int:pk>/compare/", views.compare, name="compare"),
]
