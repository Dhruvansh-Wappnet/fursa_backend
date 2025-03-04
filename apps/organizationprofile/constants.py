from __future__ import annotations

from django.db import models


class OrganizerTypeChoices(models.TextChoices):
    PUBLIC = "public", "Public"
    PRIVATE = "private", "Private"
    VOLUNTEERING_TEAM = "volunteering_team", "Volunteering Team"


class RegistrationTypeChoices(models.TextChoices):
    GOVERNMENT = "government", "Government"
    PRIVATE = "private", "Private"


class OrganizationStatusChoices(models.TextChoices):
    PENDING = "pending", "Pending"
    APPROVED = "approved", "Approved"
    REJECTED = "rejected", "Rejected"
