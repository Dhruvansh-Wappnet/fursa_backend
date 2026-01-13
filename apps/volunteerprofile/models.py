from __future__ import annotations

import os
import uuid
from io import BytesIO

import qrcode
from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db import models
from django.db.models import Sum
from django.utils import timezone

from apps.authentication.models import CustomUser
from apps.base.models import BaseModel
from apps.base.models import MasterChoice
from apps.volunteerprofile.constants import VolunteerHealthStatusChoices


def get_qr_code_path(instance, filename):
    return os.path.join(
        settings.STORAGE_PATH, "volunteer_qr_codes", str(instance.uuid), filename
    )


def generate_qr_code(data):
    """
    Generate a QR code image and return a PIL Image object.
    """
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_L,
        box_size=10,
        border=1,
    )
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill="black", back_color="white")
    return img


class Badge(BaseModel):
    name = models.CharField(max_length=50, unique=True)
    description = models.TextField()
    min_hours = models.FloatField()
    max_hours = models.FloatField(null=True, blank=True)  # Optional, for badge ranges
    priority = models.IntegerField(default=0)  # Higher priority badges will be assigned first

    class Meta:
        ordering = ["-priority", "-min_hours"]
        verbose_name = "Badge"
        verbose_name_plural = "Badges"

    def __str__(self):
        return self.name


class VolunteerProfile(BaseModel):
    user = models.OneToOneField(
        CustomUser, on_delete=models.CASCADE, related_name="volunteer_profile"
    )
    organization = models.ForeignKey(
        "organizationprofile.OrganizationProfile",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="volunteers",
        verbose_name="Entity",
    )
    nickname = models.CharField(
        max_length=50, blank=True, null=True, verbose_name="username", db_index=True
    )
    _gender = models.ForeignKey(
        MasterChoice,
        on_delete=models.SET_NULL,
        related_name="volunteer_genders",
        blank=True,
        null=True,
        limit_choices_to={"choice_type__name": "gender"},
    )
    uuid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    qr_code = models.ImageField(
        max_length=255, upload_to=get_qr_code_path, blank=True, null=True
    )
    occupation = models.CharField(max_length=100, blank=True, null=True)
    experience = models.TextField(blank=True, null=True)
    health_concerns = models.CharField(
        choices=VolunteerHealthStatusChoices.choices, blank=True, null=True
    )
    is_public = models.BooleanField(default=False)
    is_verified = models.BooleanField(default=False)

    # Statistics fields
    total_volunteer_hours = models.FloatField(default=0)
    total_opportunities = models.IntegerField(default=0)
    total_certificates = models.IntegerField(default=0)
    opportunities_organized = models.IntegerField(default=0)
    current_rank = models.IntegerField(null=True, blank=True)
    current_year_hours = models.FloatField(default=0)
    current_badge = models.ForeignKey(
        Badge, on_delete=models.SET_NULL, null=True, blank=True, related_name="volunteers"
    )

    class Meta:
        verbose_name = "Volunteer Profile"
        verbose_name_plural = "Volunteer Profiles"
        indexes = [
            models.Index(fields=["-total_volunteer_hours"]),
            models.Index(fields=["-current_year_hours"]),
            models.Index(fields=["-total_opportunities"]),
        ]

    def calculate_badge(self):
        """Calculate badge based primarily on hours"""
        if not self.current_year_hours:
            return None

        # Get eligible badge based on hours and priority
        eligible_badge = (
            Badge.objects.filter(min_hours__lte=self.current_year_hours)
            .filter(
                models.Q(max_hours__isnull=True)
                | models.Q(max_hours__gte=self.current_year_hours)
            )
            .order_by("-priority", "-min_hours")
            .first()
        )

        return eligible_badge

    def save(self, *args, **kwargs):
        if not self.qr_code:
            try:
                qr_code_path = get_qr_code_path(self, f"{self.uuid}.png")

                # Generate full verification URL instead of just UUID
                verification_url = f"{settings.FRONTEND_HOST}/verify-report/{self.uuid}"
                img = generate_qr_code(verification_url)

                buffer = BytesIO()
                img.save(buffer, format="PNG")
                buffer.seek(0)
                file_content = ContentFile(buffer.read())
                saved_filename = default_storage.save(qr_code_path, file_content)
                self.qr_code = saved_filename

            except Exception as e:
                print(f"Failed to generate QR code for VolunteerProfile {self.uuid}: {e}")
                self.qr_code = None

        # self.current_badge = self.calculate_badge()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.user.email}'s Volunteer Profile"

    @property
    def current_year_statistics(self):
        current_year = timezone.now().year
        return self.yearly_statistics.filter(year=current_year).first()

    @property
    def all_time_statistics(self):
        stats = self.yearly_statistics.aggregate(
            total_hours=Sum("volunteer_hours"),
            total_opportunities=Sum("opportunities_participated"),
            total_organized=Sum("opportunities_organized"),
            total_certificates=Sum("certificates_earned"),
        )
        return {
            "total_hours": stats["total_hours"] or 0,
            "total_opportunities": stats["total_opportunities"] or 0,
            "total_organized": stats["total_organized"] or 0,
            "total_certificates": stats["total_certificates"] or 0,
        }


