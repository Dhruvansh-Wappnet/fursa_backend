from __future__ import annotations

import os

from django.conf import settings
from django.db import models

from .constants import OrganizationStatusChoices
from apps.authentication.models import CustomUser as User
from apps.base.models import BaseModel
from apps.base.models import MasterChoice


def get_document_path(instance, filename):
    import uuid

    return os.path.join(
        settings.STORAGE_PATH,
        "organizer_documents",
        str(uuid.uuid4()),
        filename,
    )


class OrganizationProfile(BaseModel):
    user = models.OneToOneField(
        User, on_delete=models.CASCADE, related_name="organizer_profile"
    )
    nickname = models.CharField(
        max_length=50, blank=True, null=True, verbose_name="username", db_index=True
    )
    _organizer_type = models.ForeignKey(
        MasterChoice,
        on_delete=models.SET_NULL,
        related_name="organizer_types",
        blank=True,
        null=True,
        limit_choices_to={"choice_type__name": "org_type"},
        verbose_name="Entity Type",
    )
    registration_number = models.CharField(max_length=100, blank=True, null=True)
    license_number = models.CharField(max_length=100, blank=True, null=True)
    company_name = models.CharField(
        max_length=255, blank=True, null=True, verbose_name="Entity Name"
    )
    sector = models.ForeignKey(
        MasterChoice,
        on_delete=models.SET_NULL,
        related_name="organizer_sectors",
        blank=True,
        null=True,
        limit_choices_to={"choice_type__name": "sector"},
    )
    organization_status = models.CharField(
        max_length=20,
        choices=OrganizationStatusChoices.choices,
        default=OrganizationStatusChoices.PENDING,
        verbose_name="Entity Status",
    )
    rejection_reason = models.TextField(blank=True, null=True)
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)

    def __str__(self):
        if self.user:
            full_name = self.user.get_full_name()
            if full_name:
                return f"{full_name}"
            return f"{self.user.username}"
        return f"{self.id}"

    class Meta:
        verbose_name = "Entity Profile"
        verbose_name_plural = "Entity Profiles"


class OrganizationDocument(BaseModel):
    organizer_profile = models.ForeignKey(
        OrganizationProfile, on_delete=models.CASCADE, related_name="documents"
    )
    document = models.FileField(upload_to=get_document_path)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Entity Document"
        verbose_name_plural = "Entity Documents"


class OrganizationStatistics(BaseModel):
    """
    Stores organization statistics by year and optionally by month.

    For annual badge tracking:
    - Year-level records (month=NULL) store the badge earned for that year
    - The badge field serves as permanent history - once earned, it remains
    - Month-level records track monthly progress
    """

    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="organization_statistics"
    )
    year = models.IntegerField()
    # New nullable month field to support month-level statistics (1-12). Null indicates a year-level row.
    month = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        choices=[(i, i) for i in range(1, 13)],
        help_text="Month for month-level statistics (1-12). Null for year-level aggregates.",
    )
    organization_hours = models.FloatField(default=0)
    vol_opportunity_organized = models.IntegerField(default=0)
    learn_opportunity_organized = models.IntegerField(default=0)
    sponsored = models.IntegerField(default=0)
    badge = models.ForeignKey(
        "volunteerprofile.Badge",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="organization_stats",
        help_text="Badge earned for this year (stored in year-level records only)",
    )

    class Meta:
        unique_together = ("user", "year", "month")
        ordering = ["-year", "-organization_hours"]
        verbose_name = "Organization Statistics"
        verbose_name_plural = "Organization Statistics"
        indexes = [
            models.Index(fields=["-year", "-organization_hours"]),
            models.Index(fields=["user", "year", "month"]),
        ]

    def __str__(self):
        return f"{self.user.email} - {self.year} Statistics"
