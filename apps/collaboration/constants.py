from django.db import models


class OrgType(models.TextChoices):
    NON_PROFIT = "non-profit", "Non-Profit"
    CORPORATE = "corporate", "Corporate"
    GOVERNMENT = "government", "Government"
    TEAM_LEADER = "team leader", "Team Leader"
