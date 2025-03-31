from __future__ import annotations

import os

from django.conf import settings
from django.db import models

from .constants import SponsorSupportChoices as SPONSOR_SUPPORT
from apps.base.models import BaseModel
from apps.base.models import MasterChoice
from apps.organizationprofile.constants import OrganizationStatusChoices
from apps.organizationprofile.constants import OrganizerTypeChoices as ORG_TYPES


def get_sponsor_document_path(instance, filename):
    return os.path.join(
        settings.STORAGE_PATH,
        "platform_sponsor_documents",
        str(instance.partner.id),
        filename,
    )


def get_partner_sponsor_logo_path(instance, filename):
    return os.path.join(
        settings.STORAGE_PATH,
        "platform_sponsor_logos",
        str(instance.id),
        filename,
    )


class SponsorType(BaseModel):
    name = models.CharField(max_length=255, unique=True)

    def __str__(self):
        return self.name


class Sponsor(BaseModel):
    # sponsor_type = models.ForeignKey(
    #     SponsorType, on_delete=models.CASCADE, related_name="partners"
    # )
    _sponsor_type = models.ForeignKey(
        MasterChoice,
        on_delete=models.CASCADE,
        related_name="sponsors",
        blank=True,
        null=True,
        limit_choices_to={"choice_type__name": "sponsor_type"},
    )
    org_name = models.CharField(max_length=255)
    # org_type = models.CharField(
    #     max_length=50, choices=ORG_TYPES.choices, blank=True, null=True
    # )
    _org_type = models.ForeignKey(
        MasterChoice,
        on_delete=models.CASCADE,
        related_name="sponsor_org_types",
        blank=True,
        null=True,
        limit_choices_to={"choice_type__name": "org_type"},
    )
    person_name = models.CharField(max_length=255)
    email = models.EmailField()
    phone_number = models.CharField(max_length=20, blank=True, null=True)
    # type_of_support = models.CharField(
    #     max_length=50, choices=SPONSOR_SUPPORT.choices, blank=True, null=True
    # )
    _type_of_support = models.ForeignKey(
        MasterChoice,
        on_delete=models.CASCADE,
        related_name="sponsor_support_types",
        blank=True,
        null=True,
        limit_choices_to={"choice_type__name": "type_of_support"},
    )
    sponsorship_details = models.TextField(blank=True, null=True)
    why_interested = models.TextField(blank=True, null=True)
    resources_expected = models.TextField(blank=True, null=True)
    sponsor_logo = models.ImageField(
        max_length=255, upload_to=get_partner_sponsor_logo_path, blank=True, null=True
    )
    approval_status = models.CharField(
        max_length=20,
        choices=OrganizationStatusChoices.choices,
        default=OrganizationStatusChoices.PENDING,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.org_name


class SponsorDocument(BaseModel):
    partner = models.ForeignKey(
        Sponsor, on_delete=models.CASCADE, related_name="sponsor_documents"
    )
    document = models.FileField(upload_to=get_sponsor_document_path)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Document for {self.partner.org_name}"
