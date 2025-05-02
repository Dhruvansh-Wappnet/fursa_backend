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


class AttendanceStatusChoices(models.TextChoices):
    PENDING = "PENDING", "Pending"
    ENTRY = "ENTRY", "Entry Recorded"
    EXIT = "EXIT", "Exit Recorded"
    COMPLETED = "COMPLETED", "Completed"


class NationalityChoices(models.TextChoices):
    KUWAITIS = "kuwaitis", "Kuwaitis"
    ALL = "all", "All"
    OTHER = "other", "Other"


class DeletionStatusChoices(models.TextChoices):
    NOT_REQUESTED = "not_requested", "Not Requested"
    PENDING = "pending", "Pending"
    APPROVED = "approved", "Approved"
    REJECTED = "rejected", "Rejected"
