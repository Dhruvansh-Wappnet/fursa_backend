# apps/volunteerprofile/tasks.py
from __future__ import annotations

import logging
from io import BytesIO

from celery import shared_task
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage

from apps.volunteerprofile.models import generate_qr_code
from apps.volunteerprofile.models import get_qr_code_path
from apps.volunteerprofile.models import VolunteerProfile

logger = logging.getLogger(__name__)


@shared_task
def generate_missing_qr_codes():
    """
    This Celery task runs daily at midnight and checks if any VolunteerProfile
    instances have a NULL qr_code. If found, it generates a QR code for them.
    """
    volunteers = VolunteerProfile.objects.filter(qr_code__isnull=True)

    if not volunteers.exists():
        logger.info("No missing QR codes found.")
        return "No missing QR codes found."

    for volunteer in volunteers:
        try:
            # Generate QR code
            qr_code_path = get_qr_code_path(volunteer, f"{volunteer.uuid}.png")
            img = generate_qr_code(str(volunteer.uuid))

            # Save the image to an in-memory buffer
            buffer = BytesIO()
            img.save(buffer, format="PNG")
            buffer.seek(0)

            # Create a ContentFile from the buffer's content
            file_content = ContentFile(buffer.read())

            # Save the file using Django's default storage
            saved_filename = default_storage.save(qr_code_path, file_content)
            volunteer.qr_code = saved_filename
            volunteer.save()

            logger.info(f"Generated QR code for VolunteerProfile {volunteer.id}")

        except Exception as e:
            volunteer.qr_code = None
            volunteer.save()
            logger.error(
                f"Failed to generate QR code for VolunteerProfile {volunteer.id}: {e}"
            )

    return f"QR codes generated for {volunteers.count()} volunteers."
