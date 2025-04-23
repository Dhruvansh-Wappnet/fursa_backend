from __future__ import annotations

from django.db import models

from apps.authentication.models import CustomUser as User
from apps.base.models import BaseModel
from apps.event.models import Event
from apps.opportunity.models import LearnServeOpportunity
from apps.opportunity.models import VolunteerOpportunity

# Create your models here.


class MyCalendar(BaseModel):
    """
    Model to save items in user's calendar.
    Can reference a volunteer opportunity, learn-serve opportunity or event.
    Only one of these three fields should be populated for any instance.
    """

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="calendar_items")
    volunteer_opportunity = models.ForeignKey(
        VolunteerOpportunity,
        on_delete=models.CASCADE,
        related_name="calendar_entries",
        null=True,
        blank=True,
    )
    learn_serve_opportunity = models.ForeignKey(
        LearnServeOpportunity,
        on_delete=models.CASCADE,
        related_name="calendar_entries",
        null=True,
        blank=True,
    )
    event = models.ForeignKey(
        Event, on_delete=models.CASCADE, related_name="calendar_entries", null=True, blank=True
    )
    is_saved = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                check=(
                    models.Q(
                        volunteer_opportunity__isnull=False,
                        learn_serve_opportunity__isnull=True,
                        event__isnull=True,
                    )
                    | models.Q(
                        volunteer_opportunity__isnull=True,
                        learn_serve_opportunity__isnull=False,
                        event__isnull=True,
                    )
                    | models.Q(
                        volunteer_opportunity__isnull=True,
                        learn_serve_opportunity__isnull=True,
                        event__isnull=False,
                    )
                ),
                name="one_item_type_only_in_calendar",
            )
        ]

    def __str__(self):
        item_type = ""
        item_name = ""

        if self.volunteer_opportunity:
            item_type = "Volunteer Opportunity"
            item_name = (
                self.volunteer_opportunity.title_en or self.volunteer_opportunity.title_ar
            )
        elif self.learn_serve_opportunity:
            item_type = "Learn & Serve Opportunity"
            item_name = (
                self.learn_serve_opportunity.title_en or self.learn_serve_opportunity.title_ar
            )
        elif self.event:
            item_type = "Event"
            item_name = self.event.title_en or self.event.title_ar

        return f"{self.user}'s calendar - {item_type}: {item_name}"
