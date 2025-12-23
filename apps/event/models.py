from __future__ import annotations

import os
from datetime import date
from datetime import datetime

from django.conf import settings
from django.db import models

from .constants import DeletionStatusChoices
from .constants import PaymentStatusChoices
from apps.authentication.models import CustomUser as User
from apps.authentication.models import Interest
from apps.base.models import BaseModel
from apps.base.models import MasterChoice
from apps.opportunity.constants import LanguageChoices
from apps.opportunity.constants import OpportunityStatusChoices
from apps.organizationprofile.constants import OrganizationStatusChoices
from apps.organizationprofile.models import OrganizationProfile


def get_event_image_path(instance, filename):
    import uuid

    return os.path.join(settings.STORAGE_PATH, "event_images", str(uuid.uuid4()), filename)


def get_event_sponsor_image_path(instance, filename):
    import uuid

    return os.path.join(
        settings.STORAGE_PATH, "event_sponsor_images", str(uuid.uuid4()), filename
    )


def get_event_license_image_path(instance, filename):
    import uuid

    return os.path.join(
        settings.STORAGE_PATH, "event_license_images", str(uuid.uuid4()), filename
    )


class Event(BaseModel):
    # Approval fields
    approval_status = models.CharField(
        max_length=20,
        choices=OrganizationStatusChoices.choices,
        default=OrganizationStatusChoices.PENDING,
    )
    rejected_reason = models.TextField(null=True, blank=True)

    # Deletion fields
    deletion_status = models.CharField(
        max_length=20,
        choices=DeletionStatusChoices.choices,
        default=DeletionStatusChoices.NOT_REQUESTED,
    )
    deletion_rejected_reason = models.TextField(null=True, blank=True)

    # Status field to track event lifecycle
    event_status = models.CharField(
        max_length=20,
        choices=OpportunityStatusChoices.choices,
        default=OpportunityStatusChoices.UPCOMING,
    )

    from_age = models.PositiveIntegerField(null=True, blank=True)
    to_age = models.PositiveIntegerField(null=True, blank=True)
    gender = models.ForeignKey(
        MasterChoice,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="event_genders",
        limit_choices_to={"choice_type__name": "opportunity_gender"},
    )

    # attendance_type
    attendance_type = models.ForeignKey(
        MasterChoice,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="event_attendance_types",
        limit_choices_to={"choice_type__name": "event_attendance_type"},
    )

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
    location_en = models.CharField(max_length=255, null=True, blank=True)
    location_ar = models.CharField(max_length=255, null=True, blank=True)

    # Descriptions
    description_en = models.TextField(null=True, blank=True)
    description_ar = models.TextField(null=True, blank=True)

    interests = models.ManyToManyField(Interest, related_name="events", blank=True)

    _interests = models.ManyToManyField(
        MasterChoice,
        blank=True,
        related_name="event_interests",
        limit_choices_to={"choice_type__name": "event_interest"},
    )

    participation_type = models.ForeignKey(
        MasterChoice,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="event_participation_types",
        limit_choices_to={"choice_type__name": "event_participation_type"},
    )

    registration_link = models.URLField(null=True, blank=True)

    # Created by
    created_by = models.ForeignKey(
        OrganizationProfile, on_delete=models.CASCADE, related_name="events"
    )

    # Images
    license_image = models.ImageField(
        upload_to=get_event_license_image_path, null=True, blank=True
    )

    view_count = models.PositiveIntegerField(default=0)

    primary_language = models.CharField(
        max_length=2, choices=LanguageChoices.choices, default=LanguageChoices.ENGLISH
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
    image = models.ImageField(upload_to=get_event_sponsor_image_path, null=True, blank=True)
    organization = models.ForeignKey(
        OrganizationProfile, on_delete=models.SET_NULL, null=True, blank=True
    )
    position = models.PositiveIntegerField(null=True, blank=True)

    def __str__(self):
        return f"Sponsor Image for {self.event}"


class EventTimeSlot(BaseModel):
    event = models.ForeignKey(
        Event,
        on_delete=models.SET_NULL,
        related_name="event_time_slots",
        null=True,
        blank=True,
    )
    date = models.DateField(null=True, blank=True)
    start_time = models.TimeField(null=True, blank=True)
    end_time = models.TimeField(null=True, blank=True)
    participants_needed = models.PositiveIntegerField()

    class Meta:
        unique_together = ("event", "date", "start_time", "end_time")

    def __str__(self):
        return f"{self.event} - {self.date} {self.start_time} - {self.end_time}"


class EventRegistration(BaseModel):
    """Registration model for event participants"""

    event = models.ForeignKey(
        Event,
        on_delete=models.CASCADE,
        related_name="event_registrations",
    )
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="event_registrations",
    )
    time_slot = models.ForeignKey(
        EventTimeSlot,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="registrations",
    )

    registration_date = models.DateTimeField(auto_now_add=True)
    registration_status = models.CharField(
        max_length=20,
        choices=OrganizationStatusChoices.choices,
        default=OrganizationStatusChoices.PENDING,
    )
    is_attended = models.BooleanField(default=False)
    payment_status = models.CharField(
        max_length=20,
        choices=PaymentStatusChoices.choices,
        default=PaymentStatusChoices.PENDING,
    )

    class Meta:
        unique_together = ("event", "user")

    def __str__(self):
        return f"{self.user} registered for {self.event}"


