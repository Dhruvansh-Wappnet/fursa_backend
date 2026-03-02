from __future__ import annotations

from django import template
from django.conf import settings

register = template.Library()


@register.simple_tag
def storage_base_url():
    """
    Returns the base URL for storage to be used in templates.
    This replaces the context processor so it works locally and in background tasks (Celery).
    """
    return getattr(settings, "STORAGE_BASE_URL", "https://storage.googleapis.com/forsa")
