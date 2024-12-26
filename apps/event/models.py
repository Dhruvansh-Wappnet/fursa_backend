from __future__ import annotations

from datetime import timedelta  # noqa
from io import BytesIO

import qrcode
from django.core.files.base import ContentFile
from django.db import models
from django.utils import timezone  # noqa

from .constants import ApplicationStatus as aps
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

    def generate_qr_code_data(self):
        """Generate the data for the QR code based on event id and title."""
        return f"{self.id}-{self.title}"

    def generate_qr_code(self):
        """Generate and return the QR code image."""
        qr_code_data = self.generate_qr_code_data()

        # Create the QR code image
        img = qrcode.make(qr_code_data)

        # Save the QR code image to a file-like object
        buffer = BytesIO()
        img.save(buffer)
        buffer.seek(0)

        # Define file name (using event ID)
        file_name = f"event_{self.id}_qr.png"

        # Save the QR code image to the model's `qr_code` field
        self.qr_code.save(file_name, ContentFile(buffer.read()), save=False)

    def save(self, *args, **kwargs):
        """Override the save method to generate QR code on creation and updates."""
        if self.pk is None:  # If the event is being created
            super().save(*args, **kwargs)
            self.generate_qr_code()
        else:  # If the event is being updated
            original = Event.objects.get(pk=self.pk)
            if original.title != self.title:  # If title has changed
                self.generate_qr_code()

        super().save(*args, **kwargs)

    def update_status_if_full(self):
        """
        Update the event status to 'full' if the number of
        active applications has reached max_attendees.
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
    # is_published = models.BooleanField(default=False)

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


# class VolunteerInstructions(BaseModel):
#     opportunity = models.ForeignKey(
#         Opportunity, on_delete=models.CASCADE, related_name="instructions"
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
#     whatsapp_group_link = models.URLField(blank=True, null=True)
#     whatsapp_number = models.CharField(max_length=15, null=True, blank=True)

#     def __str__(self):
#         return f"Instructions for {self.volunteer or 'General'} in
# {self.opportunity.opportunity_title}"
