from __future__ import annotations

from django.db import models
from django_ckeditor_5.fields import CKEditor5Field

from .constants import LANGUAGE_CHOICES
from .constants import TEMPLATE_CHOICES
from apps.base.models import BaseModel


class EmailTemplate(BaseModel):
    name = models.CharField(max_length=100, choices=TEMPLATE_CHOICES)
    language = models.CharField(max_length=2, choices=LANGUAGE_CHOICES, default="en")
    subject = models.CharField(max_length=255)
    content = CKEditor5Field(
        "Content",
        config_name="default",
        help_text="Use HTML for formatting. Use {{ variable }} for dynamic content.",
        blank=True,
        null=True,
    )

    class Meta:
        unique_together = ("name", "language")

    def __str__(self):
        return f"{self.get_name_display()} ({self.get_language_display()})"
