from __future__ import annotations

import os
from datetime import date
from datetime import datetime

from django.conf import settings
from django.db import models
from django.db.models import Sum

from .constants import AttendanceStatusChoices
from .constants import DeletionStatusChoices
from .constants import LanguageChoices
from .constants import NationalityChoices
from .constants import OpportunityStatusChoices
from apps.authentication.models import CustomUser as User
from apps.authentication.models import Interest
from apps.base.models import BaseModel
from apps.base.models import MasterChoice
from apps.event.models import Event
from apps.organizationprofile.constants import OrganizationStatusChoices
from apps.organizationprofile.models import OrganizationProfile


def get_certificate_path(instance, filename):
    import uuid

    return os.path.join(settings.STORAGE_PATH, "certificates", str(uuid.uuid4()), filename)


def get_opportunity_license_path(instance, filename):
    import uuid

    return os.path.join(settings.STORAGE_PATH, "license_images", str(uuid.uuid4()), filename)


def get_opportunity_image_path(instance, filename):
    import uuid

    return os.path.join(
        settings.STORAGE_PATH, "opportunity_images", str(uuid.uuid4()), filename
    )


def get_opportunity_sponsor_image_path(instance, filename):
    import uuid

    return os.path.join(
        settings.STORAGE_PATH, "opportunity_sponsor_images", str(uuid.uuid4()), filename
    )


class Opportunity(BaseModel):
    approval_status = models.CharField(
        max_length=20,
        choices=OrganizationStatusChoices.choices,
        default=OrganizationStatusChoices.PENDING,
    )
    opportunity_status = models.CharField(
        max_length=20,
        choices=OpportunityStatusChoices.choices,
        default=OpportunityStatusChoices.UPCOMING,
    )
    title_en = models.CharField(max_length=255, null=True, blank=True)
    title_ar = models.CharField(max_length=255, null=True, blank=True)
    description_en = models.TextField(null=True, blank=True)
    description_ar = models.TextField(null=True, blank=True)
    due_date = models.DateTimeField(null=True, blank=True)
    start_date = models.DateField()
    end_date = models.DateField()
    participants_needed = models.PositiveIntegerField(default=0)
    from_age = models.PositiveIntegerField(null=True, blank=True)
    to_age = models.PositiveIntegerField(null=True, blank=True)

    start_time = models.TimeField(null=True, blank=True)
    end_time = models.TimeField(null=True, blank=True)
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)
    link = models.URLField(null=True, blank=True)
    is_calendar = models.BooleanField(default=True)
    primary_language = models.CharField(
        max_length=2, choices=LanguageChoices.choices, default=LanguageChoices.ENGLISH
    )
    rejected_reason = models.TextField(blank=True, null=True)
    location_en = models.CharField(max_length=255, null=True, blank=True)
    location_ar = models.CharField(max_length=255, null=True, blank=True)

    opportunity_nationality = models.CharField(
        choices=NationalityChoices.choices, null=True, blank=True
    )
    deletion_status = models.CharField(
        max_length=20,
        choices=DeletionStatusChoices.choices,
        default=DeletionStatusChoices.NOT_REQUESTED,
    )
    deletion_rejected_reason = models.TextField(null=True, blank=True)
    is_kuwaitis = models.BooleanField(default=False)

    class Meta:
        abstract = True

    def __str__(self):
        return self.title_en or self.title_ar


class VolunteerOpportunity(Opportunity):
    created_by = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="volunteer_opportunities"
    )
    volunteer_hours_per_day = models.FloatField(null=True, blank=True)
    _gender = models.ForeignKey(
        MasterChoice,
        on_delete=models.SET_NULL,
        related_name="volunteer_opportunity_genders",
        blank=True,
        null=True,
        limit_choices_to={"choice_type__name": "opportunity_gender"},
    )
    is_public = models.BooleanField(default=True)
    license_image = models.ImageField(
        upload_to=get_opportunity_license_path, null=True, blank=True
    )
    is_relief = models.BooleanField(default=False)
    is_interview_needed = models.BooleanField(default=False)
    is_urgent = models.BooleanField(default=False)
    is_supports_disabled = models.BooleanField(default=False)
    interests = models.ManyToManyField(
        Interest, related_name="volunteer_opportunities", blank=True
    )
    _interests = models.ManyToManyField(
        MasterChoice,
        blank=True,
        related_name="volunteer_opportunity_interests",
        limit_choices_to={"choice_type__name": "volunteer_opportunity_interest"},
    )
    generated_link = models.URLField(null=True, blank=True)

    class Meta:
        verbose_name = "Volunteer Opportunity"
        verbose_name_plural = "Volunteer Opportunities"

    def __str__(self):
        return f"{self.title_en or self.title_ar} (Volunteer)"


