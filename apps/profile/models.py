from __future__ import annotations

from django.db import models

from apps.authentication.models import CustomUser as User
from apps.base.models import BaseModel


class Achievement(BaseModel):
    id = models.AutoField(primary_key=True)
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True, null=True)
    achieved_date = models.DateField(blank=True, null=True)

    def __str__(self):
        return self.title


class Skill(BaseModel):
    id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=50)
    description = models.TextField(blank=True, null=True)

    def __str__(self):
        return self.name


class Interest(BaseModel):
    id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=50)
    description = models.TextField(blank=True, null=True)

    def __str__(self):
        return self.name


class Volunteer(BaseModel):
    """
    Volunteer model stores details about volunteer-specific users.
    """

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="volunteer_profile",
    )
    volunteer_role = models.CharField(max_length=50, null=True, blank=True)
    total_volunteer_hours = models.FloatField(default=0.0)
    completed_workshops = models.IntegerField(default=0)
    # Many-to-Many Relationships
    achievements = models.ManyToManyField(Achievement, related_name="users", blank=True)
    skills = models.ManyToManyField(Skill, related_name="users", blank=True)
    interests = models.ManyToManyField(Interest, related_name="users", blank=True)

    def __str__(self):
        return f"{self.user.email} - {self.volunteer_role}"
