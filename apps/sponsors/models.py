from __future__ import annotations

import os

from django.conf import settings
from django.db import models

from apps.base.models import BaseModel
from apps.base.models import MasterChoice
from apps.email_template.constants import LANGUAGE_CHOICES
from apps.organizationprofile.constants import OrganizationStatusChoices


def get_sponsor_document_path(instance, filename):
    import uuid

    return os.path.join(
        settings.STORAGE_PATH,
        "platform_sponsor_documents",
        str(uuid.uuid4()),
        filename,
    )


def get_partner_sponsor_logo_path(instance, filename):
    import uuid

    return os.path.join(
        settings.STORAGE_PATH,
        "platform_sponsor_logos",
        str(uuid.uuid4()),
        filename,
    )


class Sponsor(BaseModel):
    _sponsor_type = models.ForeignKey(
        MasterChoice,
        on_delete=models.SET_NULL,
        related_name="sponsors",
        blank=True,
        null=True,
        limit_choices_to={"choice_type__name": "sponsor_type"},
    )
    org_name = models.CharField(max_length=255, verbose_name="Entity Name")
    _org_type = models.ForeignKey(
        MasterChoice,
        on_delete=models.SET_NULL,
        related_name="sponsor_org_types",
        blank=True,
        null=True,
        limit_choices_to={"choice_type__name": "org_type"},
        verbose_name="Entity Type",
    )
    person_name = models.CharField(max_length=255)
    email = models.EmailField()
    country_code = models.CharField(max_length=5, blank=True, null=True)
    phone_number = models.CharField(max_length=20, blank=True, null=True)
    _type_of_support = models.ForeignKey(
        MasterChoice,
        on_delete=models.SET_NULL,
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
    preferred_language = models.CharField(max_length=2, choices=LANGUAGE_CHOICES, default="en")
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