class LearnServeOpportunity(Opportunity):
    created_by = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="learn_serve_opportunities"
    )
    _learning_type = models.ForeignKey(
        MasterChoice,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="learn_serve_opportunities_learning_type",
        limit_choices_to={"choice_type__name": "learning_type"},
    )
    _gender = models.ForeignKey(
        MasterChoice,
        on_delete=models.SET_NULL,
        related_name="learn_serve_opportunity_genders",
        blank=True,
        null=True,
        limit_choices_to={"choice_type__name": "opportunity_gender"},
    )
    # Updating format to reference MasterChoice
    _format = models.ForeignKey(
        MasterChoice,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="learn_serve_opportunities_format",
        limit_choices_to={"choice_type__name": "learn_serve_format"},
    )

    # Updating certificate_type to reference MasterChoice
    _certificate_type = models.ForeignKey(
        MasterChoice,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="learn_serve_opportunities_certificate_type",
        limit_choices_to={"choice_type__name": "learn_serve_certificate_type"},
    )
    interests = models.ManyToManyField(
        Interest, related_name="learn_serve_opportunities", blank=True
    )
    _interests = models.ManyToManyField(
        MasterChoice,
        blank=True,
        related_name="learnserve_opportunity_interests",
        limit_choices_to={"choice_type__name": "learnserve_opportunity_interest"},
    )
    license_image = models.ImageField(
        upload_to=get_opportunity_license_path, null=True, blank=True
    )

    class Meta:
        verbose_name = "LearnShare Opportunity"
        verbose_name_plural = "LearnShare Opportunities"

    def __str__(self):
        return f"{self.title_en or self.title_ar} (Learn & Share)"


class OpportunityImage(BaseModel):
    volunteer_opportunity = models.ForeignKey(
        VolunteerOpportunity,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="opportunity_images",
    )
    learn_serve_opportunity = models.ForeignKey(
        LearnServeOpportunity,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="opportunity_images",
    )
    image = models.ImageField(upload_to=get_opportunity_image_path)
    is_after_completed = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.CheckConstraint(
                check=(
                    models.Q(
                        volunteer_opportunity__isnull=False,
                        learn_serve_opportunity__isnull=True,
                    )
                    | models.Q(
                        volunteer_opportunity__isnull=True,
                        learn_serve_opportunity__isnull=False,
                    )
                ),
                name="one_opportunity_type_only_upload_image",
            )
        ]

    def __str__(self):
        opportunity = self.volunteer_opportunity or self.learn_serve_opportunity
        return f"Image for {opportunity}"


class OpportunitySponsorImage(BaseModel):
    volunteer_opportunity = models.ForeignKey(
        VolunteerOpportunity,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="opportunity_sponsor_images",
    )
    learn_serve_opportunity = models.ForeignKey(
        LearnServeOpportunity,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="opportunity_sponsor_images",
    )
    image = models.ImageField(
        upload_to=get_opportunity_sponsor_image_path, null=True, blank=True
    )
    organization = models.ForeignKey(
        OrganizationProfile, on_delete=models.SET_NULL, null=True, blank=True
    )
    position = models.PositiveIntegerField(null=True, blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                check=(
                    models.Q(
                        volunteer_opportunity__isnull=False,
                        learn_serve_opportunity__isnull=True,
                    )
                    | models.Q(
                        volunteer_opportunity__isnull=True,
                        learn_serve_opportunity__isnull=False,
                    )
                ),
                name="one_opportunity_type_only_sponsor_image",
            )
        ]

    def __str__(self):
        opportunity = self.volunteer_opportunity or self.learn_serve_opportunity
        return f"Sponsor Image for {opportunity}"


