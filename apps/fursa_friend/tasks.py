from __future__ import annotations

import logging
from datetime import timedelta

from celery import shared_task
from django.utils import timezone

from .models import FursaFriend
from apps.authentication.tasks import send_dynamic_email
from apps.base.utils import format_datetime_for_locale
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
            opportunity_status=OpportunityStatusChoices.UPCOMING, due_date__date=target_date
        )

        if not upcoming_opportunities.exists():
            logger.info(f"No upcoming opportunities starting on {target_date}.")
            return

        fursa_friends = FursaFriend.objects.select_related("user").all()

        if not fursa_friends.exists():
            logger.info("No Forsa Friends available to notify.")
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
                f"needs {volunteers_needed} more volunteers. As a Forsa Friend, your support is requested regardless of skills or interests."
            )

            message_ar = (
                f"الفرصة التطوعية '{opp.title_ar}' المقررة في {opp.start_date} (بعد 3 أيام) تحتاج إلى {volunteers_needed} متطوعين إضافيين. "
                f"كصديق فرصة، نطلب دعمك بغض النظر عن المهارات أو الاهتمامات."
            )

            # NOTIFICATION_KEY: VOLUNTEER_BACKUP_NEEDED
            notification = Notification.objects.create(
                title_en=f"Volunteer Backup Needed: {opp.title_en}",
                title_ar=f"مطلوب دعم تطوعي: {opp.title_ar}",
                message_en=message_en,
                message_ar=message_ar,
            )

            email_success_count = 0

            for friend in fursa_friends:
                UserNotification.objects.create(user=friend.user, notification=notification)

                # Format opportunity times for proper Arabic AM/PM display
                start_time_ar = (
                    format_datetime_for_locale(
                        timezone.datetime.combine(timezone.now().date(), opp.start_time),
                        locale="ar",
                        format_type="time_only",
                    )
                    if opp.start_time
                    else None
                )

                end_time_ar = (
                    format_datetime_for_locale(
                        timezone.datetime.combine(timezone.now().date(), opp.end_time),
                        locale="ar",
                        format_type="time_only",
                    )
                    if opp.end_time
                    else None
                )

                start_time_en = (
                    format_datetime_for_locale(
                        timezone.datetime.combine(timezone.now().date(), opp.start_time),
                        locale="en",
                        format_type="time_only",
                    )
                    if opp.start_time
                    else None
                )

                end_time_en = (
                    format_datetime_for_locale(
                        timezone.datetime.combine(timezone.now().date(), opp.end_time),
                        locale="en",
                        format_type="time_only",
                    )
                    if opp.end_time
                    else None
                )

                context = {
                    "friend": friend,
                    "opportunity": opp,
                    "volunteers_needed": volunteers_needed,
                    "days_until_start": 3,
                    "title": f"Volunteer Backup Needed: {opp.title_en}",
                    "start_time_ar": start_time_ar,
                    "end_time_ar": end_time_ar,
                    "start_time_en": start_time_en,
                    "end_time_en": end_time_en,
                }

                try:
                    sent = send_dynamic_email(
                        "fursa_friend_backup_notification", friend.user, context
                    )
                    if sent:
                        email_success_count += 1
                    else:
                        logger.warning(
                            f"No email template found for fursa_friend_backup_notification for {friend.user.email}."
                        )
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
