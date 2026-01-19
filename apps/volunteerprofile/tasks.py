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
    updated_volunteer_profiles = 0
    updated_volunteer_statistics = 0
    updated_org_statistics = 0

    # Process all volunteer profiles
    for volunteer in VolunteerProfile.objects.select_related("user").all():
        try:
            user = volunteer.user

            # ============ PARTICIPATION STATISTICS ============

            # Monthly breakdowns (year, month) -> values
            monthly_participation_hours_volunteer = {}
            # Track opportunities by END_DATE to count each opportunity once in completion year/month
            monthly_participation_opps_volunteer = {}

            # --- VolunteerOpportunity attendance processing ---
            volunteer_attendances = VolunteerOpportunityAttendance.objects.filter(
                registration__user=user,
                is_attended=True,
                is_deleted=False,
                registration__is_deleted=False,
                registration__opportunity__is_deleted=False,
            ).select_related("registration__opportunity")

            # First pass: group attendances by opportunity to detect multi-year participation
            opp_attendance_map = {}  # opp_id -> list of (attended_date, total_hours, opp)
            for att in volunteer_attendances:
                opp = att.registration.opportunity
                if not opp:
                    continue
                if opp.id not in opp_attendance_map:
                    opp_attendance_map[opp.id] = []
                opp_attendance_map[opp.id].append(
                    (att.attended_date, att.total_hours or 0, opp)
                )

            # Second pass: process each opportunity and decide attribution logic
            for opp_id, attendances in opp_attendance_map.items():
                opp = attendances[0][2]  # Get opportunity from first attendance

                # Collect all attended dates and check if they span multiple months
                attended_year_months = set()
                for attended_date, _, _ in attendances:
                    if attended_date:
                        attended_year_months.add((attended_date.year, attended_date.month))

                # Check if user attended across multiple months (same year or different years)
                spans_multiple_months = len(attended_year_months) > 1

                # Process hours for each attendance
                for attended_date, total_hours, _ in attendances:
                    if attended_date:
                        y = attended_date.year
                        m = attended_date.month
                        monthly_participation_hours_volunteer[(y, m)] = (
                            monthly_participation_hours_volunteer.get((y, m), 0) + total_hours
                        )
                    elif getattr(opp, "start_date", None) and getattr(opp, "end_date", None):
                        # Fallback: split hours across opportunity window
                        days = (opp.end_date - opp.start_date).days + 1
                        if days <= 0:
                            days = 1
                        if total_hours and total_hours > 0:
                            per_day = total_hours / days
                        else:
                            if getattr(opp, "start_time", None) and getattr(
                                opp, "end_time", None
                            ):
                                per_day = (
                                    datetime.combine(date.min, opp.end_time)
                                    - datetime.combine(date.min, opp.start_time)
                                ).total_seconds() / 3600
                            else:
                                per_day = 8
                        for d in range(days):
                            day = opp.start_date + timedelta(days=d)
                            y = day.year
                            m = day.month
                            monthly_participation_hours_volunteer[(y, m)] = (
                                monthly_participation_hours_volunteer.get((y, m), 0) + per_day
                            )

                # OPPORTUNITY COUNT: Count unique attended opportunities (regardless of completion status)
                # If attended across multiple months: count at end_date only
                # If attended in single month: count at attended month
                if spans_multiple_months and getattr(opp, "end_date", None):
                    # Multi-month attendance: count at end_date only
                    ey = opp.end_date.year
                    em = opp.end_date.month
                    monthly_participation_opps_volunteer.setdefault((ey, em), set()).add(
                        opp_id
                    )
                else:
                    # Single-month or single-day attendance: count at each attended month
                    for attended_date, _, _ in attendances:
                        if attended_date:
                            y = attended_date.year
                            m = attended_date.month
                            monthly_participation_opps_volunteer.setdefault((y, m), set()).add(
                                opp_id
                            )
                        elif getattr(opp, "end_date", None):
                            # Fallback to end_date if no attended_date
                            ey = opp.end_date.year
                            em = opp.end_date.month
                            monthly_participation_opps_volunteer.setdefault(
                                (ey, em), set()
                            ).add(opp_id)
                            break  # Only add once

            # --- LearnServe participation (split across days) ---
            # NOTE: Client requested to exclude Learn & Share from volunteer statistics
            # Learn & Share participants get certificates but NO volunteer hours/opportunities count
            # Keeping code commented for potential future requirements
            monthly_participation_hours_learnserve = {}  # noqa
            monthly_participation_opps_learnserve = {}  # noqa

            # learn_regs = LearnServeOpportunityRegistration.objects.filter(
            #     user=user,
            #     is_deleted=False,
            #     opportunity__is_deleted=False,
            # ).select_related("opportunity")

            # for reg in learn_regs:
            #     opp = reg.opportunity
            #     if not opp or not opp.start_date or not opp.end_date:
            #         continue

            #     # Only Course and Internship contribute to LearnServe hours
            #     if not (
            #         opp._learning_type
            #         and opp._learning_type.value_en in ["Course", "Internship"]
            #     ):
            #         continue
            #     if not reg.is_attended:
            #         continue

            #     days_diff = (opp.end_date - opp.start_date).days + 1
            #     if days_diff <= 0:
            #         days_diff = 1

            #     if getattr(opp, "start_time", None) and getattr(opp, "end_time", None):
            #         try:
            #             hours_per_day = (
            #                 datetime.combine(date.min, opp.end_time)
            #                 - datetime.combine(date.min, opp.start_time)
            #             ).total_seconds() / 3600
            #         except Exception:
            #             hours_per_day = 8
            #     else:
            #         hours_per_day = 8

            #     # HOURS: Distribute per-day hours for each attended registration
            #     for d in range(days_diff):
            #         day = opp.start_date + timedelta(days=d)
            #         y = day.year
            #         m = day.month
            #         monthly_participation_hours_learnserve[(y, m)] = (
            #             monthly_participation_hours_learnserve.get((y, m), 0) + hours_per_day
            #         )

            #     # OPPORTUNITY COUNT: attribute by end_date only (once per opportunity)
            #     ey = opp.end_date.year
            #     em = opp.end_date.month
            #     monthly_participation_opps_learnserve.setdefault((ey, em), set()).add(opp.id)

            # ============ UPDATE VOLUNTEER STATISTICS (MONTHLY) ============
            # NOTE: Only volunteer opportunities count, Learn & Share excluded per client request
            all_month_keys = set(monthly_participation_hours_volunteer.keys())
            # Removed: | set(monthly_participation_hours_learnserve.keys())

            for y, m in all_month_keys:
                participation_hours_vol_m = monthly_participation_hours_volunteer.get(
                    (y, m), 0
                )
                # Learn & Share hours excluded
                # participation_hours_learn_m = monthly_participation_hours_learnserve.get(
                #     (y, m), 0
                # )
                total_hours_month = participation_hours_vol_m  # + participation_hours_learn_m

                participation_opps_vol_m = len(
                    monthly_participation_opps_volunteer.get((y, m), set())
                )
                # Learn & Share opportunities excluded
                # participation_opps_learn_m = len(
                #     monthly_participation_opps_learnserve.get((y, m), set())
                # )
                total_participation_opps_month = (
                    participation_opps_vol_m  # + participation_opps_learn_m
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

            # Clear any existing monthly VolunteerStatistics rows that are no longer
            # represented in the computed monthly participation data (deleted attendances)
            try:
                existing_keys = set(
                    VolunteerStatistics.objects.filter(
                        user=user, month__isnull=False
                    ).values_list("year", "month")
                )
                stale_keys = existing_keys - all_month_keys
                for ey, em in stale_keys:
                    try:
                        stale = VolunteerStatistics.objects.get(user=user, year=ey, month=em)
                        changed = False
                        if stale.volunteer_hours != 0:
                            stale.volunteer_hours = 0
                            changed = True
                        if stale.opportunities_participated != 0:
                            stale.opportunities_participated = 0
                            changed = True
                        if changed:
                            stale.save(
                                update_fields=[
                                    f
                                    for f in ["volunteer_hours", "opportunities_participated"]
                                    if getattr(stale, f) is not None
                                ]
                            )
                            updated_volunteer_statistics += 1
                    except VolunteerStatistics.DoesNotExist:
                        continue
            except Exception as e:
                logger.error(
                    f"Error clearing stale monthly VolunteerStatistics for user {user.id}: {e}"
                )

            # ============ UPDATE VOLUNTEER PROFILE ============

            # Calculate totals from VolunteerStatistics (monthly records only)
            total_volunteer_hours_all_time = (
                VolunteerStatistics.objects.filter(user=user, month__isnull=False).aggregate(
                    total=Sum("volunteer_hours")
                )["total"]
                or 0
            )

            # Current year hours: sum monthly dict entries for current_year
            # NOTE: Only volunteer hours count, Learn & Share excluded
            current_year_hours_total = 0
            for (y, m), hrs in list(monthly_participation_hours_volunteer.items()):
                if y == current_year:
                    current_year_hours_total += hrs
            # Learn & Share excluded per client request
            # for (y, m), hrs in list(monthly_participation_hours_learnserve.items()):
            #     if y == current_year:
            #         current_year_hours_total += hrs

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
        else:
            # After successful volunteer processing, ensure year-level summaries exist
            try:
                # Years present in monthly data for this user
                # NOTE: Only volunteer opportunities, Learn & Share excluded
                monthly_years = {
                    y for (y, m) in list(monthly_participation_hours_volunteer.keys())
                }
                # Removed: | {y for (y, m) in list(monthly_participation_hours_learnserve.keys())}

                # Also include any existing yearly rows so we don't miss them
                existing_years = set(
                    VolunteerStatistics.objects.filter(user=user).values_list(
                        "year", flat=True
                    )
                )

                years_to_ensure = monthly_years | existing_years

                for y in years_to_ensure:
                    # Aggregate from monthly rows (month IS NOT NULL) - sum both hours AND opportunities
                    agg = VolunteerStatistics.objects.filter(
                        user=user, year=y, month__isnull=False
                    ).aggregate(
                        total_hours=Sum("volunteer_hours"),
                        total_opps=Sum("opportunities_participated"),
                    )
                    total_hours = agg.get("total_hours") or 0
                    total_opps = agg.get("total_opps") or 0

                    year_stats, created = VolunteerStatistics.objects.get_or_create(
                        user=user,
                        year=y,
                        month=None,
                        defaults={
                            "volunteer_hours": total_hours,
                            "opportunities_participated": total_opps,
                        },
                    )

                    # Always ensure the totals are up-to-date (do not overwrite badge)
                    changed = False
                    if year_stats.volunteer_hours != total_hours:
                        year_stats.volunteer_hours = total_hours
                        changed = True
                    if year_stats.opportunities_participated != total_opps:
                        year_stats.opportunities_participated = total_opps
                        changed = True
                    if changed:
                        year_stats.save(
                            update_fields=[
                                f
                                for f in ["volunteer_hours", "opportunities_participated"]
                                if getattr(year_stats, f) is not None
                            ]
                        )
            except Exception as e:
                logger.error(
                    f"Error creating year-level VolunteerStatistics for user {user.id}: {e}"
                )

    # ============ UPDATE ORGANIZATION STATISTICS ============

    for org_profile in OrganizationProfile.objects.select_related("user").all():
        try:
            user = org_profile.user

            # Aggregate counts/hours by (year, month) using opportunity end_date
            vol_counts = {}
            learn_counts = {}
            org_hours = {}
            sponsored_counts = {}

            # Volunteer opportunities: group by end_date's year/month (only COMPLETED with at least 1 attended volunteer)
            vol_opps = (
                VolunteerOpportunity.objects.filter(
                    created_by=user,
                    end_date__isnull=False,
                    opportunity_status="completed",
                    is_deleted=False,
                )
                .annotate(
                    attended_count=Count(
                        "registrations__attendances",
                        filter=Q(
                            registrations__attendances__is_attended=True,
                            registrations__attendances__is_deleted=False,
                            registrations__is_deleted=False,
                        ),
                    )
                )
                .filter(attended_count__gt=0)
                .distinct()
            )

            for opp in vol_opps:
                if not opp.end_date:
                    continue
                y = opp.end_date.year
                m = opp.end_date.month
                vol_counts[(y, m)] = vol_counts.get((y, m), 0) + 1

            # Sum attendances for volunteer opportunities ONLY (exclude learn-serve)
            all_vol_opps = VolunteerOpportunity.objects.filter(
                created_by=user,
                end_date__isnull=False,
                is_deleted=False,
            ).distinct()

            for opp in all_vol_opps:
                if not opp.end_date:
                    continue
                y = opp.end_date.year
                m = opp.end_date.month

                # Sum attendances for this opportunity
                total_hours_for_opp = (
                    VolunteerOpportunityAttendance.objects.filter(
                        registration__opportunity=opp,
                        is_attended=True,
                        is_deleted=False,
                        registration__is_deleted=False,
                    ).aggregate(total=Sum("total_hours"))["total"]
                    or 0
                )
                org_hours[(y, m)] = org_hours.get((y, m), 0) + total_hours_for_opp

            # LearnServe opportunities: group by end_date's year/month (only COMPLETED with at least 1 attended volunteer)
            # Use annotate to count attended registrations and filter

            learn_opps = (
                LearnServeOpportunity.objects.filter(
                    created_by=user,
                    _learning_type__value_en__in=["Course", "Internship"],
                    end_date__isnull=False,
                    opportunity_status="completed",
                    is_deleted=False,
                )
                .annotate(
                    attended_count=Count(
                        "learn_serve_registrations",
                        filter=Q(
                            learn_serve_registrations__is_attended=True,
                            learn_serve_registrations__is_deleted=False,
                        ),
                    )
                )
                .filter(attended_count__gt=0)
                .distinct()
            )

            for opp in learn_opps:
                if not opp.end_date or not opp.start_date:
                    continue
                y = opp.end_date.year
                m = opp.end_date.month
                learn_counts[(y, m)] = learn_counts.get((y, m), 0) + 1

            # NOTE: organization_hours now ONLY includes volunteer opportunity hours
            # Learn-serve opportunity hours are NO LONGER counted in organization_hours

            # Sponsored images grouped by the related opportunity end date (only COMPLETED)
            sponsor_imgs = OpportunitySponsorImage.objects.filter(
                organization__user=user,
                is_deleted=False,
            )
            for img in sponsor_imgs:
                opp = getattr(img, "volunteer_opportunity", None) or getattr(
                    img, "learn_serve_opportunity", None
                )
                if not opp or opp.is_deleted:
                    continue
                # Only count if opportunity is completed
                if (
                    not getattr(opp, "end_date", None)
                    or getattr(opp, "opportunity_status", None) != "completed"
                ):
                    continue
                y = opp.end_date.year
                m = opp.end_date.month
                sponsored_counts[(y, m)] = sponsored_counts.get((y, m), 0) + 1

            # Create/update OrganizationStatistics for each month-year where we have data
            month_keys = (
                set(vol_counts.keys())
                | set(learn_counts.keys())
                | set(org_hours.keys())
                | set(sponsored_counts.keys())
            )

            for y, m in month_keys:
                stats, _ = OrganizationStatistics.objects.get_or_create(
                    user=user, year=y, month=m
                )
                fields = []
                vol_val = vol_counts.get((y, m), 0)
                learn_val = learn_counts.get((y, m), 0)
                hours_val = org_hours.get((y, m), 0)
                sponsored_val = sponsored_counts.get((y, m), 0)

                if stats.vol_opportunity_organized != vol_val:
                    stats.vol_opportunity_organized = vol_val
                    fields.append("vol_opportunity_organized")
                if stats.learn_opportunity_organized != learn_val:
                    stats.learn_opportunity_organized = learn_val
                    fields.append("learn_opportunity_organized")
                if stats.organization_hours != hours_val:
                    stats.organization_hours = hours_val
                    fields.append("organization_hours")
                if stats.sponsored != sponsored_val:
                    stats.sponsored = sponsored_val
                    fields.append("sponsored")

                if fields:
                    stats.save(update_fields=fields)
                    updated_org_statistics += 1

            # Clear any existing monthly OrganizationStatistics rows that are no longer
            # represented in the computed organization data (deleted opps/attendances/sponsors)
            try:
                existing_org_keys = set(
                    OrganizationStatistics.objects.filter(
                        user=user, month__isnull=False
                    ).values_list("year", "month")
                )
                stale_org_keys = existing_org_keys - month_keys
                for ey, em in stale_org_keys:
                    try:
                        stale = OrganizationStatistics.objects.get(
                            user=user, year=ey, month=em
                        )
                        fields = []
                        if stale.vol_opportunity_organized != 0:
                            stale.vol_opportunity_organized = 0
                            fields.append("vol_opportunity_organized")
                        if stale.learn_opportunity_organized != 0:
                            stale.learn_opportunity_organized = 0
                            fields.append("learn_opportunity_organized")
                        if stale.organization_hours != 0:
                            stale.organization_hours = 0
                            fields.append("organization_hours")
                        if stale.sponsored != 0:
                            stale.sponsored = 0
                            fields.append("sponsored")
                        if fields:
                            stale.save(update_fields=fields)
                            updated_org_statistics += 1
                    except OrganizationStatistics.DoesNotExist:
                        continue
            except Exception as e:
                logger.error(
                    f"Error clearing stale monthly OrganizationStatistics for user {user.id}: {e}"
                )

            # Ensure year-level OrganizationStatistics exist and aggregate monthly data
            try:
                monthly_years_org = {y for (y, m) in month_keys}
                existing_org_years = set(
                    OrganizationStatistics.objects.filter(user=user).values_list(
                        "year", flat=True
                    )
                )
                years_to_ensure_org = monthly_years_org | existing_org_years

                for y in years_to_ensure_org:
                    agg = OrganizationStatistics.objects.filter(
                        user=user, year=y, month__isnull=False
                    ).aggregate(
                        total_hours=Sum("organization_hours"),
                        total_vol=Sum("vol_opportunity_organized"),
                        total_learn=Sum("learn_opportunity_organized"),
                        total_sponsored=Sum("sponsored"),
                    )
                    total_hours = agg.get("total_hours") or 0
                    total_vol = agg.get("total_vol") or 0
                    total_learn = agg.get("total_learn") or 0
                    total_sponsored = agg.get("total_sponsored") or 0

                    year_stats, created = OrganizationStatistics.objects.get_or_create(
                        user=user,
                        year=y,
                        month=None,
                        defaults={
                            "organization_hours": total_hours,
                            "vol_opportunity_organized": total_vol,
                            "learn_opportunity_organized": total_learn,
                            "sponsored": total_sponsored,
                        },
                    )

                    changed = False
                    if year_stats.organization_hours != total_hours:
                        year_stats.organization_hours = total_hours
                        changed = True
                    if year_stats.vol_opportunity_organized != total_vol:
                        year_stats.vol_opportunity_organized = total_vol
                        changed = True
                    if year_stats.learn_opportunity_organized != total_learn:
                        year_stats.learn_opportunity_organized = total_learn
                        changed = True
                    if year_stats.sponsored != total_sponsored:
                        year_stats.sponsored = total_sponsored
                        changed = True

                    if changed:
                        year_stats.save(
                            update_fields=[
                                f
                                for f in [
                                    "organization_hours",
                                    "vol_opportunity_organized",
                                    "learn_opportunity_organized",
                                    "sponsored",
                                ]
                                if getattr(year_stats, f) is not None
                            ]
                        )
            except Exception as e:
                logger.error(
                    f"Error creating year-level OrganizationStatistics for user {user.id}: {e}"
                )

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

    # Determine years to process: union of years present in VolunteerStatistics and OrganizationStatistics
    volunteer_years = set(VolunteerStatistics.objects.values_list("year", flat=True))
    org_years = set(OrganizationStatistics.objects.values_list("year", flat=True))
    years_to_process = sorted(volunteer_years | org_years)

    if not years_to_process:
        years_to_process = [current_year]

    logger.info(f"Processing badges for years: {years_to_process}")

    # -------------------------------
    # Handle individual volunteers for each year
    # -------------------------------
    volunteers = CustomUser.objects.filter(user_type="volunteer").prefetch_related(
        "volunteer_profile", "volunteer_statistics"
    )
    logger.info(f"Found {volunteers.count()} volunteers to process.")

    for year in years_to_process:
        logger.info(f"Processing volunteer badges for year {year}")
        for user in volunteers:
            volunteer_profile = getattr(user, "volunteer_profile", None)
            if not volunteer_profile:
                logger.warning(f"Volunteer {user.id} has no volunteer_profile. Skipping.")
                continue

            # Sum monthly records for this year (exclude year-level rows)
            total_year_hours = (
                user.volunteer_statistics.filter(year=year, month__isnull=False)
                .aggregate(total_hours=Sum("volunteer_hours"))
                .get("total_hours")
                or 0
            )

            eligible_badge = get_badge_for_hours(total_year_hours)

            # For current year, also update user's current badge. For past years, only update year-level record.
            if year == current_year:
                if eligible_badge:
                    user.badge = eligible_badge
                else:
                    user.badge = None
                user.save(update_fields=["badge"]) if user.pk else None

            # Create/update year-level VolunteerStatistics record (month=None)
            year_stats, created = VolunteerStatistics.objects.get_or_create(
                user=user,
                year=year,
                month=None,
                defaults={
                    "volunteer_hours": total_year_hours,
                    "opportunities_participated": 0,
                    "badge": eligible_badge,
                },
            )

            year_stats.volunteer_hours = total_year_hours
            year_stats.badge = eligible_badge
            year_stats.save(update_fields=["volunteer_hours", "badge"])

            action = "Created" if created else "Updated"
            logger.info(
                f"  {action} badge history for {user.email}: '{eligible_badge.name if eligible_badge else 'None'}' for {year} ({total_year_hours} hours)"
            )

    # -------------------------------
    # Handle volunteer teams (opportunities only) for each year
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

        for year in years_to_process:
            logger.info(f"Processing volunteer team badges for year {year}")
            for team in volunteer_teams:
                monthly_stats = team.organization_statistics.filter(
                    year=year, month__isnull=False
                ).aggregate(
                    total_vol=Sum("vol_opportunity_organized"),
                    total_learn=Sum("learn_opportunity_organized"),
                )

                vol_count = monthly_stats.get("total_vol") or 0
                ls_count = monthly_stats.get("total_learn") or 0
                total_opportunities = vol_count + ls_count

                badge = get_badge_for_hours(total_opportunities)

                # Only update team's current badge if processing current year
                if year == current_year:
                    team.badge = badge
                    team.save(update_fields=["badge"]) if team.pk else None

                # Create/update year-level OrganizationStatistics record for badge history
                year_stats, created = OrganizationStatistics.objects.get_or_create(
                    user=team,
                    year=year,
                    month=None,
                    defaults={
                        "organization_hours": 0,
                        "vol_opportunity_organized": vol_count,
                        "learn_opportunity_organized": ls_count,
                        "sponsored": 0,
                        "badge": badge,
                    },
                )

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
                    f"{action} badge history for volunteer team {team.id}: '{badge.name if badge else 'None'}' for {year} ({total_opportunities} opportunities)"
                )

    # -------------------------------
    # Handle organizations (opportunities + sponsors) for each year
    # -------------------------------
    organizations = CustomUser.objects.filter(user_type="organization").prefetch_related(
        "organizer_profile", "organization_statistics"
    )
    logger.info(f"Found {organizations.count()} organizations to process.")

    for year in years_to_process:
        logger.info(f"Processing organization badges for year {year}")
        for org in organizations:
            monthly_stats = org.organization_statistics.filter(
                year=year, month__isnull=False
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

            logger.info(
                f"Processing organization {org.id} ({org.email}): {total_opportunities} opps + {sponsored_count} sponsored = {total_impact} impact in {year}"
            )

            badge = get_badge_for_hours(total_impact)

            # Only update current badge for current year
            if year == current_year:
                org.badge = badge
                org.save(update_fields=["badge"]) if org.pk else None

            # Create or update year-level OrganizationStatistics record for permanent badge history
            year_stats, created = OrganizationStatistics.objects.get_or_create(
                user=org,
                year=year,
                month=None,
                defaults={
                    "organization_hours": 0,
                    "vol_opportunity_organized": vol_count,
                    "learn_opportunity_organized": ls_count,
                    "sponsored": sponsored_count,
                    "badge": badge,
                },
            )

            # ALWAYS update these fields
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

            logger.info(
                f"  ✓ {'Created' if created else 'Updated'} badge history for {org.email}: '{badge.name if badge else 'None'}' for {year} (Impact: {total_impact})"
            )

    logger.info(f"Badge assignment completed for years: {years_to_process}.")
    return f"Badge assignment completed for years: {years_to_process}."
