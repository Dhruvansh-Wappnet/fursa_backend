from __future__ import annotations

from django.db import models  # noqa


class VolunteerHealthStatusChoices(models.TextChoices):
    YES = "yes", "Yes"
    NO = "no", "No"
