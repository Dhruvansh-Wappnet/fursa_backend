from __future__ import annotations

from datetime import timedelta

from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone

from .constants import EventStatus as es
from .constants import EventType as et
from .models import Event
from .models import Opportunity
from apps.notification.models import Notification

# from .constants import ApplicationStatus as aps
# from .models import Application


# @shared_task
# def check_and_send_reminders():
#     """
#     Finds all approved applications and sends reminders 3 days before the event.
#     """
#     # Find all applications that need a reminder (3 days before the event)
#     upcoming_applications = Application.objects.filter(
#         application_status=aps.APPROVED,
#         event__start_datetime__gt=timezone.now(),
#         event__start_datetime__lt=timezone.now() + timedelta(days=3),
#         reminder_sent=False,
#     )

#     for application in upcoming_applications:
#         send_reminder_email.delay(application.id)


# @shared_task
# def send_reminder_email(application_id):
#     """
#     Sends a reminder email to the volunteer if the application status is approved,
#     3 days before the event's start_datetime.
#     """
#     try:
#         application = Application.objects.get(id=application_id)
#         event = application.event

#         # Ensure event start_datetime is timezone-aware (in case it is naive)
#         event_start_datetime = (
#             timezone.make_aware(event.start_datetime)
#             if timezone.is_naive(event.start_datetime)
#             else event.start_datetime
#         )

#         # Check if the event start_datetime is 3 days away
#         reminder_date = event_start_datetime - timedelta(days=3)

#         # If the reminder date is today, send an email
#         if reminder_date.date() == timezone.now().date():
#             message = f"Hi {application.volunteer.user.first_name} {application.volunteer.user.last_name},\n\nThis is a reminder for your upcoming event '{event.title}' starting on {event.start_datetime}."
#             # Send email reminder
#             send_mail(
#                 "Event Reminder",
#                 message,
#                 settings.DEFAULT_FROM_EMAIL,
#                 [application.volunteer.user.email],
#             )

#             # Optionally, mark that the reminder was sent
#             application.reminder_sent = True
#             application.save()

#     except Application.DoesNotExist:
#         pass


# @shared_task
# def send_event_day_notifications():
#     # Get all approved applications where the event is happening today
#     today = timezone.now().date()

#     # Filter applications with approved status and events that are happening today
#     approved_applications = Application.objects.filter(
#         application_status=aps.APPROVED, event__start_datetime__date=today
#     )

#     # Create a notification for each approved application
#     for application in approved_applications:
#         notification = Notification.objects.create(
#             title=f"Reminder: Your event '{application.event.title}' is today!",
#             message=f"Hi {application.volunteer.user.first_name}, this is a reminder that your event '{application.event.title}' starts today at {application.event.start_datetime}.",
#         )

#         # Add the volunteer to the notification
#         notification.users.add(application.volunteer.user)
#         notification.save()

#     return f"{len(approved_applications)} notifications sent."


# @shared_task
# def check_and_update_event_status():
#     """
#     Updates the status of events and handles volunteer stats for completed events.
#     """
#     now = timezone.now()

#     # Find events that should be marked as ONGOING
#     ongoing_events = Event.objects.filter(
#         event_status=es.UPCOMING, start_datetime__lte=now, end_datetime__gte=now
#     )
#     for event in ongoing_events:
#         event.event_status = es.ONGOING
#         event.save()

#     # Find events that should be marked as COMPLETED
#     completed_events = Event.objects.filter(event_status=es.ONGOING, end_datetime__lt=now)
#     for event in completed_events:
#         event.event_status = es.COMPLETED
#         event.save()

#         # Update volunteer stats and send post-event notifications
#         approved_applications = event.applications.filter(
#             application_status=aps.APPROVED, attendance_confirmed=True
#         )
#         for application in approved_applications:
#             volunteer = application.volunteer
#             update_volunteer_stats(volunteer, event)
#             create_post_event_notification(volunteer.user, event)

#     return f"{len(ongoing_events)} events marked as ONGOING, {len(completed_events)} events marked as COMPLETED."


# def update_volunteer_stats(volunteer, event):
#     """
#     Updates the volunteer's stats based on the completed event.
#     """
#     # Increment total opportunities participated
#     if event.event_type == et.OPPORTUNITY:
#         volunteer.total_opportunities_participated += 1

#     # Calculate event duration in hours and add to total_volunteer_hours
#     if event.start_datetime and event.end_datetime:
#         event_duration = (event.end_datetime - event.start_datetime).total_seconds() / 3600
#         volunteer.total_volunteer_hours += event_duration

#     # Example: Increment attended workshops if the event is a workshop
#     if event.event_type == et.WORKSHOP:
#         volunteer.attended_workshops += 1

#     # Save the updated volunteer stats
#     volunteer.save()


# def create_post_event_notification(user, event):
#     """
#     Creates a post-event notification for the user.
#     """
#     notification_title = f"Thank you for participating in {event.title}!"
#     notification_message = (
#         f"The event '{event.title}' has successfully concluded. "
#         f"Thank you for your valuable contribution!"
#     )
#     notification = Notification.objects.create(
#         title=notification_title,
#         message=notification_message,
#     )
#     notification.users.add(user)
#     notification.save()
# print(f"Notification created for {user.first_name} for event '{event.title}'.")


@shared_task
def check_and_publish_opportunities():
    """
    Task that checks for opportunities with a publish_datetime equal to the current date.
    If the publish_datetime matches, set is_published to True.
    """
    now = timezone.now()
    opportunities = Opportunity.objects.filter(
        publish_datetime__date=now.date(),  # Check if the publish_datetime is today
        is_published=False,  # Only check opportunities that are not yet published
    )

    for opportunity in opportunities:
        opportunity.is_published = True
        opportunity.save()
        print(f"Opportunity '{opportunity.title}' has been published.")
