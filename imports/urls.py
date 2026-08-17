from django.urls import path

from . import views

app_name = "imports"

urlpatterns = [
    path("", views.upload_preview, name="upload_preview"),
]
