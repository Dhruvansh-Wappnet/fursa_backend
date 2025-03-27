from __future__ import annotations

import os

from django.conf import settings
from django.db import models

from .constants import LanguageChoices
from .constants import OpportunityStatusChoices
from apps.authentication.models import CustomUser as User
from apps.authentication.models import Interest
from apps.base.models import BaseModel
from apps.organizationprofile.constants import OrganizationStatusChoices
from apps.organizationprofile.models import OrganizationProfile
from apps.volunteerprofile.constants import GenderChoices


def get_opportunity_license_path(instance, filename):
    return os.path.join(settings.STORAGE_PATH, "license_images", str(instance.id), filename)


def get_opportunity_image_path(instance, filename):
    return os.path.join(
        settings.STORAGE_PATH, "opportunity_images", str(instance.id), filename
    )


def get_opportunity_sponsor_image_path(instance, filename):
    return os.path.join(
        settings.STORAGE_PATH, "opportunity_sponsor_images", str(instance.id), filename
    )


class OpportunityType(BaseModel):
    name_en = models.CharField(max_length=100, unique=True)
    name_ar = models.CharField(max_length=100, unique=True)

    def __str__(self):
        return f"{self.name_en} / {self.name_ar}"


# Updated CertificateType Model
class CertificateType(BaseModel):
    name_en = models.CharField(max_length=20, unique=True)
    name_ar = models.CharField(max_length=20, unique=True)

    def __str__(self):
        return f"{self.name_en} / {self.name_ar}"


class Format(models.Model):
    name_en = models.CharField(max_length=50, unique=True)
    name_ar = models.CharField(max_length=50, unique=True)

    def __str__(self):
        return self.name_en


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
    age = models.PositiveIntegerField(null=True, blank=True)
    start_time = models.TimeField(null=True, blank=True)
    end_time = models.TimeField(null=True, blank=True)
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)
    link = models.URLField(null=True, blank=True)
    is_calendar = models.BooleanField(default=False)
    primary_language = models.CharField(
        max_length=2, choices=LanguageChoices.choices, default=LanguageChoices.ENGLISH
    )

    class Meta:
        abstract = True

    def __str__(self):
        return f"{self.title_en or self.title_ar} (Opportunity)"


class VolunteerOpportunity(Opportunity):
    created_by = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="volunteer_opportunities"
    )
    volunteer_hours_per_day = models.FloatField(null=True, blank=True)
    gender = models.CharField(
        max_length=10, choices=GenderChoices.choices, blank=True, null=True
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
    generated_link = models.URLField(null=True, blank=True)

    def __str__(self):
        return f"{self.title_en or self.title_ar} (Volunteer)"


class LearnServeOpportunity(Opportunity):
    created_by = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="learn_serve_opportunities"
    )
    learning_type = models.ForeignKey(
        OpportunityType,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="learn_serve_opportunities",
    )
    format = models.ForeignKey(
        Format,
        on_delete=models.PROTECT,
        related_name="learn_serve_opportunities",
    )
    certificate_type = models.ForeignKey(
        CertificateType,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="learn_serve_opportunities",
    )
    interests = models.ManyToManyField(
        Interest, related_name="learn_serve_opportunities", blank=True
    )

    def __str__(self):
        return f"{self.title_en or self.title_ar} (Learn & Serve)"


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
    image = models.ImageField(upload_to=get_opportunity_sponsor_image_path)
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
