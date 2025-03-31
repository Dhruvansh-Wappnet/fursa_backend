from __future__ import annotations

import os
import uuid
from io import BytesIO

import qrcode
from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db import models

from apps.authentication.models import CustomUser
from apps.base.models import BaseModel
from apps.base.models import MasterChoice
from apps.volunteerprofile.constants import GenderChoices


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
    )
    nickname = models.CharField(max_length=50, blank=True, null=True)
    # gender = models.CharField(
    #     max_length=10, choices=GenderChoices.choices, blank=True, null=True
    # )
    _gender = models.ForeignKey(
        MasterChoice,
        on_delete=models.CASCADE,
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
    health_concerns = models.TextField(blank=True, null=True)
    is_public = models.BooleanField(default=False)
    is_verified = models.BooleanField(default=False)

    def save(self, *args, **kwargs):
        if not self.qr_code:
            try:
                # Construct the file path for the QR code image
                qr_code_path = get_qr_code_path(self, f"{self.uuid}.png")
                # Generate the QR code as a PIL Image
                img = generate_qr_code(str(self.uuid))
                # Save the image to an in-memory buffer
                buffer = BytesIO()
                img.save(buffer, format="PNG")
                buffer.seek(0)
                # Create a ContentFile from the buffer's content
                file_content = ContentFile(buffer.read())
                # Save the file using Django's default storage (Minio/S3)
                saved_filename = default_storage.save(qr_code_path, file_content)
                self.qr_code = saved_filename
            except Exception as e:
                print(f"Failed to generate QR code for VolunteerProfile {self.uuid}: {e}")
                self.qr_code = None
                # Continue saving the instance without a QR code

        super().save(*args, **kwargs)
