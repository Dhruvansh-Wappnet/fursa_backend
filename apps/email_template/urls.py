from __future__ import annotations

from django.urls import include
from django.urls import path

from apps.email_template.views import email_template_live_preview

urlpatterns = [
    path("ckeditor5/", include("django_ckeditor_5.urls")),
    path(
        "admin/email_template/live-preview/",
        email_template_live_preview,
        name="admin_email_template_live_preview",
    ),
]
