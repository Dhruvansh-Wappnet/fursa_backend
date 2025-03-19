from __future__ import annotations

import os

from django.conf import settings
from django.db import models

from .constants import OrganizationStatusChoices
from .constants import OrganizerTypeChoices
from .constants import RegistrationTypeChoices
from apps.authentication.models import CustomUser as User
from apps.base.models import BaseModel


# def get_document_path(instance, filename):
#     return os.path.join(
#         settings.STORAGE_PATH,
#         "organizer_documents",
#         str(instance.organizer_profile.id),
#         filename,
#     )

def get_document_path(instance, filename):
    storage_path = settings.STORAGES["default"]["OPTIONS"].get("location", "")
    return f"{storage_path}/organizer_documents/{instance.organizer_profile.id}/{filename}"



class OrganizationProfile(BaseModel):
    user = models.OneToOneField(
        User, on_delete=models.CASCADE, related_name="organizer_profile"
    )
    organizer_type = models.CharField(
        max_length=50, choices=OrganizerTypeChoices.choices, blank=True, null=True
    )
    registration_type = models.CharField(
        max_length=50, choices=RegistrationTypeChoices.choices, blank=True, null=True
    )
    registration_number = models.CharField(max_length=100, blank=True, null=True)
    license_number = models.CharField(max_length=100, blank=True, null=True)
    company_name = models.CharField(max_length=255, blank=True, null=True)
    field = models.CharField(max_length=255, blank=True, null=True)
    organization_status = models.CharField(
        max_length=20,
        choices=OrganizationStatusChoices.choices,
        default=OrganizationStatusChoices.PENDING,
    )
    rejection_reason = models.TextField(blank=True, null=True)


class OrganizationDocument(BaseModel):
    organizer_profile = models.ForeignKey(
        OrganizationProfile, on_delete=models.CASCADE, related_name="documents"
    )
    document = models.FileField(upload_to=get_document_path)
    uploaded_at = models.DateTimeField(auto_now_add=True)
