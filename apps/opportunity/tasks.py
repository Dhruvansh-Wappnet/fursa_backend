# apps/volunteer/tasks.py
from __future__ import annotations

from datetime import timedelta

from celery import shared_task
from django.utils import timezone

from .constants import OpportunityStatusChoices
from .models import LearnServeOpportunity
from .models import LearnServeOpportunityRegistration
from .models import VolunteerOpportunity
from .models import VolunteerOpportunityRegistration
from apps.authentication.tasks import send_email_task
from apps.event.constants import EventStatusChoices
from apps.event.models import Event
from apps.event.models import EventRegistration
from apps.notification.models import Notification
from apps.notification.models import UserNotification
from apps.organizationprofile.constants import OrganizationStatusChoices

# Volunteer Opportunity Tasks


@shared_task
def update_opportunity_status():
    """Task to update opportunity status based on start and end dates"""
    today = timezone.now().date()

    # Update Volunteer Opportunities
    opportunities = VolunteerOpportunity.objects.all()
    for opp in opportunities:
        if opp.start_date > today:
            new_status = OpportunityStatusChoices.UPCOMING
        elif opp.start_date <= today <= opp.end_date:
            new_status = OpportunityStatusChoices.INPROGRESS
        elif opp.end_date < today:
            new_status = OpportunityStatusChoices.COMPLETED

        if opp.opportunity_status != new_status:
            opp.opportunity_status = new_status
            opp.save()

    # Update LearnServe Opportunities
    learn_serve_opportunities = LearnServeOpportunity.objects.all()
    for opp in learn_serve_opportunities:
        if opp.start_date > today:
            new_status = OpportunityStatusChoices.UPCOMING
        elif opp.start_date <= today <= opp.end_date:
            new_status = OpportunityStatusChoices.INPROGRESS
        elif opp.end_date < today:
            new_status = OpportunityStatusChoices.COMPLETED

        if opp.opportunity_status != new_status:
            opp.opportunity_status = new_status
            opp.save()

    # Update Events
    events = Event.objects.all()
    for event in events:
        if event.start_date > today:
            new_status = EventStatusChoices.UPCOMING
        elif event.start_date <= today <= event.end_date:
            new_status = EventStatusChoices.INPROGRESS
        elif event.end_date < today:
            new_status = EventStatusChoices.COMPLETED

        # We need to save this to a field in the Event model
        # Check if event has event_status attribute, otherwise we need to implement this feature
        if hasattr(event, "event_status") and event.event_status != new_status:
            event.event_status = new_status
            event.save()


