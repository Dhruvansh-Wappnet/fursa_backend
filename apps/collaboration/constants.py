from __future__ import annotations

from django.db import models


class OrgType(models.TextChoices):
    NON_PROFIT = "non-profit", "Non-Profit"
    CORPORATE = "corporate", "Corporate"
    GOVERNMENT = "government", "Government"
    TEAM_LEADER = "team leader", "Team Leader"


class StatusChoices(models.TextChoices):
    TO_DO = "TO_DO", "To Do"
    IN_PROGRESS = "IN_PROGRESS", "In Progress"
    COMPLETED = "COMPLETED", "Completed"
    ON_HOLD = "ON_HOLD", "On Hold"


class PriorityChoices(models.TextChoices):
    LOW = "LOW", "Low"
    MEDIUM = "MEDIUM", "Medium"
    HIGH = "HIGH", "High"
    URGENT = "URGENT", "Urgent"
