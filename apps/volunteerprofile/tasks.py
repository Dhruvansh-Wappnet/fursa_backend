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
from django.db.models import Count
from django.db.models import Q
from django.db.models import Sum
from django.utils import timezone

from .models import VolunteerStatistics
from apps.authentication.models import CustomUser
from apps.base.models import MasterChoice
from apps.opportunity.models import LearnServeOpportunity
from apps.opportunity.models import LearnServeOpportunityAssignment
from apps.opportunity.models import LearnServeOpportunityRegistration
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


@shared_task
def update_all_statistics():
    """
    Unified task that updates all volunteer and organization statistics:

    For VolunteerProfile:
      - current_year_hours (participation + organized hours for current year)
      - total_volunteer_hours (sum of all yearly volunteer_hours from VolunteerStatistics)
      - total_opportunities (distinct opportunities participated)
      - opportunities_organized (all-time organized count)

    For VolunteerStatistics (per year):
      - volunteer_hours (participation + organized hours)
      - opportunities_participated (distinct participated count)
      - opportunities_organized (yearly organized count)

    For OrganizationStatistics (per year):
      - vol_opportunity_organized
      - learn_opportunity_organized
      - organization_hours
    """
    logger.info("Starting unified statistics sync")

    current_year = timezone.now().year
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
            ).select_related("registration__opportunity")

            yearly_participation_hours_volunteer = {}
            yearly_participation_opps_volunteer = {}

            for att in volunteer_attendances:
                opp = att.registration.opportunity
                if not opp or not opp.start_date or not opp.end_date:
                    continue

                year = att.attended_date.year if att.attended_date else opp.start_date.year
                days_diff = (opp.end_date - opp.start_date).days + 1
                hours_per_day = 24

                if getattr(opp, "start_time", None) and getattr(opp, "end_time", None):
                    hours_per_day = (
                        datetime.combine(date.min, opp.end_time)
                        - datetime.combine(date.min, opp.start_time)
                    ).total_seconds() / 3600

                total_hours = days_diff * hours_per_day
                yearly_participation_hours_volunteer[year] = (
                    yearly_participation_hours_volunteer.get(year, 0) + total_hours
                )
                yearly_participation_opps_volunteer.setdefault(year, set()).add(opp.id)

            all_time_participation_opps = sum(
                len(opps) for opps in yearly_participation_opps_volunteer.values()
            )

            # --- LearnServe participation ---
            yearly_participation_hours_learnserve = {}
            yearly_participation_opps_learnserve = {}
            learn_distinct_participation_opps = set()

            learn_regs = LearnServeOpportunityRegistration.objects.filter(
                user=user
            ).select_related("opportunity")

            for reg in learn_regs:
                opp = reg.opportunity
                if not opp or not opp.start_date or not opp.end_date:
                    continue

                year = opp.start_date.year

                # Course/Internship requires attendance
                if opp._learning_type and opp._learning_type.value_en in [
                    "Course",
                    "Internship",
                ]:
                    if not reg.is_attended:
                        continue
                    days_diff = (opp.end_date - opp.start_date).days + 1
                    hours_per_day = 24
                    if getattr(opp, "start_time", None) and getattr(opp, "end_time", None):
                        hours_per_day = (
                            datetime.combine(date.min, opp.end_time)
                            - datetime.combine(date.min, opp.start_time)
                        ).total_seconds() / 3600
                    total_hours = days_diff * hours_per_day
                    yearly_participation_hours_learnserve[year] = (
                        yearly_participation_hours_learnserve.get(year, 0) + total_hours
                    )
                    yearly_participation_opps_learnserve.setdefault(year, set()).add(opp.id)
                    learn_distinct_participation_opps.add(opp.id)

                # Consultation - sum hours from assigned slots only
                elif opp._learning_type and opp._learning_type.value_en == "Consultation":
                    slot_hours_total = 0
                    # Get assigned slots for this user's registration
                    assignments = LearnServeOpportunityAssignment.objects.filter(
                        registration=reg, time_slot__isnull=False, is_deleted=False
                    ).select_related("time_slot")

                    for assignment in assignments:
                        slot = assignment.time_slot
                        if slot.start_time and slot.end_time:
                            slot_hours_total += (
                                datetime.combine(date.min, slot.end_time)
                                - datetime.combine(date.min, slot.start_time)
                            ).total_seconds() / 3600

                    if slot_hours_total > 0:  # Only count if user has assigned slots
                        yearly_participation_hours_learnserve[year] = (
                            yearly_participation_hours_learnserve.get(year, 0)
                            + slot_hours_total
                        )
                        yearly_participation_opps_learnserve.setdefault(year, set()).add(
                            opp.id
                        )
                        learn_distinct_participation_opps.add(opp.id)

                # Other types - count if registration exists (user already has registration)
                else:
                    # User already has a registration (reg), so count this opportunity
                    days_diff = (opp.end_date - opp.start_date).days + 1
                    hours_per_day = 24
                    if getattr(opp, "start_time", None) and getattr(opp, "end_time", None):
                        hours_per_day = (
                            datetime.combine(date.min, opp.end_time)
                            - datetime.combine(date.min, opp.start_time)
                        ).total_seconds() / 3600
                    total_hours = days_diff * hours_per_day
                    yearly_participation_hours_learnserve[year] = (
                        yearly_participation_hours_learnserve.get(year, 0) + total_hours
                    )
                    yearly_participation_opps_learnserve.setdefault(year, set()).add(opp.id)
                    learn_distinct_participation_opps.add(opp.id)

            # Total participation opportunities
            total_participation_opps = all_time_participation_opps + len(  # noqa
                learn_distinct_participation_opps
            )

            # ============ ORGANIZED STATISTICS ============

            # --- VolunteerOpportunity organized ---
            vol_organized = VolunteerOpportunity.objects.filter(
                created_by=user,
                registrations__attendances__is_attended=True,
            ).distinct()

            # --- LearnServe organized ---
            learn_organized = LearnServeOpportunity.objects.filter(created_by=user).distinct()
            learn_organized_with_attendance = learn_organized.filter(
                _learning_type__value_en__in=["Course", "Internship"],
                learn_serve_registrations__is_attended=True,
            )
            learn_organized_without_attendance = learn_organized.exclude(
                _learning_type__value_en__in=["Course", "Internship"]
            )

            # Calculate organized counts (including consultation logic)
            yearly_organized_counts = {}
            all_time_organized = 0

            # VolunteerOpportunity organized counts
            for row in vol_organized.values("start_date__year").annotate(
                count=Count("id", distinct=True)
            ):
                if row["start_date__year"]:
                    yearly_organized_counts[row["start_date__year"]] = (
                        yearly_organized_counts.get(row["start_date__year"], 0) + row["count"]
                    )
            all_time_organized += vol_organized.count()

            # LearnServe Course/Internship with attendance
            for row in learn_organized_with_attendance.values("start_date__year").annotate(
                count=Count("id", distinct=True)
            ):
                if row["start_date__year"]:
                    yearly_organized_counts[row["start_date__year"]] = (
                        yearly_organized_counts.get(row["start_date__year"], 0) + row["count"]
                    )
            all_time_organized += learn_organized_with_attendance.count()

            # Handle other LearnServe types (including Consultations)
            for opp in learn_organized_without_attendance:
                if not opp.start_date:
                    continue

                year = opp.start_date.year
                should_count = True

                # Special logic for Consultations - only count if has assignments
                if opp._learning_type and opp._learning_type.value_en == "Consultation":
                    has_assignments = LearnServeOpportunityAssignment.objects.filter(
                        registration__opportunity=opp,
                        time_slot__isnull=False,
                        is_deleted=False,
                    ).exists()
                    should_count = has_assignments
                # For other types (not Course/Internship/Consultation) - only count if has registrations
                else:
                    has_registrations = opp.learn_serve_registrations.filter(
                        is_deleted=False
                    ).exists()
                    should_count = has_registrations

                if should_count:
                    yearly_organized_counts[year] = yearly_organized_counts.get(year, 0) + 1
                    all_time_organized += 1

            # Calculate yearly organized hours
            yearly_organized_hours = {}
            all_organized_opps = (
                list(vol_organized)
                + list(learn_organized_with_attendance)
                + list(learn_organized_without_attendance)
            )

            for opp in all_organized_opps:
                if not opp.start_date:
                    continue

                year = opp.start_date.year

                # Skip VolunteerOpportunity if no attendance
                if isinstance(opp, VolunteerOpportunity):
                    if not opp.registrations.filter(attendances__is_attended=True).exists():
                        continue

                # Handle LearnServe Course/Internship attendance requirement
                if isinstance(opp, LearnServeOpportunity):
                    if opp._learning_type and opp._learning_type.value_en in [
                        "Course",
                        "Internship",
                    ]:
                        if not opp.learn_serve_registrations.filter(is_attended=True).exists():
                            continue

                    # Special handling for Consultations
                    if opp._learning_type and opp._learning_type.value_en == "Consultation":
                        for slot in opp.time_slots.all():
                            # Only count slots that have at least one assignment
                            if (
                                slot.start_time
                                and slot.end_time
                                and LearnServeOpportunityAssignment.objects.filter(
                                    time_slot=slot, is_deleted=False
                                ).exists()
                            ):
                                yearly_organized_hours[year] = (
                                    yearly_organized_hours.get(year, 0)
                                    + (
                                        datetime.combine(date.min, slot.end_time)
                                        - datetime.combine(date.min, slot.start_time)
                                    ).total_seconds()
                                    / 3600
                                )
                        continue

                    # For other LearnServe types - only count if has registrations
                    elif isinstance(opp, LearnServeOpportunity):
                        if not opp.learn_serve_registrations.filter(is_deleted=False).exists():
                            continue

                # Default hours calculation
                if opp.end_date:
                    days_diff = (opp.end_date - opp.start_date).days + 1
                    start_time = getattr(opp, "start_time", None)
                    end_time = getattr(opp, "end_time", None)
                    hours_diff = 0

                    if start_time and end_time:
                        hours_diff = (
                            datetime.combine(date.min, end_time)
                            - datetime.combine(date.min, start_time)
                        ).total_seconds() / 3600

                    total_hours = days_diff * hours_diff if hours_diff else days_diff * 24
                    yearly_organized_hours[year] = (
                        yearly_organized_hours.get(year, 0) + total_hours
                    )

            # ============ COMBINE PARTICIPATION + ORGANIZED HOURS ============

            # Get all years where volunteer has activity
            all_years = (
                set(yearly_participation_hours_volunteer.keys())
                | set(yearly_participation_hours_learnserve.keys())
                | set(yearly_organized_hours.keys())
                | set(yearly_participation_opps_volunteer.keys())
                | set(yearly_participation_opps_learnserve.keys())
                | set(yearly_organized_counts.keys())
            )

            # ============ UPDATE VOLUNTEER STATISTICS (YEARLY) ============

            for year in all_years:
                participation_hours_vol = yearly_participation_hours_volunteer.get(year, 0)
                participation_hours_learn = yearly_participation_hours_learnserve.get(year, 0)
                organized_hours = yearly_organized_hours.get(year, 0)

                # Total volunteer hours = participation + organized
                total_volunteer_hours_year = (
                    participation_hours_vol + participation_hours_learn + organized_hours
                )

                # Total opportunities participated (not organized)
                participation_opps_vol = len(
                    yearly_participation_opps_volunteer.get(year, set())
                )
                participation_opps_learn = len(
                    yearly_participation_opps_learnserve.get(year, set())
                )
                total_participation_opps_year = (
                    participation_opps_vol + participation_opps_learn
                )

                # Organized count for year
                organized_count_year = yearly_organized_counts.get(year, 0)

                # Update VolunteerStatistics
                stats, _ = VolunteerStatistics.objects.get_or_create(user=user, year=year)
                fields_to_update = []

                if stats.volunteer_hours != total_volunteer_hours_year:
                    stats.volunteer_hours = total_volunteer_hours_year
                    fields_to_update.append("volunteer_hours")

                if stats.opportunities_participated != total_participation_opps_year:
                    stats.opportunities_participated = total_participation_opps_year
                    fields_to_update.append("opportunities_participated")

                if (
                    hasattr(stats, "opportunities_organized")
                    and stats.opportunities_organized != organized_count_year
                ):
                    stats.opportunities_organized = organized_count_year
                    fields_to_update.append("opportunities_organized")

                if fields_to_update:
                    stats.save(update_fields=fields_to_update)
                    updated_volunteer_statistics += 1

            # ============ UPDATE VOLUNTEER PROFILE ============

            # Calculate totals from VolunteerStatistics
            total_volunteer_hours_all_time = (
                VolunteerStatistics.objects.filter(user=user).aggregate(
                    total=Sum("volunteer_hours")
                )["total"]
                or 0
            )

            # Current year hours (participation + organized)
            current_year_participation_vol = yearly_participation_hours_volunteer.get(
                current_year, 0
            )
            current_year_participation_learn = yearly_participation_hours_learnserve.get(
                current_year, 0
            )
            current_year_organized = yearly_organized_hours.get(current_year, 0)
            current_year_hours_total = (
                current_year_participation_vol
                + current_year_participation_learn
                + current_year_organized
            )

            # Update VolunteerProfile
            profile_fields_to_update = []

            if volunteer.current_year_hours != current_year_hours_total:
                volunteer.current_year_hours = current_year_hours_total
                profile_fields_to_update.append("current_year_hours")

            if volunteer.total_volunteer_hours != total_volunteer_hours_all_time:
                volunteer.total_volunteer_hours = total_volunteer_hours_all_time
                profile_fields_to_update.append("total_volunteer_hours")

            # Calculate strict total opportunities for VolunteerProfile (Completed + Attended)
            strict_vol_count = (
                VolunteerOpportunity.objects.filter(
                    registrations__user=user,
                    opportunity_status="completed",
                    registrations__attendances__is_attended=True,
                    is_deleted=False,
                )
                .distinct()
                .count()
            )

            strict_learn_count = (
                LearnServeOpportunity.objects.filter(
                    learn_serve_registrations__user=user,
                    opportunity_status="completed",
                    learn_serve_registrations__is_attended=True,
                    is_deleted=False,
                )
                .distinct()
                .count()
            )

            strict_total_opportunities = strict_vol_count + strict_learn_count

            if volunteer.total_opportunities != strict_total_opportunities:
                volunteer.total_opportunities = strict_total_opportunities
                profile_fields_to_update.append("total_opportunities")

            if volunteer.opportunities_organized != all_time_organized:
                volunteer.opportunities_organized = all_time_organized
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

            # Get organized opportunities
            vol_opps = VolunteerOpportunity.objects.filter(
                created_by=user,
                registrations__attendances__is_attended=True,
            ).distinct()

            learn_opps = LearnServeOpportunity.objects.filter(created_by=user).distinct()
            learn_with_attendance = learn_opps.filter(
                _learning_type__value_en__in=["Course", "Internship"],
                learn_serve_registrations__is_attended=True,
            )
            learn_without_attendance = learn_opps.exclude(
                _learning_type__value_en__in=["Course", "Internship"]
            )

            # Calculate organized opportunity counts with consultation logic
            vol_count = vol_opps.count()
            learn_count_with_attendance = learn_with_attendance.count()

            # Count other LearnServe opportunities (including consultations with assignment check)
            learn_count_other = 0
            for opp in learn_without_attendance:
                should_count = True

                # Special logic for Consultations - only count if has assignments
                if opp._learning_type and opp._learning_type.value_en == "Consultation":
                    has_assignments = LearnServeOpportunityAssignment.objects.filter(
                        registration__opportunity=opp,
                        time_slot__isnull=False,
                        is_deleted=False,
                    ).exists()
                    should_count = has_assignments
                # For other types (not Course/Internship/Consultation) - only count if has registrations
                else:
                    has_registrations = opp.learn_serve_registrations.filter(
                        is_deleted=False
                    ).exists()
                    should_count = has_registrations

                if should_count:
                    learn_count_other += 1

            learn_count = learn_count_with_attendance + learn_count_other

            # Calculate organization hours
            total_org_hours = 0
            all_org_opps = (
                list(vol_opps) + list(learn_with_attendance) + list(learn_without_attendance)
            )

            for opp in all_org_opps:
                if not opp.start_date or not opp.end_date:
                    continue

                # VolunteerOpportunity - skip if no attendance
                if isinstance(opp, VolunteerOpportunity):
                    if not opp.registrations.filter(attendances__is_attended=True).exists():
                        continue

                # LearnServeOpportunity - handle different types
                if isinstance(opp, LearnServeOpportunity):
                    if opp._learning_type and opp._learning_type.value_en in [
                        "Course",
                        "Internship",
                    ]:
                        if not opp.learn_serve_registrations.filter(is_attended=True).exists():
                            continue

                    if opp._learning_type and opp._learning_type.value_en == "Consultation":
                        for slot in opp.time_slots.all():
                            # Only count slots that have at least one assignment
                            if (
                                slot.start_time
                                and slot.end_time
                                and LearnServeOpportunityAssignment.objects.filter(
                                    time_slot=slot, is_deleted=False
                                ).exists()
                            ):
                                total_org_hours += (
                                    datetime.combine(date.min, slot.end_time)
                                    - datetime.combine(date.min, slot.start_time)
                                ).total_seconds() / 3600
                        continue

                    # For other LearnServe types - only count if has registrations
                    elif isinstance(opp, LearnServeOpportunity):
                        if not opp.learn_serve_registrations.filter(is_deleted=False).exists():
                            continue

                # Default hours calculation
                days_diff = (opp.end_date - opp.start_date).days + 1
                start_time = getattr(opp, "start_time", None)
                end_time = getattr(opp, "end_time", None)
                hours_diff = 0

                if start_time and end_time:
                    hours_diff = (
                        datetime.combine(date.min, end_time)
                        - datetime.combine(date.min, start_time)
                    ).total_seconds() / 3600

                total_org_hours += days_diff * hours_diff if hours_diff else days_diff * 24

            # Update OrganizationStatistics
            org_stats, _ = OrganizationStatistics.objects.get_or_create(
                user=user, year=current_year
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