@shared_task
def send_three_day_reminder():
    """Task to send reminder 3 days before opportunity/event starts"""
    today = timezone.now().date()
    target_date = today + timedelta(days=3)

    # Volunteer Opportunities
    opportunities = VolunteerOpportunity.objects.filter(
        start_date=target_date, opportunity_status=OpportunityStatusChoices.UPCOMING
    )

    for opp in opportunities:
        registrations = VolunteerOpportunityRegistration.objects.filter(
            opportunity=opp, status=OrganizationStatusChoices.APPROVED
        )

        for reg in registrations:
            # Create notification with both languages
            notification = Notification.objects.create(
                title_en=f"Upcoming Volunteer Opportunity: {opp.title_en}",
                title_ar=f"فرصة تطوعية قادمة: {opp.title_ar}",
                message_en=f"This is a reminder that your volunteer opportunity '{opp.title_en}' starts in 3 days on {opp.start_date}.",
                message_ar=f"هذا تذكير بأن فرصتك التطوعية '{opp.title_ar}' ستبدأ بعد 3 أيام في {opp.start_date}.",
            )
            UserNotification.objects.create(user=reg.user, notification=notification)

            # Send email
            subject = f"Reminder: Upcoming Volunteer Opportunity - {opp.title_en}"
            plain_message = (
                f"Dear {reg.user.get_full_name()},\n\n"
                f"This is a reminder that your volunteer opportunity '{opp.title_en}' starts in 3 days on {opp.start_date}.\n\n"
                f"Best regards,\nVolunteer Team"
            )
            send_email_task.delay(
                subject=subject, plain_message=plain_message, recipient_list=[reg.user.email]
            )

    # LearnServe Opportunities
    learn_serve_opportunities = LearnServeOpportunity.objects.filter(
        start_date=target_date, opportunity_status=OpportunityStatusChoices.UPCOMING
    )

    for opp in learn_serve_opportunities:
        registrations = LearnServeOpportunityRegistration.objects.filter(
            opportunity=opp, status=OrganizationStatusChoices.APPROVED
        )

        for reg in registrations:
            # Create notification with both languages
            notification = Notification.objects.create(
                title_en=f"Upcoming Learn & Serve Opportunity: {opp.title_en}",
                title_ar=f"فرصة تعلم وخدمة قادمة: {opp.title_ar}",
                message_en=f"This is a reminder that your Learn & Serve opportunity '{opp.title_en}' starts in 3 days on {opp.start_date}.",
                message_ar=f"هذا تذكير بأن فرصة التعلم والخدمة الخاصة بك '{opp.title_ar}' ستبدأ بعد 3 أيام في {opp.start_date}.",
            )
            UserNotification.objects.create(user=reg.user, notification=notification)

            # Send email
            subject = f"Reminder: Upcoming Learn & Serve Opportunity - {opp.title_en}"
            plain_message = (
                f"Dear {reg.user.get_full_name()},\n\n"
                f"This is a reminder that your Learn & Serve opportunity '{opp.title_en}' starts in 3 days on {opp.start_date}.\n\n"
                f"Best regards,\nLearn & Serve Team"
            )
            send_email_task.delay(
                subject=subject, plain_message=plain_message, recipient_list=[reg.user.email]
            )

    # Events
    events = Event.objects.filter(
        start_date=target_date, approval_status=OrganizationStatusChoices.APPROVED
    )

    for event in events:
        registrations = EventRegistration.objects.filter(
            event=event, registration_status=OrganizationStatusChoices.APPROVED
        )

        for reg in registrations:
            # Create notification with both languages
            notification = Notification.objects.create(
                title_en=f"Upcoming Event: {event.title_en}",
                title_ar=f"حدث قادم: {event.title_ar}",
                message_en=f"This is a reminder that your event '{event.title_en}' starts in 3 days on {event.start_date}.",
                message_ar=f"هذا تذكير بأن الحدث الخاص بك '{event.title_ar}' سيبدأ بعد 3 أيام في {event.start_date}.",
            )
            UserNotification.objects.create(user=reg.user, notification=notification)

            # Send email
            subject = f"Reminder: Upcoming Event - {event.title_en}"
            plain_message = (
                f"Dear {reg.user.get_full_name()},\n\n"
                f"This is a reminder that your event '{event.title_en}' starts in 3 days on {event.start_date}.\n\n"
                f"Best regards,\nEvent Team"
            )
            send_email_task.delay(
                subject=subject, plain_message=plain_message, recipient_list=[reg.user.email]
            )


