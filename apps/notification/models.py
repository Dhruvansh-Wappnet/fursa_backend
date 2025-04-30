from __future__ import annotations

from django.db import models

from apps.authentication.models import CustomUser as User
from apps.base.models import BaseModel


# Create your models here.
class Notification(BaseModel):
    title_en = models.CharField(max_length=255, null=True, blank=True)
    title_ar = models.CharField(max_length=255, null=True, blank=True)
    message_en = models.TextField(blank=True, null=True)
    message_ar = models.TextField(blank=True, null=True)

    def __str__(self):
        return f"{self.title_en} - {self.title_ar}"


class UserNotification(BaseModel):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    notification = models.ForeignKey(Notification, on_delete=models.CASCADE)
    is_read = models.BooleanField(default=False)

    class Meta:
        verbose_name = "Notification"
        verbose_name_plural = "Notifications"

    def __str__(self):
        return f"{self.user.email}"
