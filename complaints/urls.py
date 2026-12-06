from django.urls import path

from . import views

app_name = "complaints"
urlpatterns = [
    path("", views.my_complaints, name="mine"),
    path("new/<int:report_id>/", views.new_complaint, name="new"),
]
