from django.urls import path

from . import views

app_name = "price_reports"
urlpatterns = [
    path("submit/", views.submit, name="submit"),
    path("mine/", views.my_reports, name="mine"),
    path("<int:pk>/", views.detail, name="detail"),
    path("<int:pk>/vote/", views.vote, name="vote"),
    path("<int:pk>/comments/", views.add_comment, name="comment"),
    path("comments/<int:pk>/edit/", views.edit_comment, name="comment_edit"),
    path("comments/<int:pk>/delete/", views.delete_comment, name="comment_delete"),
]
