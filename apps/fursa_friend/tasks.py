from __future__ import annotations

import logging
from datetime import timedelta

from celery import shared_task
from django.template.loader import render_to_string
from django.utils import timezone
from django.utils.html import strip_tags

from .models import FursaFriend
from apps.authentication.tasks import send_email_task
from apps.email_template.models import EmailTemplate
from apps.email_template.utils import render_email_template_string
from apps.email_template.utils import render_email_template_with_base
from apps.notification.models import Notification
from apps.notification.models import UserNotification
from apps.opportunity.constants import OpportunityStatusChoices
from apps.opportunity.models import VolunteerOpportunity
from apps.opportunity.models import VolunteerOpportunityRegistration

logger = logging.getLogger(__name__)


@shared_task
def notify_friends_for_volunteer_backup():
    try:
        now = timezone.now()
        target_date = now.date() + timedelta(days=3)

        upcoming_opportunities = VolunteerOpportunity.objects.filter(
            opportunity_status=OpportunityStatusChoices.UPCOMING, start_date=target_date
        )

        if not upcoming_opportunities.exists():
            logger.info(f"No upcoming opportunities starting on {target_date}.")
            return

        fursa_friends = FursaFriend.objects.select_related("user").all()

        if not fursa_friends.exists():
            logger.info("No Fursa Friends available to notify.")
            return

        notification_count = 0

        for opp in upcoming_opportunities:
            approved_count = VolunteerOpportunityRegistration.objects.filter(
                opportunity=opp
            ).count()

            if approved_count >= opp.participants_needed:
                continue

            volunteers_needed = opp.participants_needed - approved_count

            logger.info(
                f"Opportunity '{opp.title_en}' (ID: {opp.id}) needs {volunteers_needed} more volunteers."
            )

            message_en = (
                f"Volunteer opportunity '{opp.title_en}' scheduled for {opp.start_date} (3 days from now) "
                f"needs {volunteers_needed} more volunteers. As a Fursa Friend, your support is requested regardless of skills or interests."
            )

            message_ar = (
                f"الفرصة التطوعية '{opp.title_ar}' المقررة في {opp.start_date} (بعد 3 أيام) تحتاج إلى {volunteers_needed} متطوعين إضافيين. "
                f"كصديق فرصة، نطلب دعمك بغض النظر عن المهارات أو الاهتمامات."
            )

            notification = Notification.objects.create(
                title_en=f"Volunteer Backup Needed: {opp.title_en}",
                title_ar=f"مطلوب دعم تطوعي: {opp.title_ar}",
                message_en=message_en,
                message_ar=message_ar,
            )

            try:
                template = EmailTemplate.objects.get(
                    name="fursa_friend_backup_notification", language="en"
                )
            except EmailTemplate.DoesNotExist:
                template = None

            email_success_count = 0

            for friend in fursa_friends:
                UserNotification.objects.create(user=friend.user, notification=notification)

                context = {
                    "friend": friend,
                    "opportunity": opp,
                    "volunteers_needed": volunteers_needed,
                    "days_until_start": 3,
                    "title": f"Volunteer Backup Needed: {opp.title_en}",
                }

                try:
                    if template:
                        rendered_subject = render_email_template_string(
                            template.subject, context
                        )
                        html_message = render_email_template_with_base(
                            template.content, context
                        )
                        plain_message = strip_tags(html_message)
                    else:
                        html_message = render_to_string(
                            "emails/fursa_friend_backup_notification.html", context
                        )
                        plain_message = (
                            f"Dear {friend.user.get_full_name()},\n\n"
                            f"Volunteer opportunity '{opp.title_en}' scheduled for {opp.start_date} needs additional {volunteers_needed} volunteers.\n\n"
                            f"Opportunity Details:\n"
                            f"- Date: {opp.start_date}\n"
                            f"- Time: {opp.start_time or 'Not specified'}\n"
                            f"- Location: {opp.location_en or 'Not specified'}\n"
                            f"- Volunteers needed: {volunteers_needed} more\n\n"
                            f"Please log in to the Fursa platform to register.\n\n"
                            f"Thank you for your support.\n\n"
                            f"Best regards,\nFursa Team"
                        )
                        rendered_subject = context["title"]

                    send_email_task.delay(
                        subject=rendered_subject,
                        plain_message=plain_message,
                        recipient_list=[friend.user.email],
                        html_message=html_message,
                    )
                    email_success_count += 1

                except Exception as e:
                    logger.error(
                        f"Email failed for {friend.user.email} on opportunity {opp.id}: {str(e)}"
                    )

            logger.info(
                f"Backup notice sent for opportunity '{opp.title_en}' (ID: {opp.id}): "
                f"In-app: {fursa_friends.count()}, Emails: {email_success_count}"
            )
            notification_count += 1

        logger.info(f"Completed. {notification_count} opportunities required notifications.")

    except Exception as e:
        logger.error(f"Critical error in notify_friends_for_volunteer_backup: {str(e)}")
        raise
