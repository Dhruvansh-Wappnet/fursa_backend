# apps/volunteerprofile/tasks.py
from __future__ import annotations

import logging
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
from apps.organizationprofile.models import OrganizationProfile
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


logger = get_task_logger(__name__)


def get_badge_for_hours(total_hours):
    """
    Returns the correct Badge instance for the given total_hours.
    Ensures highest eligible badge is selected if multiple match.
    """
    return (
        Badge.objects.filter(min_hours__lte=total_hours)
        .filter(Q(max_hours__isnull=True) | Q(max_hours__gte=total_hours))
        .order_by("min_hours")
        .last()
    )


@shared_task
def assign_badges_to_users():
    logger.info("Starting badge assignment task...")

    # -------------------------------
    # Handle individual volunteers
    # -------------------------------
    volunteers = CustomUser.objects.filter(user_type="volunteer").prefetch_related(
        "volunteer_profile", "volunteer_statistics"
    )
    logger.info(f"Found {volunteers.count()} volunteers to process.")

    for user in volunteers:
        volunteer_profile = getattr(user, "volunteer_profile", None)
        if not volunteer_profile:
            logger.warning(f"Volunteer {user.id} has no volunteer_profile. Skipping.")
            continue

        # Get maximum hours from profile and statistics
        profile_hours = volunteer_profile.total_volunteer_hours or 0
        stats_hours = (
            user.volunteer_statistics.aggregate(total_hours=Sum("volunteer_hours")).get(
                "total_hours"
            )
            or 0
        )
        total_hours = max(profile_hours, stats_hours)

        # Get eligible badge
        eligible_badge = get_badge_for_hours(total_hours)

        if eligible_badge:
            user.badge = eligible_badge
            user.save(update_fields=["badge"])
            logger.info(
                f"Assigned badge '{eligible_badge}' to volunteer {user.id} ({total_hours} hours)."
            )
        else:
            logger.info(f"No eligible badge for volunteer {user.id} ({total_hours} hours).")

    logger.info("Badge assignment task completed for volunteers.")

    # -------------------------------
    # Handle volunteer teams (opportunities only)
    # -------------------------------
    volunteer_team_type = MasterChoice.objects.filter(value_en="Volunteering Team").first()
    if not volunteer_team_type:
        logger.warning(
            "No MasterChoice found for 'Volunteering Team'. Skipping volunteer teams."
        )
    else:
        volunteer_teams = CustomUser.objects.filter(
            user_type="organization",
            organizer_profile__isnull=False,
            organizer_profile__in=OrganizationProfile.objects.filter(
                _organizer_type=volunteer_team_type
            ),
        ).prefetch_related("organizer_profile")
        logger.info(f"Found {volunteer_teams.count()} volunteer teams to process.")

        # Count opportunities created by each team
        vol_op_counts = VolunteerOpportunity.objects.values("created_by").annotate(
            total=Count("id")
        )
        ls_op_counts = LearnServeOpportunity.objects.values("created_by").annotate(
            total=Count("id")
        )
        vol_op_dict = {item["created_by"]: item["total"] for item in vol_op_counts}
        ls_op_dict = {item["created_by"]: item["total"] for item in ls_op_counts}

        for team in volunteer_teams:
            vol_count = vol_op_dict.get(team.id, 0)
            ls_count = ls_op_dict.get(team.id, 0)
            total_opportunities = vol_count + ls_count

            badge = get_badge_for_hours(total_opportunities)
            if badge:
                team.badge = badge
                team.save(update_fields=["badge"])
                logger.info(
                    f"Assigned badge '{badge}' to volunteer team {team.id} ({total_opportunities} opportunities)."
                )
            else:
                logger.info(
                    f"No eligible badge for volunteer team {team.id} ({total_opportunities} opportunities)."
                )

    # -------------------------------
    # Handle organizations (opportunities + sponsors)
    # -------------------------------
    organizations = CustomUser.objects.filter(user_type="organization").prefetch_related(
        "organizer_profile"
    )
    logger.info(f"Found {organizations.count()} organizations to process.")

    # Count created opportunities
    vol_op_counts = VolunteerOpportunity.objects.values("created_by").annotate(
        total=Count("id")
    )
    ls_op_counts = LearnServeOpportunity.objects.values("created_by").annotate(
        total=Count("id")
    )
    vol_op_dict = {item["created_by"]: item["total"] for item in vol_op_counts}
    ls_op_dict = {item["created_by"]: item["total"] for item in ls_op_counts}

    # Count sponsored volunteers per organization from OpportunitySponsorImage
    sponsor_counts = (
        OpportunitySponsorImage.objects.filter(organization__user__user_type="organization")
        .values("organization__user_id")
        .annotate(total_sponsored=Count("id"))
    )
    sponsor_dict = {
        item["organization__user_id"]: item["total_sponsored"] for item in sponsor_counts
    }

    # Assign badges
    for org in organizations:
        vol_count = vol_op_dict.get(org.id, 0)
        ls_count = ls_op_dict.get(org.id, 0)
        sponsored_count = sponsor_dict.get(org.id, 0)

        total_opportunities = vol_count + ls_count
        total_impact = total_opportunities + sponsored_count

        badge = get_badge_for_hours(total_impact)
        if badge:
            org.badge = badge
            org.save(update_fields=["badge"])
            logger.info(
                f"Assigned badge '{badge}' to organization {org.id} "
                f"(Opportunities: {total_opportunities}, Sponsored: {sponsored_count}, Total impact: {total_impact})"
            )
        else:
            logger.info(
                f"No eligible badge for organization {org.id} "
                f"(Opportunities: {total_opportunities}, Sponsored: {sponsored_count}, Total impact: {total_impact})"
            )

    logger.info("Badge assignment task completed.")
