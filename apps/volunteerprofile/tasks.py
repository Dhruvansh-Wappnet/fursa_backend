# apps/volunteerprofile/tasks.py
from __future__ import annotations

import logging
from io import BytesIO

from celery import shared_task
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db.models import Sum
from django.utils import timezone

from .models import VolunteerStatistics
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


@shared_task
def update_volunteer_statistics():
    """
    Simple sync:
    - Updates VolunteerProfile.current_year_hours to match VolunteerStatistics for the current year.
    Use this when already handle real-time updates elsewhere.
    """
    logger.info("Starting VolunteerProfile current_year_hours sync")

    current_year = timezone.now().year
    updated_count = 0

    for volunteer in VolunteerProfile.objects.select_related("user").all():
        try:
            current_year_hours = (
                VolunteerStatistics.objects.filter(
                    user=volunteer.user, year=current_year
                ).aggregate(total=Sum("volunteer_hours"))["total"]
                or 0
            )

            if volunteer.current_year_hours != current_year_hours:
                volunteer.current_year_hours = current_year_hours
                volunteer.save(update_fields=["current_year_hours"])
                updated_count += 1

        except Exception as e:
            logger.error(f"Error syncing VolunteerProfile {volunteer.id}: {str(e)}")

    logger.info(
        f"Volunteer current_year_hours sync completed: {updated_count} profiles updated"
    )
    return f"Volunteer current_year_hours sync completed: {updated_count} profiles updated"


@shared_task
def recalculate_badges():
    """Recalculate badges for all volunteer statistics"""
    logger.info("Starting badge recalculation")

    stats = VolunteerStatistics.objects.filter(is_deleted=False)
    logger.info(f"Found {stats.count()} statistics records to process")

    updated_count = 0
    error_count = 0

    for stat in stats:
        try:
            # Skip records with zero hours
            if not stat.volunteer_hours or stat.volunteer_hours <= 0:
                if stat.badge:
                    stat.badge = None
                    stat.save(update_fields=["badge"])
                    updated_count += 1
                continue

            new_badge = stat.calculate_badge()

            # Only update if badge changed
            if new_badge != stat.badge:
                old_badge_name = stat.badge.name if stat.badge else "None"
                new_badge_name = new_badge.name if new_badge else "None"

                stat.badge = new_badge
                stat.save(update_fields=["badge"])
                updated_count += 1

                logger.info(
                    f"Updated badge for user {stat.user_id}, year {stat.year}: {old_badge_name} -> {new_badge_name}"
                )
        except Exception as e:
            error_count += 1
            logger.error(f"Error updating badge for statistic {stat.id}: {str(e)}")

    logger.info(
        f"Badge recalculation completed: {updated_count} updated, {error_count} errors"
    )
    return f"Badge recalculation completed: {updated_count} updated, {error_count} errors"
