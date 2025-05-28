# apps/volunteerprofile/tasks.py
from __future__ import annotations

import logging
from io import BytesIO

from celery import shared_task
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.utils import timezone

from .models import VolunteerStatistics
from apps.opportunity.constants import OpportunityStatusChoices
from apps.opportunity.models import LearnServeOpportunityRegistration
from apps.opportunity.models import VolunteerOpportunityRegistration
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
    Update statistics for all volunteers including:
    - Total volunteer hours from completed opportunities (calculated using start_date and end_date)
    - Total certificates earned from LearnServe opportunities
    Updates both VolunteerStatistics (yearly) and VolunteerProfile (all-time) models
    """
    logger.info("Starting volunteer statistics update")

    # Get all completed volunteer opportunities and their registrations
    volunteer_registrations = VolunteerOpportunityRegistration.objects.filter(
        is_deleted=False,
        opportunity__is_deleted=False,
        opportunity__opportunity_status=OpportunityStatusChoices.COMPLETED,
    ).select_related("opportunity", "user", "user__volunteer_profile")

    # Get all LearnServe registrations with certificates
    learn_serve_registrations = LearnServeOpportunityRegistration.objects.filter(
        is_deleted=False, opportunity__is_deleted=False, is_certified=True
    ).select_related("opportunity", "user", "user__volunteer_profile")

    # Initialize statistics tracking
    volunteer_stats = {}  # For yearly statistics
    profile_stats = {}  # For all-time statistics

    # Process volunteer hours from completed opportunities
    for reg in volunteer_registrations:
        if not reg.user or reg.user.is_deleted:
            continue

        if not hasattr(reg.user, "volunteer_profile") or not reg.user.volunteer_profile:
            continue

        if not reg.opportunity.start_date or not reg.opportunity.end_date:
            logger.warning(f"Skipping opportunity {reg.opportunity.id} due to missing dates")
            continue

        volunteer = reg.user.volunteer_profile
        year = reg.opportunity.end_date.year

        # Calculate total days (including both start and end dates)
        total_days = (reg.opportunity.end_date - reg.opportunity.start_date).days + 1

        # Get hours per day from opportunity
        hours_per_day = reg.opportunity.volunteer_hours_per_day or 0
        if hours_per_day < 0:
            hours_per_day = 0

        # Calculate total hours for this opportunity
        total_hours = total_days * hours_per_day

        # Update yearly statistics
        key = (volunteer.id, year)
        if key not in volunteer_stats:
            volunteer_stats[key] = {
                "volunteer": volunteer,
                "year": year,
                "volunteer_hours": 0,
                "certificates_earned": 0,
            }
        volunteer_stats[key]["volunteer_hours"] += total_hours

        # Update all-time statistics
        if volunteer.id not in profile_stats:
            profile_stats[volunteer.id] = {
                "volunteer": volunteer,
                "total_volunteer_hours": 0,
                "total_certificates": 0,
            }
        profile_stats[volunteer.id]["total_volunteer_hours"] += total_hours

    # Process certificates from LearnServe opportunities
    for reg in learn_serve_registrations:
        if not reg.user or reg.user.is_deleted:
            continue

        if not hasattr(reg.user, "volunteer_profile") or not reg.user.volunteer_profile:
            continue

        volunteer = reg.user.volunteer_profile
        year = (
            reg.opportunity.end_date.year if reg.opportunity.end_date else timezone.now().year
        )

        # Update yearly statistics
        key = (volunteer.id, year)
        if key not in volunteer_stats:
            volunteer_stats[key] = {
                "volunteer": volunteer,
                "year": year,
                "volunteer_hours": 0,
                "certificates_earned": 0,
            }
        volunteer_stats[key]["certificates_earned"] += 1

        # Update all-time statistics
        if volunteer.id not in profile_stats:
            profile_stats[volunteer.id] = {
                "volunteer": volunteer,
                "total_volunteer_hours": 0,
                "total_certificates": 0,
            }
        profile_stats[volunteer.id]["total_certificates"] += 1

    # Update VolunteerStatistics records
    updated_stats_count = 0
    for key, stats in volunteer_stats.items():
        try:
            volunteer_stat, created = VolunteerStatistics.objects.get_or_create(
                user=stats["volunteer"].user,
                year=stats["year"],
                defaults={
                    "volunteer_hours": stats["volunteer_hours"],
                    "certificates_earned": stats["certificates_earned"],
                },
            )

            if not created:
                volunteer_stat.volunteer_hours = stats["volunteer_hours"]
                volunteer_stat.certificates_earned = stats["certificates_earned"]
                volunteer_stat.save()

            updated_stats_count += 1
        except Exception as e:
            logger.error(
                f"Error updating statistics for volunteer {key[0]}, year {key[1]}: {str(e)}"
            )

    # Update VolunteerProfile records
    updated_profiles_count = 0
    for volunteer_id, stats in profile_stats.items():
        try:
            volunteer = stats["volunteer"]
            volunteer.total_volunteer_hours = stats["total_volunteer_hours"]
            volunteer.total_certificates = stats["total_certificates"]
            volunteer.save(update_fields=["total_volunteer_hours", "total_certificates"])
            updated_profiles_count += 1
        except Exception as e:
            logger.error(
                f"Error updating profile statistics for volunteer {volunteer_id}: {str(e)}"
            )

    logger.info(
        f"Statistics update completed: {updated_stats_count} yearly records, {updated_profiles_count} profiles updated"
    )
    return f"Statistics update completed: {updated_stats_count} yearly records, {updated_profiles_count} profiles updated"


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
