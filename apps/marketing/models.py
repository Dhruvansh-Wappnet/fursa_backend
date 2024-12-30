from __future__ import annotations

from django.db import models

from apps.base.models import BaseModel
from apps.base.utils import get_sponsor_logo_path


class Tag(BaseModel):
    name = models.CharField(max_length=255, unique=True)
    description = models.TextField(null=True, blank=True)

    def __str__(self):
        return self.name


class Sponsor(BaseModel):
    name = models.CharField(max_length=255, null=True, blank=True)
    description = models.TextField(null=True, blank=True)
    logo = models.ImageField(upload_to=get_sponsor_logo_path, null=True, blank=True)
    website = models.URLField(null=True, blank=True)

    def __str__(self):
        return self.name
