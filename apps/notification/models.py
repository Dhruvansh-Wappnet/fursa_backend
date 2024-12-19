from __future__ import annotations

from django.db import models

from apps.authentication.models import CustomUser as User
from apps.base.models import BaseModel


# Create your models here.
class Notification(BaseModel):
    users = models.ManyToManyField(User, related_name="notifications", blank=True)
    title = models.CharField(max_length=255)
    message = models.TextField(null=True, blank=True)
    is_read = models.BooleanField(default=False)

    def __str__(self):
        return self.title
