from __future__ import annotations

import os

from django.conf import settings
from django.db import models

from apps.authentication.models import CustomUser
from apps.authentication.models import Interest
from apps.base.models import BaseModel
from apps.base.models import MasterChoice
from apps.organizationprofile.constants import OrganizationStatusChoices
from apps.organizationprofile.models import OrganizationProfile


def get_event_image_path(instance, filename):
    return os.path.join(settings.STORAGE_PATH, "event_images", str(instance.id), filename)


def get_event_sponsor_image_path(instance, filename):
    return os.path.join(
        settings.STORAGE_PATH, "event_sponsor_images", str(instance.id), filename
    )


def get_event_license_image_path(instance, filename):
    return os.path.join(
        settings.STORAGE_PATH, "event_license_images", str(instance.id), filename
    )


class Event(BaseModel):
    # Titles in both languages
    title_en = models.CharField(max_length=255, null=True, blank=True)
    title_ar = models.CharField(max_length=255, null=True, blank=True)

    # Event type
    event_type = models.ForeignKey(
        MasterChoice,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="event_types",
        limit_choices_to={"choice_type__name": "event_type"},
    )

    # Dates and Times
    due_date = models.DateTimeField(null=True, blank=True)
    start_date = models.DateField()
    end_date = models.DateField()
    start_time = models.TimeField(null=True, blank=True)
    end_time = models.TimeField(null=True, blank=True)

    # Registration
    registration_required = models.BooleanField(default=False)
    participants_needed = models.PositiveIntegerField(default=0)
    paid_registration = models.BooleanField(default=False)
    registration_fee = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True
    )

    # Location
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)

    # Descriptions
    description_en = models.TextField(null=True, blank=True)
    description_ar = models.TextField(null=True, blank=True)

    interests = models.ManyToManyField(Interest, related_name="events", blank=True)

    # Created by
    created_by = models.ForeignKey(
        OrganizationProfile, on_delete=models.CASCADE, related_name="events"
    )

    # Images
    license_image = models.ImageField(
        upload_to=get_event_license_image_path, null=True, blank=True
    )

    def __str__(self):
        return f"{self.title_en or self.title_ar} (Event)"


class EventImage(BaseModel):
    event = models.ForeignKey(
        Event, on_delete=models.CASCADE, null=True, blank=True, related_name="event_images"
    )
    image = models.ImageField(upload_to=get_event_image_path)

    def __str__(self):
        return f"Image for {self.event}"


class EventSponsorImage(BaseModel):
    event = models.ForeignKey(
        Event, on_delete=models.CASCADE, related_name="event_sponsor_images"
    )
    image = models.ImageField(upload_to=get_event_sponsor_image_path)
    organization = models.ForeignKey(
        OrganizationProfile, on_delete=models.SET_NULL, null=True, blank=True
    )
    position = models.PositiveIntegerField(null=True, blank=True)

    def __str__(self):
        return f"Sponsor Image for {self.event}"


class EventRegistration(BaseModel):
    """Registration model for event participants"""

    event = models.ForeignKey(
        Event,
        on_delete=models.CASCADE,
        related_name="registrations",
    )
    user = models.ForeignKey(
        CustomUser,
        on_delete=models.CASCADE,
        related_name="event_registrations",
    )
    registration_date = models.DateTimeField(auto_now_add=True)
    status = models.CharField(
        max_length=20,
        choices=OrganizationStatusChoices.choices,
        default=OrganizationStatusChoices.PENDING,
    )
    is_attended = models.BooleanField(default=False)
    payment_status = models.ForeignKey(
        MasterChoice,
        on_delete=models.SET_NULL,
        related_name="event_registrations_payment_status",
        blank=True,
        null=True,
        limit_choices_to={"choice_type__name": "payment_status"},
    )

    class Meta:
        unique_together = ("event", "user")

    def __str__(self):
        return f"{self.user} registered for {self.event}"