class EventFeedback(BaseModel):
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="event_feedbacks",
    )
    event = models.ForeignKey(
        Event,
        on_delete=models.SET_NULL,
        related_name="event_feedbacks",
        null=True,
        blank=True,
    )
    rating = models.PositiveIntegerField()
    comment_en = models.TextField(null=True, blank=True)
    comment_ar = models.TextField(null=True, blank=True)
    primary_language = models.CharField(
        max_length=2, choices=LanguageChoices.choices, default=LanguageChoices.ENGLISH
    )

    def __str__(self):
        return f"Feedback by {self.user} for {self.event}"


class EventFeedbackLike(BaseModel):
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="event_feedback_likes",
    )
    feedback = models.ForeignKey(
        EventFeedback,
        on_delete=models.CASCADE,
        related_name="event_likes",
    )
    is_liked = models.BooleanField(default=False)

    class Meta:
        # Ensure a user can only like a feedback once
        unique_together = ("user", "feedback")

    def __str__(self):
        return f"Like by {self.user} on feedback {self.feedback.id}"


class EventOpportunityAttendance(BaseModel):
    """
    Model to track volunteer attendance at events via QR code scanning.
    Each volunteer can have only one attendance record per day per event registration.
    """

    registration = models.ForeignKey(
        EventRegistration,
        on_delete=models.CASCADE,
        related_name="event_attendances",
    )
    attended_date = models.DateField()
    total_hours = models.FloatField(null=True, blank=True)
    is_attended = models.BooleanField(default=False)

    class Meta:
        verbose_name = "Event Opportunity Attendance"
        verbose_name_plural = "Event Opportunity Attendances"
        ordering = ["-attended_date"]
        constraints = [
            models.UniqueConstraint(
                fields=["registration", "attended_date"],
                name="unique_event_attendance_per_day",
            )
        ]

    def __str__(self):
        return (
            f"{self.registration.user.email} - "
            f"{self.registration.event.title_en or self.registration.event.title_ar} - "
            f"{self.attended_date} - Attended: {self.is_attended}"
        )

    def save(self, *args, **kwargs):
        """
        Automatically calculate total_hours for the day
        based on the event's start and end time.
        """
        event = self.registration.event
        if event.start_time and event.end_time:
            start_dt = datetime.combine(date.today(), event.start_time)
            end_dt = datetime.combine(date.today(), event.end_time)
            duration = end_dt - start_dt
            self.total_hours = round(duration.total_seconds() / 3600, 2)
        else:
            self.total_hours = 0

        self.is_attended = True  # Always mark as attended when saving
        super().save(*args, **kwargs)
