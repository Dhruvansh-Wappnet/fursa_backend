from __future__ import annotations

from django.db import models


class LanguageChoices(models.TextChoices):
    ENGLISH = "en", "English"
    ARABIC = "ar", "Arabic"
