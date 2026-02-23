from __future__ import annotations

import logging
from datetime import date
from datetime import datetime
from datetime import timedelta

from django.db import transaction
from django.db.models import Count
from django.db.models import Q
from django.db.models import Sum
from django.utils import timezone

from apps.authentication.models import CustomUser
from apps.base.models import MasterChoice
from apps.opportunity.models import LearnServeOpportunity
from apps.opportunity.models import OpportunitySponsorImage
from apps.opportunity.models import VolunteerOpportunity
from apps.opportunity.models import VolunteerOpportunityAttendance
from apps.opportunity.models import VolunteerOpportunityRegistration
from apps.organizationprofile.models import OrganizationProfile
from apps.organizationprofile.models import OrganizationStatistics
from apps.volunteerprofile.models import Badge
from apps.volunteerprofile.models import VolunteerProfile
from apps.volunteerprofile.models import VolunteerStatistics

logger = logging.getLogger(__name__)


class SyncService:
    @staticmethod
    def get_badge_for_hours(total_hours):
        """
        Returns the correct Badge instance for the given total_hours.
        Ensures highest eligible badge is selected if multiple match.
        """
        if total_hours is None or total_hours < 0:
            return None

        eligible_badges = (
            Badge.objects.filter(min_hours__lte=total_hours)
            .filter(Q(max_hours__isnull=True) | Q(max_hours__gte=total_hours))
            .order_by("min_hours")
        )

        return eligible_badges.last()

    @staticmethod
    def sync_volunteer(user_id):
        """
        Sync statistics for a single volunteer.
        Logic preserved from apps.volunteerprofile.tasks.update_all_statistics
        """
        try:
            volunteer = VolunteerProfile.objects.get(user_id=user_id)
            user = volunteer.user
            now = timezone.now()
            current_year = now.year

            # ============ PARTICIPATION STATISTICS ============
            monthly_participation_hours_volunteer = {}

            volunteer_attendances = VolunteerOpportunityAttendance.objects.filter(
                registration__user=user,
                is_attended=True,
                is_deleted=False,
                registration__is_deleted=False,
                registration__opportunity__is_deleted=False,
            ).select_related("registration__opportunity")

            # Process attendances to group by month
            for att in volunteer_attendances:
                if att.attended_date:
                    y = att.attended_date.year
                    m = att.attended_date.month
                    monthly_participation_hours_volunteer[
                        (y, m)
                    ] = monthly_participation_hours_volunteer.get((y, m), 0) + (
                        att.total_hours or 0
                    )

            # Update monthly VolunteerStatistics
            all_month_keys = set()
            for (y, m), total_hours_month in monthly_participation_hours_volunteer.items():
                all_month_keys.add((y, m))

                # Count distinct opportunities for this month/year
                total_participation_opps_month = (
                    VolunteerOpportunity.objects.filter(
                        registrations__user=user,
                        registrations__attendances__is_attended=True,
                        registrations__attendances__attended_date__year=y,
                        registrations__attendances__attended_date__month=m,
                        registrations__is_deleted=False,
                        registrations__attendances__is_deleted=False,
                        is_deleted=False,
                    )
                    .distinct()
                    .count()
                )

                stats_m, _ = VolunteerStatistics.objects.get_or_create(
                    user=user, year=y, month=m
                )
                stats_m.volunteer_hours = total_hours_month
                stats_m.opportunities_participated = total_participation_opps_month
                stats_m.save()

            # Clear stale monthly statistics
            existing_months = VolunteerStatistics.objects.filter(
                user=user, month__isnull=False
            ).values_list("year", "month")
            stale_keys = set(existing_months) - all_month_keys
            for ey, em in stale_keys:
                VolunteerStatistics.objects.filter(user=user, year=ey, month=em).update(
                    volunteer_hours=0, opportunities_participated=0
                )

            # Update VolunteerProfile totals
            total_volunteer_hours_all_time = (
                VolunteerStatistics.objects.filter(user=user, month__isnull=False).aggregate(
                    total=Sum("volunteer_hours")
                )["total"]
                or 0
            )

            current_year_hours_total = 0
            for (y, m), hrs in monthly_participation_hours_volunteer.items():
                if y == current_year:
                    current_year_hours_total += hrs

            strict_total_opportunities = (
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

            volunteer.current_year_hours = current_year_hours_total
            volunteer.total_volunteer_hours = total_volunteer_hours_all_time
            volunteer.total_opportunities = strict_total_opportunities

            # Sync Badge as well
            eligible_badge = SyncService.get_badge_for_hours(current_year_hours_total)
            volunteer.current_badge = eligible_badge

            volunteer.save()

            # Ensure year-level summaries and set year-level badges
            involved_years = {y for (y, m) in all_month_keys} | set(
                VolunteerStatistics.objects.filter(user=user).values_list("year", flat=True)
            )
            for y in involved_years:
                agg = VolunteerStatistics.objects.filter(
                    user=user, year=y, month__isnull=False
                ).aggregate(
                    total_hours=Sum("volunteer_hours"),
                    total_opps=Sum("opportunities_participated"),
                )
                total_hours = agg.get("total_hours") or 0
                total_opps = agg.get("total_opps") or 0

                year_badge = SyncService.get_badge_for_hours(total_hours)

                year_stats, _ = VolunteerStatistics.objects.get_or_create(
                    user=user, year=y, month=None
                )
                year_stats.volunteer_hours = total_hours
                year_stats.opportunities_participated = total_opps
                year_stats.badge = year_badge
                year_stats.save()

            return True
        except VolunteerProfile.DoesNotExist:
            return False
        except Exception as e:
            logger.error(f"Error in SyncService.sync_volunteer for user {user_id}: {str(e)}")
            return False

    @staticmethod
    def sync_organization(user_id):
        """
        Sync statistics for a single organization.
        Logic preserved from apps.volunteerprofile.tasks.update_all_statistics
        """
        try:
            org_profile = OrganizationProfile.objects.get(user_id=user_id)
            user = org_profile.user
            now = timezone.now()
            current_year = now.year

            vol_counts = {}
            learn_counts = {}
            org_hours = {}
            sponsored_counts = {}

            # Volunteer opportunities (Completed with attendees)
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
            )

            for opp in vol_opps:
                y, m = opp.end_date.year, opp.end_date.month
                vol_counts[(y, m)] = vol_counts.get((y, m), 0) + 1

            # Total hours for volunteer opportunities (Completed or not)
            all_vol_opps = VolunteerOpportunity.objects.filter(
                created_by=user, end_date__isnull=False, is_deleted=False
            )
            for opp in all_vol_opps:
                y, m = opp.end_date.year, opp.end_date.month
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

            # LearnServe opportunities (Course/Internship + Completed + Attendees)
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
            )

            for opp in learn_opps:
                y, m = opp.end_date.year, opp.end_date.month
                learn_counts[(y, m)] = learn_counts.get((y, m), 0) + 1

            # Sponsored Count
            sponsored_imgs = OpportunitySponsorImage.objects.filter(
                organization__user=user, is_deleted=False
            )
            for img in sponsored_imgs:
                opp = getattr(img, "volunteer_opportunity", None) or getattr(
                    img, "learn_serve_opportunity", None
                )
                if (
                    opp
                    and not opp.is_deleted
                    and opp.end_date
                    and opp.opportunity_status == "completed"
                ):
                    y, m = opp.end_date.year, opp.end_date.month
                    sponsored_counts[(y, m)] = sponsored_counts.get((y, m), 0) + 1

            # Update OrganizationStatistics
            all_month_keys = (
                set(vol_counts.keys())
                | set(learn_counts.keys())
                | set(org_hours.keys())
                | set(sponsored_counts.keys())
            )
            for y, m in all_month_keys:
                stats, _ = OrganizationStatistics.objects.get_or_create(
                    user=user, year=y, month=m
                )
                stats.vol_opportunity_organized = vol_counts.get((y, m), 0)
                stats.learn_opportunity_organized = learn_counts.get((y, m), 0)
                stats.organization_hours = org_hours.get((y, m), 0)
                stats.sponsored = sponsored_counts.get((y, m), 0)
                stats.save()

            # Ensure year-level rows and badges
            involved_years = {y for (y, m) in all_month_keys} | set(
                OrganizationStatistics.objects.filter(user=user).values_list("year", flat=True)
            )
            for y in involved_years:
                agg = OrganizationStatistics.objects.filter(
                    user=user, year=y, month__isnull=False
                ).aggregate(
                    total_vol=Sum("vol_opportunity_organized"),
                    total_learn=Sum("learn_opportunity_organized"),
                    total_hours=Sum("organization_hours"),
                    total_sponsored=Sum("sponsored"),
                )

                vol_count = agg.get("total_vol") or 0
                ls_count = agg.get("total_learn") or 0
                sponsored_count = agg.get("total_sponsored") or 0
                total_impact = vol_count + ls_count + sponsored_count

                year_badge = SyncService.get_badge_for_hours(total_impact)

                year_stats, _ = OrganizationStatistics.objects.get_or_create(
                    user=user, year=y, month=None
                )
                year_stats.vol_opportunity_organized = vol_count
                year_stats.learn_opportunity_organized = ls_count
                year_stats.organization_hours = agg.get("total_hours") or 0
                year_stats.sponsored = sponsored_count
                year_stats.badge = year_badge
                year_stats.save()

                # Update current badge if current year
                if y == current_year:
                    user.badge = year_badge
                    user.save(update_fields=["badge"])

            return True
        except OrganizationProfile.DoesNotExist:
            return False
        except Exception as e:
            logger.error(
                f"Error in SyncService.sync_organization for user {user_id}: {str(e)}"
            )
            return False