class VolunteerOpportunityRegistration(BaseModel):
    opportunity = models.ForeignKey(
        VolunteerOpportunity,
        on_delete=models.CASCADE,
        related_name="registrations",
    )
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="volunteer_opportunity_registrations",
    )
    registration_date = models.DateTimeField(auto_now_add=True)
    status = models.CharField(
        max_length=20,
        choices=OrganizationStatusChoices.choices,
        default=OrganizationStatusChoices.PENDING,
    )

    class Meta:
        unique_together = ("opportunity", "user")

    def __str__(self):
        return f"{self.user} registered for {self.opportunity}"

    def get_total_attendance_hours(self):
        """Calculate the total hours attended for this registration"""
        total_hours = (
            self.attendances.filter(
                attendance_status=AttendanceStatusChoices.COMPLETED, is_deleted=False
            ).aggregate(Sum("total_hours"))["total_hours__sum"]
            or 0
        )

        return round(total_hours, 2)


class VolunteerOpportunityTeam(BaseModel):
    opportunity = models.ForeignKey(
        VolunteerOpportunity,
        on_delete=models.SET_NULL,
        related_name="teams",
        null=True,
        blank=True,
    )
    team_name_en = models.CharField(max_length=255)
    team_name_ar = models.CharField(max_length=255)

    class Meta:
        unique_together = ("opportunity", "team_name_en", "team_name_ar")

    def __str__(self):
        return f"{self.team_name_en} / {self.team_name_ar} ({self.opportunity})"


class VolunteerOpportunityRole(BaseModel):
    opportunity = models.ForeignKey(
        VolunteerOpportunity,
        on_delete=models.SET_NULL,
        related_name="roles",
        null=True,
        blank=True,
    )
    role_name_en = models.CharField(max_length=100)
    role_name_ar = models.CharField(max_length=100)
    instructions_en = models.TextField(null=True, blank=True)
    instructions_ar = models.TextField(null=True, blank=True)
    participants_needed = models.PositiveIntegerField()

    class Meta:
        unique_together = ("opportunity", "role_name_en", "role_name_ar")

    def __str__(self):
        return f"{self.role_name_en} / {self.role_name_ar} ({self.opportunity})"


class VolunteerOpportunityAssignment(BaseModel):
    registration = models.OneToOneField(
        VolunteerOpportunityRegistration,
        on_delete=models.CASCADE,
        related_name="assignments",
    )
    team = models.ForeignKey(
        VolunteerOpportunityTeam,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assignments",
    )
    role = models.ForeignKey(
        VolunteerOpportunityRole,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assignments",
    )

    def __str__(self):
        return f"Assignment for {self.registration.user} in {self.registration.opportunity}"


class LearnServeOpportuntiyTimeSlot(BaseModel):
    opportunity = models.ForeignKey(
        LearnServeOpportunity,
        on_delete=models.SET_NULL,
        related_name="time_slots",
        null=True,
        blank=True,
    )
    date = models.DateField(null=True, blank=True)
    start_time = models.TimeField(null=True, blank=True)
    end_time = models.TimeField(null=True, blank=True)
    participants_needed = models.PositiveIntegerField()

    class Meta:
        unique_together = ("opportunity", "date", "start_time", "end_time")

    def __str__(self):
        return f"{self.opportunity} - {self.date} {self.start_time} - {self.end_time}"


class LearnServeOpportunityRegistration(BaseModel):
    opportunity = models.ForeignKey(
        LearnServeOpportunity,
        on_delete=models.CASCADE,
        related_name="learn_serve_registrations",
    )
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="learn_serve_opportunity_registrations",
    )
    registration_date = models.DateTimeField(auto_now_add=True)
    status = models.CharField(
        max_length=20,
        choices=OrganizationStatusChoices.choices,
        default=OrganizationStatusChoices.PENDING,
    )

    certificate_image = models.ImageField(
        upload_to=get_certificate_path, max_length=255, null=True, blank=True
    )

    is_certified = models.BooleanField(default=False)
    is_attended = models.BooleanField(default=False)

    class Meta:
        unique_together = ("opportunity", "user")

    def __str__(self):
        return f"{self.user} registered for {self.opportunity}"


