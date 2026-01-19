from __future__ import annotations

from django.apps import AppConfig


class OpportunityConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.opportunity"
    verbose_name = "Opportunities"
