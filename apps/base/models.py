from __future__ import annotations

import os
import uuid
from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone
from rest_framework.authtoken.models import Token

from apps.base.constants import VerificationType as vt


class BaseModel(models.Model):
    class Meta:
        abstract = True

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    is_deleted = models.BooleanField(default=False)
    deleted_at = models.DateTimeField(blank=True, null=True)

    # def delete(self, *args, **kwargs):
    #     hard_delete = kwargs.pop("hard_delete")
    #     if hard_delete:
    #         return super().delete(*args, **kwargs)

    #     self.is_deleted = True
    #     self.deleted_at = now().today()
    #     return self.save()


class VerificationModel(models.Model):
    class Meta:
        abstract = True

    user = models.ForeignKey("authentication.CustomUser", on_delete=models.CASCADE)
    verification_type = models.CharField(
        choices=vt.choices, default=vt.ACCOUNT_ACTIVATION, max_length=20
    )
    created_at = models.DateTimeField(auto_now_add=True)
    is_used = models.BooleanField(default=False)

    def is_expired(self):
        """
        Checks if the token or OTP is expired by comparing the current time with the expiry time.

        Returns:
            bool: True if the token or OTP has expired, False otherwise.
        """

        expiry_time = self.created_at + timedelta(minutes=settings.OTP_OR_LINK_EXPIRY_TIME)
        return timezone.now() > expiry_time


class ChoiceType(BaseModel):
    name = models.CharField(max_length=50, unique=True)

    def __str__(self):
        return self.name


class MasterChoice(BaseModel):
    choice_type = models.ForeignKey(
        ChoiceType, on_delete=models.CASCADE, related_name="choices"
    )
    related_tags = models.ManyToManyField(
        "self",
        blank=True,
        help_text="Map user interests to opportunity tags (Volunteer, Learn & Share, Events)",
    )
    value_en = models.CharField(max_length=100)
    value_ar = models.CharField(max_length=100)

    def __str__(self):
        return f"{self.value_en}"

    class Meta:
        verbose_name = "Tag"
        verbose_name_plural = "Tags"


def get_banner_image_path(instance, filename):
    """
    Generate a unique path for storing banner images.
    """
    return os.path.join(
        settings.STORAGE_PATH,
        "banner_images",
        str(uuid.uuid4()),
        filename,
    )


class BannerImage(BaseModel):
    """
    Model to store banner images.
    """

    image = models.ImageField(upload_to=get_banner_image_path)
    name = models.CharField(max_length=255, blank=True, null=True)
    banner_url = models.URLField(
        max_length=500,
        blank=True,
        null=True,
        help_text="Optional URL to redirect when banner is clicked.",
    )

    def __str__(self):
        return f"Banner Image {self.id}"


class Config(BaseModel):
    """
    Model to store configuration settings.
    """

    class Meta:
        verbose_name = "General Settings"
        verbose_name_plural = "General Settings"

    TIME_UNIT_CHOICES = [
        ("days", "Days"),
        ("weeks", "Weeks"),
        ("months", "Months"),
        ("years", "Years"),
    ]

    # New choices for statistics listing period unit (DEPRECATED - use cycle_type instead)
    UNIT_CHOICES = [("month", "Month"), ("year", "Year")]

    # Fixed calendar cycle type choices
    CYCLE_TYPE_CHOICES = [
        ("monthly", "Monthly (1st to last day of month)"),
        ("quarterly", "Quarterly (Q1-Q4)"),
        ("semi_annual", "Semi-Annual (Jan-Jun / Jul-Dec)"),
        ("annual", "Annual (Jan 1 - Dec 31)"),
    ]

    # Cycle scope choices
    CYCLE_SCOPE_CHOICES = [
        ("current", "Current Cycle"),
        ("previous", "Previous Cycle"),
        ("custom", "Custom Cycle"),
    ]

    # Achievement Cycle Configuration
    cycle_type = models.CharField(
        max_length=20,
        choices=CYCLE_TYPE_CHOICES,
        default="monthly",
        verbose_name="Cycle Type",
        help_text="Type of fixed calendar cycle for achievement rankings.",
    )

    cycle_scope = models.CharField(
        max_length=10,
        choices=CYCLE_SCOPE_CHOICES,
        default="current",
        verbose_name="Cycle Scope",
        help_text="Whether to show current, previous, or a custom cycle.",
    )

    cycle_year = models.PositiveIntegerField(
        null=True,
        blank=True,
        verbose_name="Cycle Year",
        help_text="Year for custom cycle (only used when scope is 'custom'). Defaults to current year.",
    )

    cycle_index = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        verbose_name="Cycle Index",
        help_text="Cycle index: Monthly (1-12), Quarterly (1-4), Semi-Annual (1-2), Annual (1). Defaults to current cycle.",
    )

    # DEPRECATED: Configurable unit for TopVolunteersView (kept for backward compatibility)
    unit = models.CharField(
        max_length=10,
        choices=UNIT_CHOICES,
        default="month",
        verbose_name="Achievement's section unit (Deprecated)",
        help_text="[DEPRECATED] Use cycle_type instead. Unit of time for top-listings (month or year).",
    )

    # DEPRECATED: Configurable duration to look back from today (kept for backward compatibility)
    duration = models.PositiveIntegerField(
        default=1,
        verbose_name="Achievement's section duration (Deprecated)",
        help_text="[DEPRECATED] Use cycle_type instead. Number of units to look back for top-listings.",
    )

    number_of_opportunities = models.PositiveIntegerField(
        default=5,
        help_text="Minimum number of opportunities a volunteer must apply to in order to avoid getting banned.",
    )

    time_duration = models.PositiveIntegerField(
        default=7,
        help_text="Duration after which a banned volunteer is automatically unbanned.",
    )

    time_unit = models.CharField(
        max_length=10,
        choices=TIME_UNIT_CHOICES,
        default="days",
        help_text="Unit of time for the unban duration (e.g., days, weeks, months, years).",
    )
    manual_attendance_threshold = models.PositiveIntegerField(
        default=100,
        help_text=(
            "Minimum number of participants required to allow manual attendance. "
            "If not set, manual attendance will be disabled."
        ),
    )

    def __str__(self):
        return "Site Settings"


class ExpiringToken(Token):
    expires_at = models.DateTimeField(null=True, blank=True)

    def is_expired(self):
        return self.expires_at and timezone.now() > self.expires_at


class UserRoleLicenseRequirement(BaseModel):
    """
    Model to manage license image requirements for different user roles when creating opportunities.

    This model handles three main user role types:
    1. Volunteer - For users with 'Volunteer' user type
    2. Organization - For users with 'Organization' user type (Public/Private organizations)
    3. Volunteer Team - For users with 'Organization' user type but organization type is 'Volunteer Team'
    """

    # User role type choices
    USER_ROLE_CHOICES = [
        ("volunteer", "Volunteer"),
        ("organization", "Organization"),
        ("volunteer_team", "Volunteer Team"),
    ]

    user_role = models.CharField(
        max_length=20,
        choices=USER_ROLE_CHOICES,
        unique=True,
        help_text="The user role type for which this license requirement applies.",
    )

    license_required = models.BooleanField(
        default=False,
        help_text="If true, users with this role must provide a license image when creating opportunities.",
    )

    class Meta:
        verbose_name = "License Requirement"
        verbose_name_plural = "License Requirements"

    def __str__(self):
        return f"{self.get_user_role_display()} - License Required: {self.license_required}"
