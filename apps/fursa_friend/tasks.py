from __future__ import annotations

import logging
from datetime import timedelta

from celery import shared_task
from django.template.loader import render_to_string
from django.utils import timezone

from .models import FursaFriend
from apps.authentication.tasks import send_email_task
from apps.notification.models import Notification
from apps.notification.models import UserNotification
from apps.opportunity.constants import OpportunityStatusChoices
from apps.opportunity.models import VolunteerOpportunity
from apps.opportunity.models import VolunteerOpportunityRegistration

logger = logging.getLogger(__name__)


@shared_task
def notify_friends_for_volunteer_backup():
    """
    Task to check volunteer opportunities that are starting exactly 3 days from now
    and have insufficient volunteer registrations, then notify all Fursa Friends
    for backup support.

    This task is designed to be run on a schedule (e.g., daily) to ensure
    that Fursa Friends are notified about opportunities that need backup support.
    """
    try:
        # Get today's date
        now = timezone.now()
        today = now.date()

        # Calculate the date exactly 3 days from now
        target_date = today + timedelta(days=3)

        # Get upcoming opportunities starting exactly 3 days from now
        upcoming_opportunities = VolunteerOpportunity.objects.filter(
            opportunity_status=OpportunityStatusChoices.UPCOMING, start_date=target_date
        )

        # If no upcoming opportunities on the target date, return early
        if not upcoming_opportunities.exists():
            logger.info(
                f"No upcoming opportunities starting exactly 3 days from now ({target_date})."
            )
            return

        # Get all Fursa Friends
        fursa_friends = FursaFriend.objects.all().select_related("user")

        if not fursa_friends.exists():
            logger.info("No Fursa Friends found in the system.")
            return

        notification_count = 0
        for opp in upcoming_opportunities:
            # Count approved registrations
            approved_registrations_count = VolunteerOpportunityRegistration.objects.filter(
                opportunity=opp,
            ).count()

            # Check if we have insufficient volunteers
            if approved_registrations_count < opp.participants_needed:
                # Calculate how many more volunteers needed
                volunteers_needed = opp.participants_needed - approved_registrations_count

                # Log the opportunity details
                logger.info(
                    f"Processing opportunity '{opp.title_en}' (ID: {opp.id}) - "
                    f"Needs {volunteers_needed} more volunteers, starting in exactly 3 days"
                )

                # Create notification message
                message_en = (
                    f"Volunteer opportunity '{opp.title_en}' scheduled for {opp.start_date} "
                    f"(3 days from now) needs additional {volunteers_needed} volunteers. "
                    f"As a Fursa Friend, your support is requested regardless of skills or interests."
                )
                message_ar = (
                    f"الفرصة التطوعية '{opp.title_ar}' المقررة في {opp.start_date} "
                    f"(بعد 3 أيام من الآن) تحتاج إلى {volunteers_needed} متطوعين إضافيين. "
                    f"كصديق فرصة، نطلب دعمك بغض النظر عن المهارات أو الاهتمامات."
                )

                # Create a notification
                notification = Notification.objects.create(
                    title_en=f"Volunteer Backup Needed: {opp.title_en}",
                    title_ar=f"مطلوب دعم تطوعي: {opp.title_ar}",
                    message_en=message_en,
                    message_ar=message_ar,
                )

                # Create user notifications and send emails to all Fursa Friends
                email_success_count = 0
                for friend in fursa_friends:
                    # Create in-app notification (always succeeds)
                    UserNotification.objects.create(
                        user=friend.user, notification=notification
                    )

                    # Prepare email content using template
                    subject = f"Volunteer Backup Needed: {opp.title_en} (3 days from now)"

                    # Context for the template
                    context = {
                        "friend": friend,
                        "opportunity": opp,
                        "volunteers_needed": volunteers_needed,
                        "days_until_start": 3,
                        "title": subject,
                    }

                    # Render HTML email from template
                    html_message = render_to_string(
                        "emails/fursa_friend_backup_notification.html", context
                    )

                    # Create plain text version for clients that don't support HTML
                    plain_message = (
                        f"Dear {friend.user.get_full_name()},\n\n"
                        f"Volunteer opportunity '{opp.title_en}' scheduled for {opp.start_date} "
                        f"(starting in 3 days) needs additional {volunteers_needed} volunteers. "
                        f"As a Fursa Friend, your support is requested regardless of skills or interests.\n\n"
                        f"Opportunity Details:\n"
                        f"- Date: {opp.start_date}\n"
                        f"- Time: {opp.start_time or 'Not specified'}\n"
                        f"- Location: {opp.location_en or 'Not specified'}\n"
                        f"- Volunteers needed: {volunteers_needed} more\n\n"
                        f"Please log in to the Fursa platform to register for this opportunity as soon as possible.\n\n"
                        f"Thank you for your dedication as a Fursa Friend!\n\n"
                        f"Best regards,\nFursa Team"
                    )

                    try:
                        # Send the email with both HTML and plain text versions
                        send_email_task.delay(
                            subject=subject,
                            plain_message=plain_message,
                            recipient_list=[friend.user.email],
                            html_message=html_message,
                        )
                        email_success_count += 1
                    except Exception as e:
                        logger.error(
                            f"Failed to send email to {friend.user.email} for opportunity {opp.id}: {str(e)}"
                        )

                logger.info(
                    f"Notification sent for opportunity '{opp.title_en}' (ID: {opp.id}): "
                    f"In-app notifications: {fursa_friends.count()}, "
                    f"Emails sent: {email_success_count}"
                )
                notification_count += 1

        logger.info(
            f"Task completed. Processed {notification_count} opportunities requiring backup."
        )

    except Exception as e:
        logger.error(f"Error in notify_friends_for_volunteer_backup task: {str(e)}")
        # Re-raise to let Celery handle retries if configured
        raise
