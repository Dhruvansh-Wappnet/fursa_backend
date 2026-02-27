from __future__ import annotations

from django.apps import AppConfig


class EmailTemplateConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.email_template"
    verbose_name = "Email Templates"
