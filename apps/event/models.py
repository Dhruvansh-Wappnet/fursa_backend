from __future__ import annotations

from datetime import timedelta

from django.db import models
from django.utils import timezone

from .constants import ApplicationStatus as aps
from .constants import EventStatus
from .constants import EventStatus as es
from .constants import EventType as et
from apps.authentication.models import CustomUser as User
from apps.base.models import BaseModel
from apps.base.utils import get_event_image_path
from apps.base.utils import get_event_qr_code_path
from apps.collaboration.models import Organization
from apps.marketing.models import Sponsor
from apps.marketing.models import Tag
from apps.profile.models import Interest
from apps.profile.models import Skill
from apps.profile.models import Volunteer


class Event(BaseModel):
    title = models.CharField(max_length=255)
    description = models.TextField(null=True, blank=True)
    event_type = models.CharField(max_length=20, choices=et.choices)
    event_status = models.CharField(max_length=20, choices=es.choices, default=es.UPCOMING)
    created_by = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="events", null=True, blank=True
    )
    start_datetime = models.DateTimeField(null=True, blank=True)
    end_datetime = models.DateTimeField(null=True, blank=True)
    location = models.CharField(max_length=255, null=True, blank=True)
    qr_code = models.ImageField(upload_to=get_event_qr_code_path, blank=True, null=True)
    communication_room_link = models.URLField(blank=True, null=True)
    whatsapp_group_link = models.URLField(blank=True, null=True)
    whatsapp_group_number = models.CharField(max_length=15, null=True, blank=True)
    max_attendees = models.PositiveIntegerField(default=0, null=True, blank=True)
    min_attendees = models.PositiveIntegerField(default=0, null=True, blank=True)
    registration_deadline = models.DateTimeField(null=True, blank=True)
    event_instructions = models.TextField(blank=True, null=True)
    tags = models.ManyToManyField(Tag, related_name="events", blank=True)
    sponsors = models.ManyToManyField(Sponsor, related_name="events", blank=True)

    def __str__(self):
        return f"{self.title} ({self.get_event_type_display()}) - {self.event_status}"

    # def update_status_based_on_time(self):
    #     """
    #     Update the event status to 'ongoing' if the current time is between start_datetime and end_datetime.
    #     Update the event status to 'completed' if the event is past the end_datetime.
    #     """
    #     current_time = timezone.now()

    #     # Check if event is ongoing
    #     if self.start_datetime <= current_time <= self.end_datetime:
    #         if self.event_status != es.ONGOING:
    #             self.event_status = es.ONGOING
    #             self.save()

    #     # Check if event is completed
    #     elif current_time > self.end_datetime:
    #         if self.event_status != es.COMPLETED:
    #             self.event_status = es.COMPLETED
    #             self.save()

    def update_status_if_full(self):
        """
        Update the event status to 'full' if the number of active applications has reached max_attendees.
        """
        active_applications_count = self.applications.exclude(
            application_status=aps.CANCELLED
        ).count()
        if self.max_attendees and active_applications_count >= self.max_attendees:
            self.event_status = es.FULL
            self.save()


class Opportunity(BaseModel):
    event = models.ForeignKey(
        Event,
        on_delete=models.CASCADE,
        related_name="opportunities",
    )
    organizer = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="opportunities",
    )
    opportunity_title = models.CharField(max_length=255)
    opportunity_description = models.TextField(null=True, blank=True)
    skills_required = models.ManyToManyField(Skill, related_name="opportunities")
    interests_required = models.ManyToManyField(Interest, related_name="opportunities")
    instructions = models.TextField(blank=True, null=True)
    pre_plan = models.TextField(blank=True, null=True)
    volunteering_time = models.DurationField(null=True, blank=True)
    volunteers_needed = models.PositiveIntegerField(default=0)
    causes = models.TextField(blank=True, null=True)
    opportunity_tags = models.ManyToManyField(Tag, related_name="opportunities", blank=True)

    class Meta:
        verbose_name_plural = "Opportunities"


