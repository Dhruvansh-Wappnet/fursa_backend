from __future__ import annotations

from django.db import models


class LanguageChoices(models.TextChoices):
    ENGLISH = "en", "English"
    ARABIC = "ar", "Arabic"


class OpportunityStatusChoices(models.TextChoices):
    UPCOMING = "upcoming", "Upcoming"
    INPROGRESS = "inprogress", "In Progress"
    COMPLETED = "completed", "Completed"
    CANCELLED = "cancelled", "Cancelled"
