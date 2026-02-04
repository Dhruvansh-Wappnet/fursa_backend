# from __future__ import annotations
# from celery import shared_task
# from django.db.models import Count, Sum, Window, F
# from django.db.models.functions import DenseRank
# from django.utils import timezone
# from apps.opportunity.models import VolunteerOpportunityRegistration
# from apps.opportunity.constants import OpportunityStatusChoices
# from .models import VolunteerProfile, VolunteerStatistics
# @shared_task
# def update_volunteer_statistics():
#     """Update statistics for all volunteers"""
#     current_year = timezone.now().year
#     # Get all completed opportunities and their registrations
#     registrations = VolunteerOpportunityRegistration.objects.filter(
#         is_deleted=False,
#         opportunity__opportunity_status=OpportunityStatusChoices.COMPLETED
#     ).select_related('opportunity', 'user__volunteer_profile')
#     # Group registrations by volunteer and year
#     volunteer_stats = {}
#     for reg in registrations:
#         year = reg.opportunity.end_date.year
#         volunteer = reg.user.volunteer_profile
#         if not volunteer:
#             continue
#         key = (volunteer.id, year)
#         if key not in volunteer_stats:
#             volunteer_stats[key] = {
#                 'volunteer': volunteer,
#                 'year': year,
#                 'volunteer_hours': 0,
#                 'opportunities_participated': 0,
#                 'opportunities_organized': 0
#             }
#         stats = volunteer_stats[key]
#         stats['volunteer_hours'] += reg.opportunity.volunteer_hours_per_day or 0
#         stats['opportunities_participated'] += 1
#         # Count organized opportunities
#         if reg.opportunity.created_by == reg.user:
#             stats['opportunities_organized'] += 1
#     # Update or create statistics records
#     for key, stats in volunteer_stats.items():
#         volunteer_stat, created = VolunteerStatistics.objects.get_or_create(
#             volunteer=stats['volunteer'],
#             year=stats['year'],
#             defaults={
#                 'volunteer_hours': stats['volunteer_hours'],
#                 'opportunities_participated': stats['opportunities_participated'],
#                 'opportunities_organized': stats['opportunities_organized']
#             }
#         )
#         if not created:
#             volunteer_stat.volunteer_hours = stats['volunteer_hours']
#             volunteer_stat.opportunities_participated = stats['opportunities_participated']
#             volunteer_stat.opportunities_organized = stats['opportunities_organized']
#             volunteer_stat.save()
#     # Update rankings for each year
#     years = VolunteerStatistics.objects.values_list('year', flat=True).distinct()
#     for year in years:
#         # Add ranking within each year based on volunteer hours
#         VolunteerStatistics.objects.filter(year=year).annotate(
#             year_rank=Window(
#                 expression=DenseRank(),
#                 order_by=F('volunteer_hours').desc()
#             )
#         ).update(rank=F('year_rank'))
# @shared_task
# def cleanup_old_statistics():
#     """Remove statistics older than 5 years"""
#     cutoff_year = timezone.now().year - 5
#     VolunteerStatistics.objects.filter(year__lt=cutoff_year).delete()
# @shared_task
# def recalculate_badges():
#     """Recalculate badges for all volunteer statistics"""
#     for stat in VolunteerStatistics.objects.all():
#         new_badge = stat.calculate_badge()
#         if new_badge != stat.badge:
#             stat.badge = new_badge
#             stat.save()
from __future__ import annotations


def convert_decimal_hours_to_display(decimal_hours):
    """
    Convert decimal hours to display format (hours.minutes).
    Backend stores: 7.25 (7 hours and 15 minutes in decimal)
    Display format: 7.15 (7 hours and 15 minutes)

    Args:
        decimal_hours: The decimal representation of hours (e.g., 7.25)

    Returns:
        str: The display format (e.g., "7.15")
    """
    if decimal_hours is None:
        return "0.00"

    # Extract the whole hours
    hours = int(decimal_hours)

    # Extract the decimal part and convert to minutes
    decimal_part = decimal_hours - hours
    minutes = round(decimal_part * 60)

    # Format minutes to always be 2 digits
    formatted_minutes = str(minutes).zfill(2)

    # Return in the format "hours.minutes"
    return f"{hours}.{formatted_minutes}"