@shared_task
def send_day_of_notification():
    """Task to send notification on the day of the opportunity/event"""
    today = timezone.now().date()

    # Volunteer Opportunities
    opportunities = VolunteerOpportunity.objects.filter(
        start_date=today, opportunity_status=OpportunityStatusChoices.INPROGRESS
    )

    for opp in opportunities:
        registrations = VolunteerOpportunityRegistration.objects.filter(
            opportunity=opp, status=OrganizationStatusChoices.APPROVED
        )

        for reg in registrations:
            # Create notification with both languages
            notification = Notification.objects.create(
                title_en=f"Today: Volunteer Opportunity - {opp.title_en}",
                title_ar=f"اليوم: فرصة تطوعية - {opp.title_ar}",
                message_en=f"Your volunteer opportunity '{opp.title_en}' starts today at {opp.start_time}! We look forward to your participation.",
                message_ar=f"فرصتك التطوعية '{opp.title_ar}' تبدأ اليوم في {opp.start_time}! نتطلع إلى مشاركتك.",
            )
            UserNotification.objects.create(user=reg.user, notification=notification)

            # Send email
            subject = f"Today: Volunteer Opportunity - {opp.title_en}"
            plain_message = (
                f"Dear {reg.user.get_full_name()},\n\n"
                f"Your volunteer opportunity '{opp.title_en}' starts today at {opp.start_time}! We look forward to your participation.\n\n"
                f"Best regards,\nVolunteer Team"
            )
            send_email_task.delay(
                subject=subject, plain_message=plain_message, recipient_list=[reg.user.email]
            )

    # LearnServe Opportunities
    learn_serve_opportunities = LearnServeOpportunity.objects.filter(
        start_date=today, opportunity_status=OpportunityStatusChoices.INPROGRESS
    )

    for opp in learn_serve_opportunities:
        registrations = LearnServeOpportunityRegistration.objects.filter(
            opportunity=opp, status=OrganizationStatusChoices.APPROVED
        )

        for reg in registrations:
            # Create notification with both languages
            notification = Notification.objects.create(
                title_en=f"Today: Learn & Serve Opportunity - {opp.title_en}",
                title_ar=f"اليوم: فرصة تعلم وخدمة - {opp.title_ar}",
                message_en=f"Your Learn & Serve opportunity '{opp.title_en}' starts today at {opp.start_time}! We look forward to your participation.",
                message_ar=f"فرصة التعلم والخدمة الخاصة بك '{opp.title_ar}' تبدأ اليوم في {opp.start_time}! نتطلع إلى مشاركتك.",
            )
            UserNotification.objects.create(user=reg.user, notification=notification)

            # Send email
            subject = f"Today: Learn & Serve Opportunity - {opp.title_en}"
            plain_message = (
                f"Dear {reg.user.get_full_name()},\n\n"
                f"Your Learn & Serve opportunity '{opp.title_en}' starts today at {opp.start_time}! We look forward to your participation.\n\n"
                f"Best regards,\nLearn & Serve Team"
            )
            send_email_task.delay(
                subject=subject, plain_message=plain_message, recipient_list=[reg.user.email]
            )

    # Events
    events = Event.objects.filter(
        start_date=today, approval_status=OrganizationStatusChoices.APPROVED
    )

    for event in events:
        registrations = EventRegistration.objects.filter(
            event=event, registration_status=OrganizationStatusChoices.APPROVED
        )

        for reg in registrations:
            # Create notification with both languages
            notification = Notification.objects.create(
                title_en=f"Today: Event - {event.title_en}",
                title_ar=f"اليوم: حدث - {event.title_ar}",
                message_en=f"Your event '{event.title_en}' starts today at {event.start_time}! We look forward to your participation.",
                message_ar=f"الحدث الخاص بك '{event.title_ar}' يبدأ اليوم في {event.start_time}! نتطلع إلى مشاركتك.",
            )
            UserNotification.objects.create(user=reg.user, notification=notification)

            # Send email
            subject = f"Today: Event - {event.title_en}"
            plain_message = (
                f"Dear {reg.user.get_full_name()},\n\n"
                f"Your event '{event.title_en}' starts today at {event.start_time}! We look forward to your participation.\n\n"
                f"Best regards,\nEvent Team"
            )
            send_email_task.delay(
                subject=subject, plain_message=plain_message, recipient_list=[reg.user.email]
            )