class Image(BaseModel):
    event = models.ForeignKey(
        Event, on_delete=models.CASCADE, related_name="images", null=True, blank=True
    )
    opportunity = models.ForeignKey(
        Opportunity,
        on_delete=models.CASCADE,
        related_name="images",
        null=True,
        blank=True,
    )
    image = models.ImageField(upload_to=get_event_image_path)


# Application Model (for both Opportunities and Workshops)
class Application(BaseModel):
    volunteer = models.ForeignKey(
        Volunteer, on_delete=models.CASCADE, related_name="applications"
    )
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="applications")
    application_status = models.CharField(
        max_length=20,
        choices=aps.choices,
        default=aps.PENDING,
    )
    applied_at = models.DateTimeField(auto_now_add=True)
    attendance_confirmed = models.BooleanField(null=True, blank=True)
    is_announced = models.BooleanField(default=False)
    reminder_sent = models.BooleanField(default=False)

    class Meta:
        unique_together = ("volunteer", "event")
        ordering = ["-applied_at"]

    def __str__(self):
        return f"{self.volunteer} - {self.event.title} ({self.application_status})"


#     def send_reminder(self):
#         # Logic to send a reminder 2-3 days before the event
#         if (
#             not self.reminder_sent
#             and self.event.start_datetime - timezone.now() <= timedelta(days=3)
#         ):
#             # Send reminder
#             self.reminder_sent = True
#             self.save()


# class VolunteerInstructions(BaseModel):
#     event = models.ForeignKey(
#         Event, on_delete=models.CASCADE, related_name="instructions"
#     )
#     volunteer = models.ForeignKey(
#         Volunteer,
#         on_delete=models.SET_NULL,
#         null=True,
#         blank=True,
#         related_name="instructions",
#     )
#     role = models.CharField(max_length=100, null=True, blank=True)
#     volunteer_instructions = models.TextField(null=True, blank=True)

#     def __str__(self):
#         return f"Instructions for {self.volunteer or 'General'} in {self.event.title}"


# # Feedback Model (for both Opportunities and Workshops)
# class Feedback(BaseModel):
#     volunteer = models.ForeignKey(
#         Volunteer, on_delete=models.CASCADE, related_name="feedbacks"
#     )
#     event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="feedbacks")
#     rating = models.PositiveIntegerField(default=0)
#     comments = models.TextField(blank=True, null=True)
#     feedback_date = models.DateTimeField(auto_now_add=True)

#     def __str__(self):
#         return f"Feedback for {self.event.title} by {self.volunteer}"


# Workshop Model (inheriting from Event)
# class Workshop(BaseModel):
#     event = models.ForeignKey(
#         Event,
#         on_delete=models.CASCADE,
#         related_name="workshops",
#     )
#     volunteer = models.ForeignKey(
#         Volunteer,
#         on_delete=models.CASCADE,
#         related_name="workshops",
#     )
#     capacity = models.PositiveIntegerField(null=True, blank=True)

#     class Meta:
#         verbose_name_plural = "Workshops"

# Certificate Model (for both Opportunities and Workshops)
# class Certificate(BaseModel):
#     volunteer = models.ForeignKey(
#         Volunteer, on_delete=models.CASCADE, related_name="certificates"
#     )
#     event = models.ForeignKey(
#         Event, on_delete=models.CASCADE, related_name="certificates"
#     )
#     issued_at = models.DateTimeField(default=now)
#     certificate_url = models.URLField()

#     def __str__(self):
#         return f"Certificate for {self.event.title} issued to {self.volunteer}"


# class Reminder(models.Model):
#     user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="reminders")
#     event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="reminders")
#     reminder_time = models.DateTimeField()
#     sent = models.BooleanField(default=False)

#     def __str__(self):
#         return f"Reminder for {self.user.username} - {self.event.title}"
