from __future__ import annotations

from django.db import models


class EventStatus(models.TextChoices):
    UPCOMING = "upcoming", "Upcoming"
    ONGOING = "ongoing", "Ongoing"
    COMPLETED = "completed", "Completed"
    CANCELLED = "cancelled", "Cancelled"
    POSTPONED = "postponed", "Postponed"
    FULL = "full", "Full"


class EventType(models.TextChoices):
    OPPORTUNITY = "opportunity", "Opportunity"
    WORKSHOP = "workshop", "Workshop"


class WorkshopFormat(models.TextChoices):
    ONLINE = "online", "Online"
    OFFLINE = "offline", "Offline"
    HYBRID = "hybrid", "Hybrid"
