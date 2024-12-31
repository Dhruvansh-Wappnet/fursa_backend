from __future__ import annotations

from django.db import models

from apps.base.models import BaseModel


# Create your models here.
class Achievement(BaseModel):
    id = models.AutoField(primary_key=True)
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True, null=True)
    achieved_date = models.DateField(blank=True, null=True)

    def __str__(self):
        return self.title
