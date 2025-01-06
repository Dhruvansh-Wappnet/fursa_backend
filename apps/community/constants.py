from __future__ import annotations

from django.db import models


class MediaType(models.TextChoices):
    IMAGE = "image", "Image"
    VIDEO = "video", "Video"


class ImpressionType(models.TextChoices):
    LIKE = "like", "Like"
    APPLAUD = "applaud", "Applaud"
    IDEA = "idea", "Idea"
