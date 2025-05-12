from __future__ import annotations

from django.db import models

from apps.authentication.models import CustomUser as User
from apps.base.models import BaseModel


class FursaFriend(BaseModel):
    """
    Model to track members of the Fursa Friends group.
    This allows admins to add multiple volunteers to a special group.
    """

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="fursa_friends",
        limit_choices_to={"user_type": "volunteer"},
    )
    added_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        related_name="added_fursa_friends",
        limit_choices_to={"user_type": "admin"},
    )

    class Meta:
        verbose_name = "Fursa Friend"
        verbose_name_plural = "Fursa Friends"

    def __str__(self):
        return f"{self.user.get_full_name() or self.user.email} - Fursa Friend"
