# apps/volunteerprofile/tasks.py
from __future__ import annotations

import logging
from datetime import date
from datetime import datetime
from io import BytesIO

from celery import shared_task
from celery.utils.log import get_task_logger
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db.models import Q
from django.db.models import Sum
from django.utils import timezone

from .models import VolunteerStatistics
from apps.authentication.models import CustomUser
from apps.base.models import MasterChoice
from apps.opportunity.models import LearnServeOpportunity
from apps.opportunity.models import LearnServeOpportunityRegistration
from apps.opportunity.models import OpportunitySponsorImage
from apps.opportunity.models import OpportunityStatusChoices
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


@shared_task
def update_all_statistics():
    """
    Unified task that updates all volunteer and organization statistics:

    For VolunteerProfile:
      - current_year_hours (participation hours for current year)
      - total_volunteer_hours (sum of all yearly volunteer_hours from VolunteerStatistics)
      - total_opportunities (distinct opportunities where user attended at least once)
      - opportunities_organized (always 0 for volunteers)

    For VolunteerStatistics (per year):
      - volunteer_hours (participation hours only)
      - opportunities_participated (distinct participated count)
      - opportunities_organized (always 0 for volunteers)

    For OrganizationStatistics (per year):
      - vol_opportunity_organized (count after end date)
      - learn_opportunity_organized (count after end date)
      - organization_hours (sum of all attended hours)
    """
    logger.info("Starting unified statistics sync")

    now = timezone.now()
    current_year = now.year
    today = now.date()
    updated_volunteer_profiles = 0
    updated_volunteer_statistics = 0
    updated_org_statistics = 0

    # Process all volunteer profiles
    for volunteer in VolunteerProfile.objects.select_related("user").all():
        try:
            user = volunteer.user

            # ============ PARTICIPATION STATISTICS ============

            # --- VolunteerOpportunity participation ---
            volunteer_attendances = VolunteerOpportunityAttendance.objects.filter(
                registration__user=user,
                is_attended=True,
                is_deleted=False,
                registration__is_deleted=False,
                registration__opportunity__is_deleted=False,
            ).select_related("registration__opportunity")

            yearly_participation_hours_volunteer = {}
            yearly_participation_opps_volunteer = {}
            # Monthly breakdowns (year, month) -> values
            monthly_participation_hours_volunteer = {}
            monthly_participation_opps_volunteer = {}

            for att in volunteer_attendances:
                opp = att.registration.opportunity
                if not opp:
                    continue
                # Derive year and month from attendance.attended_date when present,
                # otherwise fall back to opportunity.start_date or current_year
                att_date = att.attended_date or getattr(opp, "start_date", None)
                if att_date:
                    year = att_date.year
                    month = att_date.month
                else:
                    year = current_year
                    month = None

                # Use total_hours from attendance record
                total_hours = att.total_hours or 0

                # Yearly aggregation
                yearly_participation_hours_volunteer[year] = (
                    yearly_participation_hours_volunteer.get(year, 0) + total_hours
                )
                yearly_participation_opps_volunteer.setdefault(year, set()).add(opp.id)

                # Monthly aggregation (only when month is known)
                if month:
                    monthly_participation_hours_volunteer[(year, month)] = (
                        monthly_participation_hours_volunteer.get((year, month), 0)
                        + total_hours
                    )
                    monthly_participation_opps_volunteer.setdefault((year, month), set()).add(
                        opp.id
                    )

            # --- LearnServe participation ---
            yearly_participation_hours_learnserve = {}
            yearly_participation_opps_learnserve = {}
            monthly_participation_hours_learnserve = {}
            monthly_participation_opps_learnserve = {}

            learn_regs = LearnServeOpportunityRegistration.objects.filter(
                user=user,
                is_deleted=False,
                opportunity__is_deleted=False,
            ).select_related("opportunity")

            for reg in learn_regs:
                opp = reg.opportunity
                if not opp or not opp.start_date or not opp.end_date:
                    continue

                year = opp.start_date.year
                month = opp.start_date.month

                # LearnServe count statistics only for Course and Internship
                if opp._learning_type and opp._learning_type.value_en in [
                    "Course",
                    "Internship",
                ]:
                    if not reg.is_attended:
                        continue

                    days_diff = (opp.end_date - opp.start_date).days + 1
                    hours_per_day = 0

                    # Check if start_time and end_time are provided
                    if opp.start_time and opp.end_time:
                        try:
                            hours_per_day = (
                                datetime.combine(date.min, opp.end_time)
                                - datetime.combine(date.min, opp.start_time)
                            ).total_seconds() / 3600
                            logger.debug(
                                f"LearnServe Opp {opp.id} ({opp.title_en}): "
                                f"start_time={opp.start_time}, end_time={opp.end_time}, "
                                f"hours_per_day={hours_per_day}"
                            )
                        except Exception as e:
                            logger.error(
                                f"Error calculating hours for LearnServe Opp {opp.id}: {e}"
                            )
                            hours_per_day = 8
                    else:
                        # Default to 8 hours per day if times are not specified
                        hours_per_day = 8
                        logger.debug(
                            f"LearnServe Opp {opp.id} ({opp.title_en}): "
                            f"No start/end time, using default {hours_per_day} hours/day"
                        )

                    # Since LearnServe doesn't have day-wise attendance model yet,
                    # we assume is_attended=True means they attended all days.

                    total_hours = days_diff * hours_per_day

                    # Monthly aggregation
                    monthly_participation_hours_learnserve[(year, month)] = (
                        monthly_participation_hours_learnserve.get((year, month), 0)
                        + total_hours
                    )
                    monthly_participation_opps_learnserve.setdefault((year, month), set()).add(
                        opp.id
                    )

                    logger.debug(
                        f"LearnServe Opp {opp.id}: days={days_diff}, "
                        f"hours_per_day={hours_per_day}, total_hours={total_hours}"
                    )

                    yearly_participation_hours_learnserve[year] = (
                        yearly_participation_hours_learnserve.get(year, 0) + total_hours
                    )
                    yearly_participation_opps_learnserve.setdefault(year, set()).add(opp.id)

            # ============ COMBINE PARTICIPATION + ORGANIZED HOURS ============

            # Get all years where volunteer has activity or existing statistics
            existing_years = set(
                VolunteerStatistics.objects.filter(user=user).values_list("year", flat=True)
            )

            all_years = (  # noqa
                set(yearly_participation_hours_volunteer.keys())
                | set(yearly_participation_hours_learnserve.keys())
                | set(yearly_participation_opps_volunteer.keys())
                | set(yearly_participation_opps_learnserve.keys())
                | existing_years
            )

            # Also collect all month keys
            all_month_keys = set(monthly_participation_hours_volunteer.keys()) | set(
                monthly_participation_hours_learnserve.keys()
            )

            # ============ UPDATE VOLUNTEER STATISTICS (MONTHLY) ============
            for y, m in all_month_keys:
                participation_hours_vol_m = monthly_participation_hours_volunteer.get(
                    (y, m), 0
                )
                participation_hours_learn_m = monthly_participation_hours_learnserve.get(
                    (y, m), 0
                )
                total_hours_month = participation_hours_vol_m + participation_hours_learn_m

                participation_opps_vol_m = len(
                    monthly_participation_opps_volunteer.get((y, m), set())
                )
                participation_opps_learn_m = len(
                    monthly_participation_opps_learnserve.get((y, m), set())
                )
                total_participation_opps_month = (
                    participation_opps_vol_m + participation_opps_learn_m
                )

                stats_m, _ = VolunteerStatistics.objects.get_or_create(
                    user=user, year=y, month=m
                )
                fields_to_update_m = []
                if stats_m.volunteer_hours != total_hours_month:
                    stats_m.volunteer_hours = total_hours_month
                    fields_to_update_m.append("volunteer_hours")
                if stats_m.opportunities_participated != total_participation_opps_month:
                    stats_m.opportunities_participated = total_participation_opps_month
                    fields_to_update_m.append("opportunities_participated")
                if fields_to_update_m:
                    stats_m.save(update_fields=fields_to_update_m)
                    updated_volunteer_statistics += 1

            # NOTE: Do NOT create separate year-level statistics rows (month=NULL).
            # All statistics are stored as month-scoped rows. Yearly aggregates
            # should be computed by summing month rows when needed (views/queries).
            # Therefore we intentionally skip creating/updating year-scoped rows here.

            # ============ UPDATE VOLUNTEER PROFILE ============

            # Calculate totals from VolunteerStatistics
            total_volunteer_hours_all_time = (
                VolunteerStatistics.objects.filter(
                    user=user,
                    month__isnull=False,  # Only monthly records, exclude year-level summaries
                ).aggregate(total=Sum("volunteer_hours"))["total"]
                or 0
            )

            # Current year hours (participation only)
            current_year_participation_vol = yearly_participation_hours_volunteer.get(
                current_year, 0
            )
            current_year_participation_learn = yearly_participation_hours_learnserve.get(
                current_year, 0
            )
            current_year_hours_total = (
                current_year_participation_vol + current_year_participation_learn
            )

            # Update VolunteerProfile
            profile_fields_to_update = []

            if volunteer.current_year_hours != current_year_hours_total:
                volunteer.current_year_hours = current_year_hours_total
                profile_fields_to_update.append("current_year_hours")

            if volunteer.total_volunteer_hours != total_volunteer_hours_all_time:
                volunteer.total_volunteer_hours = total_volunteer_hours_all_time
                profile_fields_to_update.append("total_volunteer_hours")

            strict_vol_count = (
                VolunteerOpportunity.objects.filter(
                    registrations__user=user,
                    registrations__attendances__is_attended=True,
                    registrations__is_deleted=False,
                    registrations__attendances__is_deleted=False,
                    is_deleted=False,
                )
                .distinct()
                .count()
            )

            # strict_learn_count = (
            #     LearnServeOpportunity.objects.filter(
            #         learn_serve_registrations__user=user,
            #         learn_serve_registrations__is_attended=True,
            #         learn_serve_registrations__is_deleted=False,
            #         is_deleted=False,
            #         _learning_type__value_en__in=["Course", "Internship"],
            #     )
            #     .distinct()
            #     .count()
            # )

            strict_total_opportunities = strict_vol_count

            if volunteer.total_opportunities != strict_total_opportunities:
                volunteer.total_opportunities = strict_total_opportunities
                profile_fields_to_update.append("total_opportunities")

            if volunteer.opportunities_organized != 0:
                volunteer.opportunities_organized = 0
                profile_fields_to_update.append("opportunities_organized")

            if profile_fields_to_update:
                volunteer.save(update_fields=profile_fields_to_update)
                updated_volunteer_profiles += 1

        except Exception as e:
            logger.error(f"Error syncing VolunteerProfile {volunteer.id}: {str(e)}")

    # ============ UPDATE ORGANIZATION STATISTICS ============

    for org_profile in OrganizationProfile.objects.select_related("user").all():
        try:
            user = org_profile.user

            # Get organized opportunities for counting (only after end date)
            vol_count = (
                VolunteerOpportunity.objects.filter(
                    created_by=user,
                    end_date__lt=today,
                    is_deleted=False,
                )
                .distinct()
                .count()
            )

            learn_count = (
                LearnServeOpportunity.objects.filter(
                    created_by=user,
                    _learning_type__value_en__in=["Course", "Internship"],
                    end_date__lt=today,
                    is_deleted=False,
                )
                .distinct()
                .count()
            )

            # Get organized opportunities for hours calculation (must have attendance)
            vol_opps = VolunteerOpportunity.objects.filter(
                created_by=user,
                registrations__attendances__is_attended=True,
                is_deleted=False,
            ).distinct()

            learn_opps = LearnServeOpportunity.objects.filter(
                created_by=user,
                _learning_type__value_en__in=["Course", "Internship"],
                learn_serve_registrations__is_attended=True,
                is_deleted=False,
            ).distinct()

            # Calculate organization hours
            total_org_hours = 0
            all_org_opps = list(vol_opps) + list(learn_opps)

            for opp in all_org_opps:
                if not opp.start_date or not opp.end_date:
                    continue

                # Calculate Total Entity Hours based on type
                if isinstance(opp, VolunteerOpportunity):
                    # Sum hours for all attended dates for all volunteers
                    total_hours_for_opp = (
                        VolunteerOpportunityAttendance.objects.filter(
                            registration__opportunity=opp,
                            is_attended=True,
                            is_deleted=False,
                            registration__is_deleted=False,
                        ).aggregate(total=Sum("total_hours"))["total"]
                        or 0
                    )
                    total_org_hours += total_hours_for_opp

                elif isinstance(opp, LearnServeOpportunity):
                    # Course / Internship: Duration * Attended Registrations
                    # Since LearnServe doesn't have day-wise attendance model yet,
                    # we assume is_attended=True means they attended all days.
                    attended_volunteers = opp.learn_serve_registrations.filter(
                        is_attended=True,
                        is_deleted=False,
                    ).count()

                    days_diff = (opp.end_date - opp.start_date).days + 1
                    hours_per_day = 0
                    if getattr(opp, "start_time", None) and getattr(opp, "end_time", None):
                        hours_per_day = (
                            datetime.combine(date.min, opp.end_time)
                            - datetime.combine(date.min, opp.start_time)
                        ).total_seconds() / 3600
                    else:
                        hours_per_day = 24

                    opp_duration = days_diff * hours_per_day
                    total_org_hours += opp_duration * attended_volunteers

            # Update OrganizationStatistics as month-scoped records only
            current_month = today.month
            org_stats, _ = OrganizationStatistics.objects.get_or_create(
                user=user, year=current_year, month=current_month
            )
            org_fields_to_update = []

            if org_stats.vol_opportunity_organized != vol_count:
                org_stats.vol_opportunity_organized = vol_count
                org_fields_to_update.append("vol_opportunity_organized")

            if org_stats.learn_opportunity_organized != learn_count:
                org_stats.learn_opportunity_organized = learn_count
                org_fields_to_update.append("learn_opportunity_organized")

            if org_stats.organization_hours != total_org_hours:
                org_stats.organization_hours = total_org_hours
                org_fields_to_update.append("organization_hours")

            # Calculate sponsor count (only for completed opportunities)
            sponsored_count = (
                OpportunitySponsorImage.objects.filter(
                    organization__user=user,
                    is_deleted=False,
                )
                .filter(
                    Q(
                        volunteer_opportunity__isnull=False,
                        volunteer_opportunity__opportunity_status=OpportunityStatusChoices.COMPLETED,
                        volunteer_opportunity__is_deleted=False,
                    )
                    | Q(
                        learn_serve_opportunity__isnull=False,
                        learn_serve_opportunity__opportunity_status=OpportunityStatusChoices.COMPLETED,
                        learn_serve_opportunity__is_deleted=False,
                    )
                )
                .count()
            )

            if org_stats.sponsored != sponsored_count:
                org_stats.sponsored = sponsored_count
                org_fields_to_update.append("sponsored")

            if org_fields_to_update:
                org_stats.save(update_fields=org_fields_to_update)
                updated_org_statistics += 1

        except Exception as e:
            logger.error(f"Error syncing Organization stats for User {user.id}: {str(e)}")

    logger.info(
        f"Unified statistics sync completed: "
        f"{updated_volunteer_profiles} volunteer profiles updated, "
        f"{updated_volunteer_statistics} volunteer yearly stats updated, "
        f"{updated_org_statistics} organization stats updated"
    )

    return (
        f"Unified statistics sync completed: "
        f"{updated_volunteer_profiles} volunteer profiles updated, "
        f"{updated_volunteer_statistics} volunteer yearly stats updated, "
        f"{updated_org_statistics} organization stats updated"
    )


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
    Returns None only if total_hours is negative.

    Note: If a badge exists with min_hours=0 (e.g., Bronze: 0-10),
    users with 0 hours WILL receive that badge.
    """
    # Only reject negative values (invalid data)
    if total_hours is None or total_hours < 0:
        logger.debug(
            f"get_badge_for_hours({total_hours}): Invalid/negative hours, returning None"
        )
        return None

    # Allow 0 hours - if a badge has min_hours=0, it will be assigned
    eligible_badges = (
        Badge.objects.filter(min_hours__lte=total_hours)
        .filter(Q(max_hours__isnull=True) | Q(max_hours__gte=total_hours))
        .order_by("min_hours")
    )

    logger.debug(
        f"get_badge_for_hours({total_hours}): Found {eligible_badges.count()} eligible badges"
    )
    for badge in eligible_badges:
        logger.debug(f"  - {badge.name}: min={badge.min_hours}, max={badge.max_hours}")

    result = eligible_badges.last()
    if result:
        logger.debug(f"get_badge_for_hours({total_hours}): Selected '{result.name}'")
    else:
        logger.debug(f"get_badge_for_hours({total_hours}): No badge selected")

    return result


@shared_task
def assign_badges_to_users():
    """
    Annual badge assignment task with permanent history.

    Business Logic:
    - Badges are calculated based on CURRENT YEAR performance only
    - Timeframe: January 1 to December 31 of current year
    - Progress resets on Jan 1st, but earned badges remain in history

    Criteria:
    - Volunteers: Based on current year approved hours
    - Teams: Based on current year completed opportunities
    - Organizations: Based on current year completed opportunities + sponsorships
    """
    logger.info("Starting annual badge assignment task...")

    from django.utils import timezone

    now = timezone.now()
    current_year = now.year

    # Define year boundaries
    year_start = timezone.datetime(
        current_year, 1, 1, 0, 0, 0, tzinfo=timezone.get_current_timezone()
    )
    year_end = timezone.datetime(
        current_year, 12, 31, 23, 59, 59, tzinfo=timezone.get_current_timezone()
    )

    logger.info(f"Processing badges for year {current_year} (from {year_start} to {year_end})")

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

        # Calculate CURRENT YEAR hours only from MONTHLY records
        # Exclude year-level records (month=NULL) to avoid double-counting
        current_year_hours = (
            user.volunteer_statistics.filter(
                year=current_year, month__isnull=False  # Only monthly records
            )
            .aggregate(total_hours=Sum("volunteer_hours"))
            .get("total_hours")
            or 0
        )

        # Use current year hours from statistics
        total_current_year_hours = current_year_hours

        # Debug: Log volunteer details
        logger.info(
            f"Processing volunteer {user.id} ({user.email}): {total_current_year_hours} hours in {current_year}"
        )

        # Get eligible badge based on current year hours
        eligible_badge = get_badge_for_hours(total_current_year_hours)

        if eligible_badge:
            # Debug: Log badge assignment
            logger.info(f"  → Assigning '{eligible_badge.name}' badge to {user.email}")

            # Update current badge on user profile
            user.badge = eligible_badge
            user.save(update_fields=["badge"])

            # Create or update year-level VolunteerStatistics record (month=NULL) for permanent badge history
            year_stats, created = VolunteerStatistics.objects.get_or_create(
                user=user,
                year=current_year,
                month=None,  # Year-level record for badge history
                defaults={
                    "volunteer_hours": total_current_year_hours,
                    "opportunities_participated": 0,  # Will be updated by update_all_statistics task
                    "badge": eligible_badge,
                },
            )

            # ALWAYS update these fields, even if record already existed
            # (get_or_create only uses defaults when creating, not when fetching existing records)
            year_stats.volunteer_hours = total_current_year_hours
            year_stats.badge = eligible_badge
            year_stats.save(update_fields=["volunteer_hours", "badge"])

            # Refresh to get the actual saved state
            year_stats.refresh_from_db()

            action = "Created" if created else "Updated"
            logger.info(
                f"  ✓ {action} badge history for {user.email}: "
                f"'{eligible_badge.name}' for {current_year} ({total_current_year_hours} hours)"
            )
        else:
            # No badge earned - clear user's current badge AND year-level record
            logger.info(
                f"  → No badge assigned to {user.email} ({total_current_year_hours} hours)"
            )
            user.badge = None
            user.save(update_fields=["badge"])

            # Also update/create year-level record with NULL badge
            year_stats, created = VolunteerStatistics.objects.get_or_create(
                user=user,
                year=current_year,
                month=None,
                defaults={
                    "volunteer_hours": total_current_year_hours,
                    "opportunities_participated": 0,
                    "badge": None,
                },
            )

            # ALWAYS update to ensure badge is cleared
            year_stats.volunteer_hours = total_current_year_hours
            year_stats.badge = None
            year_stats.save(update_fields=["volunteer_hours", "badge"])

            logger.info(
                f"  ✗ No eligible badge for {user.email} in {current_year} "
                f"({total_current_year_hours} hours) - badge cleared"
            )

    logger.info("Badge assignment completed for volunteers.")

    # -------------------------------
    # Handle volunteer teams (opportunities only)
    # -------------------------------
    volunteer_team_type = MasterChoice.objects.filter(value_en="Volunteer Team").first()
    if not volunteer_team_type:
        logger.warning("No MasterChoice found for 'Volunteer Team'. Skipping volunteer teams.")
    else:
        volunteer_teams = CustomUser.objects.filter(
            user_type="organization",
            organizer_profile__isnull=False,
            organizer_profile__in=OrganizationProfile.objects.filter(
                _organizer_type=volunteer_team_type
            ),
        ).prefetch_related("organizer_profile", "organization_statistics")
        logger.info(f"Found {volunteer_teams.count()} volunteer teams to process.")

        for team in volunteer_teams:
            # Calculate from MONTHLY OrganizationStatistics records (exclude year-level)
            monthly_stats = team.organization_statistics.filter(
                year=current_year, month__isnull=False  # Only monthly records
            ).aggregate(
                total_vol=Sum("vol_opportunity_organized"),
                total_learn=Sum("learn_opportunity_organized"),
            )

            vol_count = monthly_stats.get("total_vol") or 0
            ls_count = monthly_stats.get("total_learn") or 0
            total_opportunities = vol_count + ls_count

            badge = get_badge_for_hours(total_opportunities)
            if badge:
                team.badge = badge
                team.save(update_fields=["badge"])

                # Create or update year-level OrganizationStatistics record for permanent badge history
                year_stats, created = OrganizationStatistics.objects.get_or_create(
                    user=team,
                    year=current_year,
                    month=None,  # Year-level record for badge history
                    defaults={
                        "organization_hours": 0,
                        "vol_opportunity_organized": vol_count,
                        "learn_opportunity_organized": ls_count,
                        "sponsored": 0,
                        "badge": badge,
                    },
                )

                # Update if already exists
                if not created:
                    year_stats.vol_opportunity_organized = vol_count
                    year_stats.learn_opportunity_organized = ls_count
                    year_stats.badge = badge
                    year_stats.save(
                        update_fields=[
                            "vol_opportunity_organized",
                            "learn_opportunity_organized",
                            "badge",
                        ]
                    )

                action = "Created" if created else "Updated"
                logger.info(
                    f"{action} badge history for volunteer team {team.id}: "
                    f"'{badge.name}' for {current_year} ({total_opportunities} opportunities)"
                )
            else:
                # No badge earned - clear team's current badge
                team.badge = None
                team.save(update_fields=["badge"])

                logger.info(
                    f"No eligible badge for volunteer team {team.id} in {current_year} "
                    f"({total_opportunities} opportunities) - badge cleared"
                )

    # -------------------------------
    # Handle organizations (opportunities + sponsors)
    # -------------------------------
    organizations = CustomUser.objects.filter(user_type="organization").prefetch_related(
        "organizer_profile", "organization_statistics"
    )
    logger.info(f"Found {organizations.count()} organizations to process.")

    # Assign badges
    for org in organizations:
        # Calculate from MONTHLY OrganizationStatistics records (exclude year-level)
        monthly_stats = org.organization_statistics.filter(
            year=current_year, month__isnull=False  # Only monthly records
        ).aggregate(
            total_vol=Sum("vol_opportunity_organized"),
            total_learn=Sum("learn_opportunity_organized"),
            total_sponsored=Sum("sponsored"),
        )

        vol_count = monthly_stats.get("total_vol") or 0
        ls_count = monthly_stats.get("total_learn") or 0
        sponsored_count = monthly_stats.get("total_sponsored") or 0

        total_opportunities = vol_count + ls_count
        total_impact = total_opportunities + sponsored_count

        # Debug: Log organization details
        logger.info(
            f"Processing organization {org.id} ({org.email}): "
            f"{total_opportunities} opps + {sponsored_count} sponsored = {total_impact} impact in {current_year}"
        )

        badge = get_badge_for_hours(total_impact)
        if badge:
            # Debug: Log badge assignment
            logger.info(f"  → Assigning '{badge.name}' badge to {org.email}")

            org.badge = badge
            org.save(update_fields=["badge"])

            # Create or update year-level OrganizationStatistics record for permanent badge history
            year_stats, created = OrganizationStatistics.objects.get_or_create(
                user=org,
                year=current_year,
                month=None,  # Year-level record for badge history
                defaults={
                    "organization_hours": 0,
                    "vol_opportunity_organized": vol_count,
                    "learn_opportunity_organized": ls_count,
                    "sponsored": sponsored_count,
                    "badge": badge,
                },
            )

            # ALWAYS update these fields, even if record already existed
            year_stats.vol_opportunity_organized = vol_count
            year_stats.learn_opportunity_organized = ls_count
            year_stats.sponsored = sponsored_count
            year_stats.badge = badge
            year_stats.save(
                update_fields=[
                    "vol_opportunity_organized",
                    "learn_opportunity_organized",
                    "sponsored",
                    "badge",
                ]
            )

            action = "Created" if created else "Updated"
            logger.info(
                f"  ✓ {action} badge history for {org.email}: '{badge.name}' for {current_year} "
                f"(Opportunities: {total_opportunities}, Sponsored: {sponsored_count}, Total impact: {total_impact})"
            )
        else:
            # No badge earned - clear organization's current badge AND year-level record
            logger.info(f"  → No badge assigned to {org.email} ({total_impact} impact)")
            org.badge = None
            org.save(update_fields=["badge"])

            # Also update/create year-level record with NULL badge
            year_stats, created = OrganizationStatistics.objects.get_or_create(
                user=org,
                year=current_year,
                month=None,
                defaults={
                    "organization_hours": 0,
                    "vol_opportunity_organized": vol_count,
                    "learn_opportunity_organized": ls_count,
                    "sponsored": sponsored_count,
                    "badge": None,
                },
            )

            # ALWAYS update to ensure badge is cleared
            year_stats.vol_opportunity_organized = vol_count
            year_stats.learn_opportunity_organized = ls_count
            year_stats.sponsored = sponsored_count
            year_stats.badge = None
            year_stats.save(
                update_fields=[
                    "vol_opportunity_organized",
                    "learn_opportunity_organized",
                    "sponsored",
                    "badge",
                ]
            )

            logger.info(
                f"  ✗ No eligible badge for organization {org.id} in {current_year} "
                f"(Opportunities: {total_opportunities}, Sponsored: {sponsored_count}, "
                f"Total impact: {total_impact}) - badge cleared"
            )

    logger.info(f"Annual badge assignment completed for year {current_year}.")
    return f"Annual badge assignment completed for year {current_year}."