class LearnServeOpportunityAssignment(BaseModel):
    registration = models.OneToOneField(
        LearnServeOpportunityRegistration,
        on_delete=models.CASCADE,
        related_name="learn_serve_assignments",
    )
    time_slot = models.ForeignKey(
        LearnServeOpportuntiyTimeSlot,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="learn_serve_assignments",
    )

    def __str__(self):
        return f"Assignment for {self.registration.user} in {self.registration.opportunity}"


class OpportunityFeedback(BaseModel):
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="opportunity_feedbacks",
    )
    learn_serve_opportunity = models.ForeignKey(
        LearnServeOpportunity,
        on_delete=models.SET_NULL,
        related_name="opportunity_feedbacks",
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
        return f"Feedback by {self.user} for {self.learn_serve_opportunity}"


class FeedbackLike(BaseModel):
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="opportunity_feedback_likes",
    )
    feedback = models.ForeignKey(
        OpportunityFeedback,
        on_delete=models.CASCADE,
        related_name="opportunity_likes",
    )
    is_liked = models.BooleanField(default=False)

    class Meta:
        # Ensure a user can only like a feedback once
        unique_together = ("user", "feedback")

    def __str__(self):
        return f"Like by {self.user} on feedback {self.feedback.id}"


class VolunteerOpportunityAttendance(BaseModel):
    """
    Model to track volunteer attendance at opportunities via QR code scanning.
    Records entry and exit times for each volunteer at a specific opportunity.
    """

    registration = models.ForeignKey(
        VolunteerOpportunityRegistration,
        on_delete=models.CASCADE,
        related_name="attendances",
    )
    attended_date = models.DateField()
    total_hours = models.FloatField(null=True, blank=True)
    is_attended = models.BooleanField(default=False)

    class Meta:
        verbose_name = "Volunteer Opportunity Attendance"
        verbose_name_plural = "Volunteer Opportunity Attendances"
        ordering = ["-attended_date"]
        constraints = [
            models.UniqueConstraint(
                fields=["registration", "attended_date"], name="unique_attendance_per_day"
            )
        ]

    def __str__(self):
        return (
            f"{self.registration.user.email} - "
            f"{self.registration.opportunity.title_en or self.registration.opportunity.title_ar} - "
            f"{self.attended_date} - Attended: {self.is_attended}"
        )

    def save(self, *args, **kwargs):
        """
        Automatically calculate total_hours for the day
        based on the opportunity's start and end time.
        """
        opportunity = self.registration.opportunity
        if opportunity.start_time and opportunity.end_time:
            start_dt = datetime.combine(date.today(), opportunity.start_time)
            end_dt = datetime.combine(date.today(), opportunity.end_time)
            duration = end_dt - start_dt
            
            hours = duration.total_seconds() / 3600
            # Handle overnight shifts where end_time is before start_time
            if hours < 0:
                hours += 24
                
            self.total_hours = round(hours, 2)
        else:
            self.total_hours = 0

        self.is_attended = True  # Always mark as attended when saving
        super().save(*args, **kwargs)


class ScanPermission(BaseModel):
    """
    Model to manage scan permissions for users to scan QR codes at volunteer opportunities.
    """

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="scan_permissions",
    )
    opportunity = models.ForeignKey(
        VolunteerOpportunity,
        on_delete=models.CASCADE,
        related_name="scan_permissions",
        null=True,
        blank=True,
    )
    event = models.ForeignKey(
        Event,
        on_delete=models.CASCADE,
        related_name="scan_permissions",
        null=True,
        blank=True,
    )
    is_allowed = models.BooleanField(default=False)

    class Meta:
        unique_together = ("user", "opportunity", "event")
        constraints = [
            models.CheckConstraint(
                check=(
                    models.Q(opportunity__isnull=False, event__isnull=True)
                    | models.Q(opportunity__isnull=True, event__isnull=False)
                ),
                name="one_opportunity_or_event_only",
            )
        ]

    def __str__(self):
        return f"{self.user.email} - {'Opportunity: ' + str(self.opportunity) if self.opportunity else 'Event: ' + str(self.event)} - Allowed: {self.is_allowed}"