@shared_task
def send_completion_notification():
    """Task to send notification after opportunity/event completion"""
    today = timezone.now().date()
    yesterday = today - timedelta(days=1)

    # Volunteer Opportunities
    opportunities = VolunteerOpportunity.objects.filter(
        end_date=yesterday, opportunity_status=OpportunityStatusChoices.COMPLETED
    )

    for opp in opportunities:
        registrations = VolunteerOpportunityRegistration.objects.filter(
            opportunity=opp, status=OrganizationStatusChoices.APPROVED
        )

        for reg in registrations:
            # Create notification with both languages
            notification = Notification.objects.create(
                title_en=f"Thank You: Volunteer Opportunity Completed - {opp.title_en}",
                title_ar=f"شكرًا: اكتملت الفرصة التطوعية - {opp.title_ar}",
                message_en=f"Thank you for participating in '{opp.title_en}' which completed on {opp.end_date}. We appreciate your contribution!",
                message_ar=f"شكرًا لمشاركتك في '{opp.title_ar}' التي اكتملت في {opp.end_date}. نحن نقدر مساهمتك!",
            )
            UserNotification.objects.create(user=reg.user, notification=notification)

            # Send email
            subject = f"Thank You: Volunteer Opportunity Completed - {opp.title_en}"
            plain_message = (
                f"Dear {reg.user.get_full_name()},\n\n"
                f"Thank you for participating in '{opp.title_en}' which completed on {opp.end_date}. We appreciate your contribution!\n\n"
                f"Best regards,\nVolunteer Team"
            )
            send_email_task.delay(
                subject=subject, plain_message=plain_message, recipient_list=[reg.user.email]
            )

    # LearnServe Opportunities
    learn_serve_opportunities = LearnServeOpportunity.objects.filter(
        end_date=yesterday, opportunity_status=OpportunityStatusChoices.COMPLETED
    )

    for opp in learn_serve_opportunities:
        registrations = LearnServeOpportunityRegistration.objects.filter(
            opportunity=opp, status=OrganizationStatusChoices.APPROVED
        )

        for reg in registrations:
            # Create notification with both languages
            notification = Notification.objects.create(
                title_en=f"Thank You: Learn & Serve Opportunity Completed - {opp.title_en}",
                title_ar=f"شكرًا: اكتملت فرصة التعلم والخدمة - {opp.title_ar}",
                message_en=f"Thank you for participating in '{opp.title_en}' which completed on {opp.end_date}. We appreciate your contribution!",
                message_ar=f"شكرًا لمشاركتك في '{opp.title_ar}' التي اكتملت في {opp.end_date}. نحن نقدر مساهمتك!",
            )
            UserNotification.objects.create(user=reg.user, notification=notification)

            # Send email
            subject = f"Thank You: Learn & Serve Opportunity Completed - {opp.title_en}"
            plain_message = (
                f"Dear {reg.user.get_full_name()},\n\n"
                f"Thank you for participating in '{opp.title_en}' which completed on {opp.end_date}. We appreciate your contribution!\n\n"
                f"Best regards,\nLearn & Serve Team"
            )
            send_email_task.delay(
                subject=subject, plain_message=plain_message, recipient_list=[reg.user.email]
            )

    # Events
    events = Event.objects.filter(
        end_date=yesterday, approval_status=OrganizationStatusChoices.APPROVED
    )

    for event in events:
        registrations = EventRegistration.objects.filter(
            event=event, registration_status=OrganizationStatusChoices.APPROVED
        )

        for reg in registrations:
            # Create notification with both languages
            notification = Notification.objects.create(
                title_en=f"Thank You: Event Completed - {event.title_en}",
                title_ar=f"شكرًا: اكتمل الحدث - {event.title_ar}",
                message_en=f"Thank you for participating in '{event.title_en}' which completed on {event.end_date}. We appreciate your attendance!",
                message_ar=f"شكرًا لمشاركتك في '{event.title_ar}' الذي اكتمل في {event.end_date}. نحن نقدر حضورك!",
            )
            UserNotification.objects.create(user=reg.user, notification=notification)

            # Send email
            subject = f"Thank You: Event Completed - {event.title_en}"
            plain_message = (
                f"Dear {reg.user.get_full_name()},\n\n"
                f"Thank you for participating in '{event.title_en}' which completed on {event.end_date}. We appreciate your attendance!\n\n"
                f"Best regards,\nEvent Team"
            )
            send_email_task.delay(
                subject=subject, plain_message=plain_message, recipient_list=[reg.user.email]
            )


# @shared_task
# def update_volunteer_statistics():
#     """Task to update volunteer statistics for all users"""
#     current_year = timezone.now().year

#     # Get all volunteer registrations grouped by user and year
#     registrations = VolunteerOpportunityRegistration.objects.filter(
#         is_deleted=False,
#         opportunity__opportunity_status=OpportunityStatusChoices.COMPLETED
#     ).values('user').annotate(
#         total_hours=Sum('opportunity__volunteer_hours_per_day'),
#         total_opportunities=Count('id'),
#         current_year_hours=Sum(
#             'opportunity__volunteer_hours_per_day',
#             filter=models.Q(opportunity__end_date__year=current_year)
#         )
#     )

#     # Get opportunities organized by users
#     opportunities_created = VolunteerOpportunity.objects.filter(
#         is_deleted=False,
#         opportunity_status=OpportunityStatusChoices.COMPLETED
#     ).values('created_by').annotate(
#         opportunities_organized=Count('id')
#     )

#     # Update volunteer profiles
#     for reg in registrations:
#         profile = VolunteerProfile.objects.get(user_id=reg['user'])
#         profile.total_volunteer_hours = reg['total_hours'] or 0
#         profile.total_opportunities = reg['total_opportunities']
#         profile.current_year_hours = reg['current_year_hours'] or 0
#         profile.save()

#     # Update opportunities organized
#     for opp in opportunities_created:
#         try:
#             profile = VolunteerProfile.objects.get(user_id=opp['created_by'])
#             profile.opportunities_organized = opp['opportunities_organized']
#             profile.save()
#         except VolunteerProfile.DoesNotExist:
#             continue

#     # Update rankings based on current year hours
#     volunteers = VolunteerProfile.objects.filter(
#         current_year_hours__gt=0
#     ).order_by('-current_year_hours')

#     # Update ranks
#     for rank, profile in enumerate(volunteers, 1):
#         profile.current_rank = rank
#         profile.save()  # This will trigger badge calculation in save method
