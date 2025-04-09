from __future__ import annotations

from django.db import models

from apps.base.models import BaseModel
from apps.opportunity.constants import LanguageChoices


class ContactUsModel(BaseModel):
    name_en = models.CharField(max_length=100, null=True, blank=True)
    name_ar = models.CharField(max_length=100, null=True, blank=True)
    email = models.EmailField()
    message_en = models.TextField(null=True, blank=True)
    message_ar = models.TextField(null=True, blank=True)
    primary_language = models.CharField(
        max_length=2,
        choices=LanguageChoices.choices,
        default=LanguageChoices.ENGLISH,
        null=True,
        blank=True,
    )

    def __str__(self):
        return self.name_en
