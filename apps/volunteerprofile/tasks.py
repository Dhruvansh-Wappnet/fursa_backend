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
def update_volunteer_statistics():
    """
    Sync VolunteerProfile and VolunteerStatistics with Volunteer + LearnServe data:
    - VolunteerProfile.current_year_hours = VolunteerStatistics for current year.
    - VolunteerProfile.total_volunteer_hours = sum of all yearly VolunteerStatistics hours.
    - VolunteerProfile.total_opportunities = all distinct opps (Volunteer + LearnServe).
    - VolunteerStatistics per year:
        * volunteer_hours = Volunteer + LearnServe hours
        * opportunities_participated = distinct opp count
    """
    logger.info("Starting Volunteer statistics sync")

    current_year = timezone.now().year
    updated_profiles = 0
    updated_statistics = 0

    for volunteer in VolunteerProfile.objects.select_related("user").all():
        try:
            user = volunteer.user

            # ---------------- VolunteerOpportunity hours/opps ----------------
            volunteer_attendances = VolunteerOpportunityAttendance.objects.filter(
                registration__user=user,
                is_attended=True,
            ).select_related("registration__opportunity")

            yearly_hours_volunteer = {}
            yearly_opps_volunteer = {}

            for att in volunteer_attendances:
                opp = att.registration.opportunity
                if not opp or not opp.start_date or not opp.end_date:
                    continue

                year = att.attended_date.year if att.attended_date else opp.start_date.year

                # Days difference
                days_diff = (opp.end_date - opp.start_date).days + 1

                # Hours per day
                hours_per_day = 24
                if getattr(opp, "start_time", None) and getattr(opp, "end_time", None):
                    hours_per_day = (
                        datetime.combine(date.min, opp.end_time)
                        - datetime.combine(date.min, opp.start_time)
                    ).total_seconds() / 3600

                total_hours = days_diff * hours_per_day

                yearly_hours_volunteer[year] = (
                    yearly_hours_volunteer.get(year, 0) + total_hours
                )
                yearly_opps_volunteer.setdefault(year, set()).add(opp.id)

            all_time_opps_initial = sum(len(opps) for opps in yearly_opps_volunteer.values())

            # ---------------- LearnServe hours/opps ----------------
            yearly_hours_learnserve = {}  # {year: hours}
            yearly_opps_learnserve = {}  # {year: opp_ids}
            learn_distinct_opps_for_user = set()

            learn_regs = LearnServeOpportunityRegistration.objects.filter(
                user=user
            ).select_related("opportunity")

            for reg in learn_regs:
                opp = reg.opportunity
                if not opp or not opp.start_date or not opp.end_date:
                    continue

                year = opp.start_date.year

                # Case 1: Course / Internship → require is_attended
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
                    yearly_hours_learnserve[year] = (
                        yearly_hours_learnserve.get(year, 0) + total_hours
                    )
                    yearly_opps_learnserve.setdefault(year, set()).add(opp.id)
                    learn_distinct_opps_for_user.add(opp.id)

                # Case 2: Consultation → sum slot hours
                elif opp._learning_type and opp._learning_type.value_en == "Consultations":
                    slot_hours_total = 0
                    for slot in opp.time_slots.all():
                        if slot.start_time and slot.end_time:
                            slot_hours_total += (
                                datetime.combine(date.min, slot.end_time)
                                - datetime.combine(date.min, slot.start_time)
                            ).total_seconds() / 3600
                    yearly_hours_learnserve[year] = (
                        yearly_hours_learnserve.get(year, 0) + slot_hours_total
                    )
                    yearly_opps_learnserve.setdefault(year, set()).add(opp.id)
                    learn_distinct_opps_for_user.add(opp.id)

                # Case 3: Other types → count if registration exists
                else:
                    days_diff = (opp.end_date - opp.start_date).days + 1
                    hours_per_day = 24
                    if getattr(opp, "start_time", None) and getattr(opp, "end_time", None):
                        hours_per_day = (
                            datetime.combine(date.min, opp.end_time)
                            - datetime.combine(date.min, opp.start_time)
                        ).total_seconds() / 3600
                    total_hours = days_diff * hours_per_day
                    yearly_hours_learnserve[year] = (
                        yearly_hours_learnserve.get(year, 0) + total_hours
                    )
                    yearly_opps_learnserve.setdefault(year, set()).add(opp.id)
                    learn_distinct_opps_for_user.add(opp.id)

            # ---------------- Total distinct opportunities ----------------
            all_time_opps = all_time_opps_initial + len(learn_distinct_opps_for_user)

            # ---------------- Update VolunteerStatistics ----------------
            stats_years = (
                set(yearly_hours_volunteer.keys())
                | set(yearly_opps_learnserve.keys())
                | set(yearly_opps_volunteer.keys())
                | set(yearly_hours_learnserve.keys())
            )

            for year in stats_years:
                base_opps = len(yearly_opps_volunteer.get(year, set()))
                year_opps = base_opps + len(yearly_opps_learnserve.get(year, set()))

                stats, _ = VolunteerStatistics.objects.get_or_create(user=user, year=year)

                total_hours = yearly_hours_volunteer.get(
                    year, 0
                ) + yearly_hours_learnserve.get(year, 0)

                fields_to_update = []
                if stats.volunteer_hours != total_hours:
                    stats.volunteer_hours = total_hours
                    fields_to_update.append("volunteer_hours")
                if stats.opportunities_participated != year_opps:
                    stats.opportunities_participated = year_opps
                    fields_to_update.append("opportunities_participated")

                if fields_to_update:
                    stats.save(update_fields=fields_to_update)
                    updated_statistics += 1

            # ---------------- Update VolunteerProfile ----------------
            total_volunteer_hours = (
                VolunteerStatistics.objects.filter(user=user).aggregate(
                    total=Sum("volunteer_hours")
                )["total"]
                or 0
            )
            current_year_hours = yearly_hours_volunteer.get(
                current_year, 0
            ) + yearly_hours_learnserve.get(current_year, 0)

            fields_to_update = []
            if volunteer.current_year_hours != current_year_hours:
                volunteer.current_year_hours = current_year_hours
                fields_to_update.append("current_year_hours")
            if volunteer.total_volunteer_hours != total_volunteer_hours:
                volunteer.total_volunteer_hours = total_volunteer_hours
                fields_to_update.append("total_volunteer_hours")
            if volunteer.total_opportunities != all_time_opps:
                volunteer.total_opportunities = all_time_opps
                fields_to_update.append("total_opportunities")

            if fields_to_update:
                volunteer.save(update_fields=fields_to_update)
                updated_profiles += 1

        except Exception as e:
            logger.error(f"Error syncing VolunteerProfile {volunteer.id}: {str(e)}")

    logger.info(
        f"Volunteer statistics sync completed: "
        f"{updated_profiles} profiles updated, {updated_statistics} yearly stats updated"
    )
    return (
        f"Volunteer statistics sync completed: "
        f"{updated_profiles} profiles updated, {updated_statistics} yearly stats updated"
    )


