from __future__ import annotations

from django.db import models

from apps.authentication.models import CustomUser as User
from apps.base.models import BaseModel
from apps.collaboration.constants import OrgType as ot
from apps.collaboration.constants import PriorityChoices
from apps.collaboration.constants import StatusChoices


class Organization(BaseModel):
    name = models.CharField(max_length=255)
    org_type = models.CharField(
        max_length=50,
        choices=ot.choices,
        default=ot.CORPORATE,
    )
    creator = models.ForeignKey(
        User, on_delete=models.CASCADE, null=True, related_name="created_organizations"
    )
    about = models.TextField(blank=True, null=True)
    email = models.EmailField(unique=True, null=True, blank=True)
    website = models.URLField(blank=True, null=True)
    phone_number = models.CharField(max_length=15, blank=True, null=True)
    address = models.TextField(blank=True, null=True)
    country = models.CharField(max_length=100, blank=True, null=True)
    state = models.CharField(max_length=100, blank=True, null=True)
    city = models.CharField(max_length=100, blank=True, null=True)
    postal_code = models.CharField(max_length=20, blank=True, null=True)

    def __str__(self):
        return f"{self.name} - {self.org_type}"


class Role(models.Model):
    """
    Model to represent different roles that can be assigned to volunteers.
    """

    name = models.CharField(max_length=255)
    instructions = models.TextField(blank=True, null=True)
    whatsapp_number = models.CharField(max_length=15, blank=True, null=True)
    whatsapp_group_link = models.URLField(max_length=255, blank=True, null=True)

    def __str__(self):
        return self.name


class Task(models.Model):
    """
    Model to represent tasks that can be assigned to roles.
    """

    title = models.CharField(max_length=255)
    description = models.TextField(null=True, blank=True)
    deadline = models.DateTimeField(null=True, blank=True)
    task_status = models.CharField(
        max_length=20, choices=StatusChoices.choices, default=StatusChoices.TO_DO
    )
    task_priority = models.CharField(
        max_length=20, choices=PriorityChoices.choices, default=PriorityChoices.LOW
    )
    roles = models.ManyToManyField(Role, related_name="tasks", blank=True)

    def __str__(self):
        return self.title
