# apps/volunteerprofile/tasks.py
from __future__ import annotations

import logging
from datetime import date
from datetime import datetime
from datetime import timedelta
from io import BytesIO

from celery import shared_task
from celery.utils.log import get_task_logger
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db.models import Count
from django.db.models import Q
from django.db.models import Sum
from django.utils import timezone

from .models import VolunteerStatistics
from apps.authentication.models import CustomUser
from apps.base.models import MasterChoice
from apps.opportunity.models import LearnServeOpportunity
from apps.opportunity.models import OpportunitySponsorImage
from apps.opportunity.models import VolunteerOpportunity
from apps.opportunity.models import VolunteerOpportunityAttendance
from apps.organizationprofile.models import OrganizationProfile
from apps.organizationprofile.models import OrganizationStatistics
from apps.volunteerprofile.models import Badge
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


from apps.base.sync_service import SyncService


@shared_task
def sync_user_task(user_id):
    """
    Lightweight task to sync statistics and badges for a specific user.
    """
    user = CustomUser.objects.filter(id=user_id).first()
    if not user:
        return f"User {user_id} not found"

    if user.user_type == "volunteer":
        SyncService.sync_volunteer(user_id)
    elif user.user_type in ["organization", "volunteer_team"]:
        SyncService.sync_organization(user_id)

    return f"Synced user {user_id}"


@shared_task
def update_all_statistics():
    """
    Unified task that updates all volunteer and organization statistics.
    Now refactored to use SyncService.
    """
    logger.info("Starting unified statistics sync")

    # Update all volunteers
    volunteers = VolunteerProfile.objects.values_list("user_id", flat=True)
    for v_id in volunteers:
        SyncService.sync_volunteer(v_id)

    # Update all organizations
    orgs = OrganizationProfile.objects.values_list("user_id", flat=True)
    for o_id in orgs:
        SyncService.sync_organization(o_id)

    return "Unified statistics sync completed using SyncService"


@shared_task
def assign_badges_to_users():
    """
    Annual badge assignment task.
    Now refactored to use SyncService.
    """
    logger.info("Starting annual badge assignment task...")

    # Update all volunteers
    volunteers = VolunteerProfile.objects.values_list("user_id", flat=True)
    for v_id in volunteers:
        SyncService.sync_volunteer(v_id)

    # Update all organizations
    orgs = OrganizationProfile.objects.values_list("user_id", flat=True)
    for o_id in orgs:
        SyncService.sync_organization(o_id)

    return "Badge assignment completed using SyncService"


@shared_task
def recalculate_badges():
    """
    Utility task to recalculate all stats and badges for all users.
    """
    logger.info("Starting badge recalculation sweep")

    return update_all_statistics()
