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
    """Update statistics for all volunteers"""
    current_year = timezone.now().year
    logger.info(f"Starting volunteer statistics update for year {current_year}")

    # Get all completed opportunities and their registrations
    registrations = VolunteerOpportunityRegistration.objects.filter(
        is_deleted=False,
        opportunity__is_deleted=False,
        opportunity__opportunity_status=OpportunityStatusChoices.COMPLETED,
    ).select_related("opportunity", "user", "user__volunteer_profile")

    logger.info(f"Found {registrations.count()} completed registrations")

    # Group registrations by volunteer and year
    volunteer_stats = {}
    skipped_count = 0
    for reg in registrations:
        # Skip if user or volunteer profile is missing or deleted
        if not reg.user or reg.user.is_deleted:
            skipped_count += 1
            continue

        if (
            not hasattr(reg.user, "volunteer_profile")
            or not reg.user.volunteer_profile
            or getattr(reg.user.volunteer_profile, "is_deleted", False)
        ):
            skipped_count += 1
            continue

        # Skip if opportunity dates are invalid
        if not reg.opportunity.end_date:
            skipped_count += 1
            continue

        year = reg.opportunity.end_date.year
        volunteer = reg.user.volunteer_profile

        key = (volunteer.id, year)
        if key not in volunteer_stats:
            volunteer_stats[key] = {
                "volunteer": volunteer,
                "year": year,
                "volunteer_hours": 0,
                "opportunities_participated": 0,
                "opportunities_organized": 0,
            }

        stats = volunteer_stats[key]

        # Ensure volunteer_hours_per_day is a valid number
        hours = reg.opportunity.volunteer_hours_per_day or 0
        if hours < 0:
            hours = 0

        stats["volunteer_hours"] += hours
        stats["opportunities_participated"] += 1

        # Count organized opportunities
        if reg.opportunity.created_by == reg.user:
            stats["opportunities_organized"] += 1

    logger.info(
        f"Processed {len(volunteer_stats)} volunteer-year combinations (skipped {skipped_count})"
    )

    # Update or create statistics records
    updated_count = 0
    created_count = 0
    for key, stats in volunteer_stats.items():
        try:
            volunteer_stat, created = VolunteerStatistics.objects.get_or_create(
                user=stats["volunteer"].user,
                year=stats["year"],
                defaults={
                    "volunteer_hours": stats["volunteer_hours"],
                    "opportunities_participated": stats["opportunities_participated"],
                    "opportunities_organized": stats["opportunities_organized"],
                },
            )

            if created:
                created_count += 1
            else:
                updated_count += 1
                volunteer_stat.volunteer_hours = stats["volunteer_hours"]
                volunteer_stat.opportunities_participated = stats["opportunities_participated"]
                volunteer_stat.opportunities_organized = stats["opportunities_organized"]
                volunteer_stat.save()
        except Exception as e:
            logger.error(
                f"Error updating statistics for volunteer {key[0]}, year {key[1]}: {str(e)}"
            )

    logger.info(
        f"Created {created_count} new statistics records, updated {updated_count} existing records"
    )

    # Update rankings for each year without using window functions
    years = VolunteerStatistics.objects.values_list("year", flat=True).distinct()

    for year in years:
        try:
            # For each year, get stats ordered by volunteer hours
            stats_for_year = list(
                VolunteerStatistics.objects.filter(year=year, is_deleted=False).order_by(
                    "-volunteer_hours"
                )
            )

            # Reset ranks for this year first
            VolunteerStatistics.objects.filter(year=year).update(rank=None)

            # Manually assign rank
            current_rank = 1
            current_hours = None

            for i, stat in enumerate(stats_for_year):
                # If hours are different from previous, increment rank (dense rank behavior)
                if current_hours != stat.volunteer_hours:
                    current_rank = i + 1
                    current_hours = stat.volunteer_hours

                # Update the rank in a separate query
                VolunteerStatistics.objects.filter(id=stat.id).update(rank=current_rank)

            logger.info(f"Updated ranks for {len(stats_for_year)} volunteers for year {year}")
        except Exception as e:
            logger.error(f"Error updating ranks for year {year}: {str(e)}")

    return f"Volunteer statistics updated successfully: {created_count} created, {updated_count} updated"


@shared_task
def cleanup_old_statistics():
    """Remove statistics older than 5 years"""
    cutoff_year = timezone.now().year - 5
    logger.info(f"Starting cleanup of statistics older than {cutoff_year}")

    try:
        # Count records to be affected
        old_stats_count = VolunteerStatistics.objects.filter(year__lt=cutoff_year).count()
        logger.info(f"Found {old_stats_count} statistics records older than {cutoff_year}")

        if old_stats_count == 0:
            return f"No statistics found older than {cutoff_year}"

        # Use soft delete if available, otherwise hard delete
        if hasattr(VolunteerStatistics, "is_deleted"):
            affected = VolunteerStatistics.objects.filter(year__lt=cutoff_year).update(
                is_deleted=True
            )
            logger.info(f"Soft-deleted {affected} statistics records older than {cutoff_year}")
            return f"Soft-deleted {affected} statistics records older than {cutoff_year}"
        else:
            # Hard delete with safeguards
            result = VolunteerStatistics.objects.filter(year__lt=cutoff_year).delete()
            deleted_count = result[0] if isinstance(result, tuple) else 0
            logger.info(
                f"Hard-deleted {deleted_count} statistics records older than {cutoff_year}"
            )
            return f"Hard-deleted {deleted_count} statistics records older than {cutoff_year}"

    except Exception as e:
        error_msg = f"Error cleaning up old statistics: {str(e)}"
        logger.error(error_msg)
        return error_msg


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
