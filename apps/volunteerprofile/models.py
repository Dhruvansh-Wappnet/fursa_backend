from django.db import models
from django.conf import settings
from apps.authentication.models import CustomUser as User
from apps.base.models import BaseModel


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

    def __str__(self):
        return f"{self.user.email} - {self.volunteer_role}"
