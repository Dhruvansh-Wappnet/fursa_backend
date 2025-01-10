from __future__ import annotations

from django.db import models

from .constants import EventStatus as es
from .constants import EventType as et
from .constants import WorkshopFormat as wf
from apps.base.models import BaseModel
from apps.base.utils import get_event_image_path
from apps.base.utils import get_event_qr_code_path
from apps.base.utils import get_instructor_profile_path
from apps.base.utils import get_workshop_file_path
from apps.collaboration.models import Organization
from apps.marketing.models import Sponsor
from apps.marketing.models import Tag


class Event(models.Model):
    title = models.CharField(max_length=255)
    description = models.TextField(null=True, blank=True)
    event_type = models.CharField(max_length=20, choices=et.choices)
    event_status = models.CharField(max_length=20, choices=es.choices, default=es.UPCOMING)
    start_datetime = models.DateTimeField(null=True, blank=True)
    end_datetime = models.DateTimeField(null=True, blank=True)
    location = models.CharField(max_length=255, null=True, blank=True)
    qr_code = models.ImageField(upload_to=get_event_qr_code_path, blank=True, null=True)
    max_attendees = models.PositiveIntegerField(default=0, null=True, blank=True)
    min_attendees = models.PositiveIntegerField(default=0, null=True, blank=True)
    registration_deadline = models.DateTimeField(null=True, blank=True)
    event_instructions = models.TextField(blank=True, null=True)
    tags = models.ManyToManyField(Tag, related_name="events", blank=True)
    sponsors = models.ManyToManyField(Sponsor, related_name="events", blank=True)

    class Meta:
        abstract = True

    def __str__(self):
        return f"{self.title} ({self.get_event_type_display()}) - {self.event_status}"


class Opportunity(Event, BaseModel):
    organizer = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="opportunities",
    )
    skills_required = models.TextField(blank=True, null=True)
    pre_plan = models.TextField(blank=True, null=True)
    volunteering_time = models.DurationField(null=True, blank=True)
    volunteers_needed = models.PositiveIntegerField(default=0)
    causes = models.TextField(blank=True, null=True)
    is_published = models.BooleanField(default=False)
    publish_datetime = models.DateTimeField(null=True, blank=True)
    high_visibility = models.BooleanField(default=False)

    class Meta:
        verbose_name_plural = "Opportunities"
        ordering = ["-high_visibility", "-publish_datetime"]


class OpportunityImage(BaseModel):
    opportunity = models.ForeignKey(
        Opportunity, on_delete=models.CASCADE, related_name="opportunity_images"
    )
    title = models.CharField(max_length=255, null=True, blank=True)
    image = models.ImageField(upload_to=get_event_image_path)

    def __str__(self):
        return self.title if self.title else f"Image {self.id}"


class Workshop(Event, BaseModel):
    organizer = models.ForeignKey(
        "profile.Volunteer", on_delete=models.CASCADE, related_name="workshops"
    )
    workshop_type = models.CharField(max_length=20, null=True, blank=True)
    workshop_format = models.CharField(
        max_length=20, choices=wf.choices, null=True, blank=True
    )
    is_published = models.BooleanField(default=False)
    publish_datetime = models.DateTimeField(null=True, blank=True)
    insurance_price = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True
    )
    prerequisites_health_conditions = models.TextField(null=True, blank=True)
    files_upload = models.FileField(upload_to=get_workshop_file_path, null=True, blank=True)
    tags = models.ManyToManyField(Tag, related_name="workshops", blank=True)
    sponsors = models.ManyToManyField(Sponsor, related_name="workshops", blank=True)

    def __str__(self):
        return f"{self.title} ({self.get_workshop_format_display()})"


class WorkshopInstructor(models.Model):
    name = models.CharField(max_length=255, null=True, blank=True)
    qualifications = models.TextField(null=True, blank=True)
    qualifications_links = models.URLField(max_length=255, null=True, blank=True)
    workshop = models.ForeignKey(
        Workshop, related_name="workshop_instructors", on_delete=models.CASCADE
    )
    profile_picture = models.ImageField(
        upload_to=get_instructor_profile_path, null=True, blank=True
    )

    def __str__(self):
        return self.name


class WorkshopImage(BaseModel):
    workshop = models.ForeignKey(
        Workshop, on_delete=models.CASCADE, related_name="workshop_images"
    )
    title = models.CharField(max_length=255, null=True, blank=True)
    image = models.ImageField(upload_to=get_event_image_path, null=True, blank=True)
    file = models.FileField(upload_to=get_workshop_file_path, null=True, blank=True)

    def __str__(self):
        return self.title if self.title else f"Image {self.id}"