@shared_task
def update_organized_statistics():
    """
    Sync Organized statistics for volunteers and organizers.

    Volunteer side:
      - VolunteerProfile.opportunities_organized (all-time organized count)
      - VolunteerStatistics.opportunities_organized (yearly count)
      - VolunteerStatistics.volunteer_hours (per-year hours)
      - VolunteerProfile.total_volunteer_hours (sum of all yearly volunteer_hours)

    Organizer side:
      - OrganizationStatistics:
          * vol_opportunity_organized
          * learn_opportunity_organized
          * organization_hours (per-year hours)
    """
    logger.info("Starting Organized statistics sync")

    current_year = timezone.now().year
    updated_volunteers = 0
    updated_org_statistics = 0

    # --- Volunteer side ---
    for volunteer in VolunteerProfile.objects.select_related("user").all():
        try:
            user = volunteer.user

            # Volunteer Opportunities organized with attendance
            vol_organized = VolunteerOpportunity.objects.filter(
                created_by=user,
                registrations__attendances__is_attended=True,
            ).distinct()

            # Learn Serve Opportunities organized
            learn_organized = LearnServeOpportunity.objects.filter(created_by=user).distinct()

            # Split learn-serve by type
            learn_with_attendance = learn_organized.filter(
                _learning_type__value_en__in=["Course", "Internship"],
                learn_serve_registrations__is_attended=True,
            )
            learn_without_attendance = learn_organized.exclude(
                _learning_type__value_en__in=["Course", "Internship"]
            )

            # Update all-time organized count
            all_time_organized = (
                vol_organized.count()
                + learn_with_attendance.count()
                + learn_without_attendance.count()
            )
            if volunteer.opportunities_organized != all_time_organized:
                volunteer.opportunities_organized = all_time_organized
                volunteer.save(update_fields=["opportunities_organized"])
                updated_volunteers += 1

            # Yearly breakdown counts
            yearly_counts = {}
            for row in vol_organized.values("start_date__year").annotate(
                count=Count("id", distinct=True)
            ):
                yearly_counts[row["start_date__year"]] = (
                    yearly_counts.get(row["start_date__year"], 0) + row["count"]
                )
            for row in learn_with_attendance.values("start_date__year").annotate(
                count=Count("id", distinct=True)
            ):
                yearly_counts[row["start_date__year"]] = (
                    yearly_counts.get(row["start_date__year"], 0) + row["count"]
                )
            for row in learn_without_attendance.values("start_date__year").annotate(
                count=Count("id", distinct=True)
            ):
                yearly_counts[row["start_date__year"]] = (
                    yearly_counts.get(row["start_date__year"], 0) + row["count"]
                )

            # Calculate yearly volunteer_hours and update VolunteerStatistics
            yearly_hours = {}

            for opp in (
                list(vol_organized)
                + list(learn_with_attendance)
                + list(learn_without_attendance)
            ):
                year = opp.start_date.year

                # VolunteerOpportunity → skip if no attendance
                if isinstance(opp, VolunteerOpportunity):
                    if not opp.registrations.filter(attendances__is_attended=True).exists():
                        continue

                # LearnServeOpportunity → handle Course/Internship/Consultation
                if isinstance(opp, LearnServeOpportunity):
                    if opp._learning_type and opp._learning_type.value_en in [
                        "Course",
                        "Internship",
                    ]:
                        if not opp.learn_serve_registrations.filter(is_attended=True).exists():
                            continue

                    if opp._learning_type and opp._learning_type.value_en == "Consultations":
                        for slot in opp.time_slots.all():
                            if slot.start_time and slot.end_time:
                                yearly_hours[year] = (
                                    yearly_hours.get(year, 0)
                                    + (
                                        datetime.combine(date.min, slot.end_time)
                                        - datetime.combine(date.min, slot.start_time)
                                    ).total_seconds()
                                    / 3600
                                )
                        continue  # skip default calculation

                # Default hours calculation (start_date/end_date + time)
                days_diff = (opp.end_date - opp.start_date).days + 1
                start_time = getattr(opp, "start_time", None)
                end_time = getattr(opp, "end_time", None)
                hours_diff = 0
                if start_time and end_time:
                    hours_diff = (
                        datetime.combine(date.min, end_time)
                        - datetime.combine(date.min, start_time)
                    ).total_seconds() / 3600
                yearly_hours[year] = yearly_hours.get(year, 0) + (
                    days_diff * hours_diff if hours_diff else days_diff * 24
                )

            # Save yearly statistics
            for year, organized_count in yearly_counts.items():
                stats, _ = VolunteerStatistics.objects.get_or_create(user=user, year=year)
                fields_to_update = []

                if (
                    hasattr(stats, "opportunities_organized")
                    and stats.opportunities_organized != organized_count
                ):
                    stats.opportunities_organized = organized_count
                    fields_to_update.append("opportunities_organized")

                if stats.volunteer_hours != yearly_hours.get(year, 0):
                    stats.volunteer_hours = yearly_hours.get(year, 0)
                    fields_to_update.append("volunteer_hours")

                if fields_to_update:
                    stats.save(update_fields=fields_to_update)

            # Update total volunteer hours (sum of all yearly stats)
            total_volunteer_hours = (
                VolunteerStatistics.objects.filter(user=user).aggregate(
                    total=Sum("volunteer_hours")
                )["total"]
                or 0
            )

            if volunteer.total_volunteer_hours != total_volunteer_hours:
                volunteer.total_volunteer_hours = total_volunteer_hours
                volunteer.save(update_fields=["total_volunteer_hours"])

        except Exception as e:
            logger.error(
                f"Error syncing Organized stats for Volunteer {volunteer.id}: {str(e)}"
            )

    # --- Organizer side ---
    for org_profile in OrganizationProfile.objects.select_related("user").all():
        try:
            user = org_profile.user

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

            vol_count = vol_opps.count()
            learn_count = learn_with_attendance.count() + learn_without_attendance.count()

            # Calculate organization hours
            total_hours = 0
            for opp in (
                list(vol_opps) + list(learn_with_attendance) + list(learn_without_attendance)
            ):
                # VolunteerOpportunity
                if isinstance(opp, VolunteerOpportunity):
                    if not opp.registrations.filter(attendances__is_attended=True).exists():
                        continue

                # LearnServeOpportunity
                if isinstance(opp, LearnServeOpportunity):
                    if opp._learning_type and opp._learning_type.value_en in [
                        "Course",
                        "Internship",
                    ]:
                        if not opp.learn_serve_registrations.filter(is_attended=True).exists():
                            continue

                    if opp._learning_type and opp._learning_type.value_en == "Consultations":
                        for slot in opp.time_slots.all():
                            if slot.start_time and slot.end_time:
                                total_hours += (
                                    datetime.combine(date.min, slot.end_time)
                                    - datetime.combine(date.min, slot.start_time)
                                ).total_seconds() / 3600
                        continue

                # Default hours
                days_diff = (opp.end_date - opp.start_date).days + 1
                start_time = getattr(opp, "start_time", None)
                end_time = getattr(opp, "end_time", None)
                hours_diff = 0
                if start_time and end_time:
                    hours_diff = (
                        datetime.combine(date.min, end_time)
                        - datetime.combine(date.min, start_time)
                    ).total_seconds() / 3600
                total_hours += days_diff * hours_diff if hours_diff else days_diff * 24

            # Save organization statistics
            stats, _ = OrganizationStatistics.objects.get_or_create(
                user=user, year=current_year
            )
            fields_to_update = []

            if stats.vol_opportunity_organized != vol_count:
                stats.vol_opportunity_organized = vol_count
                fields_to_update.append("vol_opportunity_organized")

            if stats.learn_opportunity_organized != learn_count:
                stats.learn_opportunity_organized = learn_count
                fields_to_update.append("learn_opportunity_organized")

            if stats.organization_hours != total_hours:
                stats.organization_hours = total_hours
                fields_to_update.append("organization_hours")

            if fields_to_update:
                stats.save(update_fields=fields_to_update)
                updated_org_statistics += 1

        except Exception as e:
            logger.error(f"Error syncing Organization stats for User {user.id}: {str(e)}")

    logger.info(
        f"Organized stats sync completed: {updated_volunteers} volunteer profiles updated, "
        f"{updated_org_statistics} organization stats updated"
    )

    return (
        f"Organized stats sync completed: {updated_volunteers} volunteer profiles updated, "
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