class VolunteerStatistics(BaseModel):
    """
    Stores volunteer statistics by year and optionally by month.

    For annual badge tracking:
    - Year-level records (month=NULL) store the badge earned for that year
    - The badge field serves as permanent history - once earned, it remains
    - Month-level records track monthly progress
    """

    user = models.ForeignKey(
        CustomUser, on_delete=models.CASCADE, related_name="volunteer_statistics"
    )
    year = models.IntegerField()
    # New nullable month field to support month-level statistics (1-12). Null indicates a year-level row.
    month = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        choices=[(i, i) for i in range(1, 13)],
        help_text="Month for month-level statistics (1-12). Null for year-level aggregates.",
    )
    volunteer_hours = models.FloatField(default=0)
    opportunities_participated = models.IntegerField(default=0)
    opportunities_organized = models.IntegerField(default=0)
    certificates_earned = models.IntegerField(default=0)
    rank = models.IntegerField(null=True, blank=True)
    badge = models.ForeignKey(
        Badge, on_delete=models.SET_NULL, null=True, blank=True, related_name="volunteer_stats"
    )

    class Meta:
        # Allow both year-level rows (month=NULL) and month-level rows.
        unique_together = ("user", "year", "month")
        ordering = ["-year", "-volunteer_hours"]
        verbose_name = "Volunteer Statistics"
        verbose_name_plural = "Volunteer Statistics"
        indexes = [
            models.Index(fields=["-year", "-volunteer_hours"]),
            models.Index(fields=["user", "year", "month"]),
        ]

    def calculate_badge(self):
        """Calculate badge based on hours"""
        if not self.volunteer_hours:
            return None

        return (
            Badge.objects.filter(min_hours__lte=self.volunteer_hours)
            .filter(
                models.Q(max_hours__isnull=True)
                | models.Q(max_hours__gte=self.volunteer_hours)
            )
            .order_by("-priority", "-min_hours")
            .first()
        )

    def save(self, *args, **kwargs):
        # Badge assignment is now handled by the assign_badges_to_users Celery task
        # Do NOT auto-calculate badge here as it would overwrite manually-set badges
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.user.email} - {self.year} Statistics"

    @property
    def badge_details(self):
        if not self.badge:
            return None
        return {
            "name": self.badge.name,
            "description": self.badge.description,
            "icon": self.badge.icon,
            "color": self.badge.color,
        }

    @property
    def user_details(self):
        """Get user details including profile info if exists"""
        user = self.user
        profile = getattr(user, "volunteer_profile", None) or getattr(
            user, "organizer_profile", None
        )

        return {
            "id": user.id,
            "email": user.email,
            "name": user.get_full_name() or user.email,
            "user_type": user.user_type,
            "profile_pic": profile.profile_pic.url
            if profile and profile.profile_pic
            else None,
            "nickname": getattr(profile, "nickname", None),
        }
