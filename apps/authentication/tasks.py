from __future__ import annotations

import logging
from datetime import timedelta

import pytz
from celery import shared_task
from dateutil.relativedelta import relativedelta
from django.conf import settings
from django.core.mail import EmailMessage
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.utils import timezone
from django.utils.html import strip_tags

from apps.authentication.models import CustomUser
from apps.base.models import Config
from apps.email_template.models import EmailTemplate
from apps.email_template.utils import render_email_template_string
from apps.email_template.utils import render_email_template_with_base
from apps.faq.tests import User
from apps.notification.models import Notification
from apps.notification.models import UserNotification
from apps.opportunity.constants import AttendanceStatusChoices
from apps.opportunity.constants import OpportunityStatusChoices
from apps.opportunity.models import VolunteerOpportunityAttendance
from apps.opportunity.models import VolunteerOpportunityRegistration


logger = logging.getLogger(__name__)


def create_notification_for_users(
    title_en: str, title_ar: str, message_en: str, message_ar: str, user_ids: list
) -> dict:
    """
    Creates a notification and assigns it to multiple users.

    Args:
        title_en (str): English title of the notification.
        title_ar (str): Arabic title of the notification.
        message_en (str): English message body of the notification.
        message_ar (str): Arabic message body of the notification.
        user_ids (list): List of user IDs to whom the notification should be assigned.

    Returns:
        dict: Success or error response with the total number of notifications created.
    """
    try:
        if not user_ids:
            return {"status": "error", "message": "User ID list cannot be empty."}

        # Create the Notification
        notification = Notification.objects.create(
            title_en=title_en, title_ar=title_ar, message_en=message_en, message_ar=message_ar
        )

        # Fetch users based on IDs
        users = User.objects.filter(id__in=user_ids, is_active=True)

        if not users.exists():
            return {"status": "error", "message": "No valid users found for the given IDs."}

        # Create UserNotification records
        user_notifications = [
            UserNotification(user=user, notification=notification) for user in users
        ]

        # Bulk create for better performance
        UserNotification.objects.bulk_create(user_notifications)

        logger.info(f"Notification '{title_en}' assigned to {len(users)} users.")

        return {
            "status": "success",
            "message": f"Notification '{title_en}' created successfully.",
            "total_users_notified": len(users),
        }

    except Exception as e:
        logger.error(f"Error creating notification: {str(e)}")
        return {
            "status": "error",
            "message": "Failed to create notification.",
            "error": str(e),
        }


@shared_task
def send_email_task(subject, plain_message, recipient_list, html_message=None):
    """
    Asynchronous task to send an email.

    Args:
        subject (str): The subject of the email.
        plain_message (str): The plain text version of the email content.
        recipient_list (list): List of recipient email addresses.
        html_message (str, optional): The HTML version of the email content. Defaults to None.

    Returns:
        int: Number of successfully delivered messages (can be 0 or more).
    """
    from_email = settings.DEFAULT_FROM_EMAIL

    try:
        result = send_mail(
            subject, plain_message, from_email, recipient_list, html_message=html_message
        )
        logger.info(f"Email sent successfully to {recipient_list}. Result: {result}")
        return result
    except Exception as e:
        logger.error(f"Failed to send email to {recipient_list}: {str(e)}")
        raise


@shared_task
def send_advanced_email_task(
    subject, plain_message, recipient_list, reply_to=None, html_message=None
):
    """
    Advanced asynchronous task to send an email with reply-to and HTML support using EmailMessage.

    Args:
        subject (str): The subject of the email.
        plain_message (str): The plain text version of the email content.
        recipient_list (list): List of recipient email addresses.
        reply_to (list, optional): List of email addresses to set as Reply-To header.
        html_message (str, optional): The HTML version of the email content. Defaults to None.

    Returns:
        int: Number of successfully delivered messages (can be 0 or more).
    """
    from_email = settings.DEFAULT_FROM_EMAIL

    try:
        # Use EmailMessage for more control and explicit reply_to support
        email = EmailMessage(
            subject=subject,
            body=plain_message,
            from_email=from_email,
            to=recipient_list,
            reply_to=reply_to if reply_to else None,
        )
        if html_message:
            email.content_subtype = "html"  # Set to HTML if html_message is provided
            email.body = html_message

        result = email.send(fail_silently=False)
        logger.info(f"Advanced email sent successfully to {recipient_list}. Result: {result}")
        return result
    except Exception as e:
        logger.error(f"Failed to send advanced email to {recipient_list}: {str(e)}")
        raise


@shared_task
def check_and_ban_non_attending_users():
    """
    Task to check users who registered for completed volunteer opportunities but did not attend.
    Bans users with more than 1 such occurrence by setting is_banned=True.
    Sends email using HTML templates and creates notification for both the banned user and all admins.
    """
    try:
        # Get configuration or fallback
        config = Config.objects.first()
        min_required_opportunities = config.number_of_opportunities if config else 5
        # Get all non-banned volunteer users
        users = CustomUser.objects.filter(is_banned=False, user_type="volunteer")

        for user in users:
            # Count non-attended completed opportunities
            non_attended_count = (
                VolunteerOpportunityRegistration.objects.filter(
                    user=user,
                    is_deleted=False,
                    opportunity__opportunity_status=OpportunityStatusChoices.COMPLETED,
                    opportunity__is_deleted=False,
                )
                .exclude(
                    id__in=VolunteerOpportunityAttendance.objects.filter(
                        registration__user=user,
                        attendance_status=AttendanceStatusChoices.COMPLETED,
                        is_deleted=False,
                    ).values("registration_id")
                )
                .count()
            )

            if non_attended_count >= min_required_opportunities:
                # Ban the user
                user.is_banned = True
                user.manually_banned = False
                user.banned_time = timezone.now().astimezone(pytz.timezone("Asia/Dubai"))
                user.save()
                logger.info(
                    f"User {user.email} banned for missing {non_attended_count} opportunities."
                )

                # Prepare context for user email template
                user_context = {
                    "user": user,
                    "non_attended_count": non_attended_count,
                }

                # Render user HTML email template (dynamic or fallback)
                try:
                    user_template = EmailTemplate.objects.get(
                        name="user_ban_notification_low_attendance"
                    )
                    user_subject = render_email_template_string(
                        user_template.subject, user_context
                    )
                    user_html_message = render_email_template_with_base(
                        user_template.content, user_context
                    )
                    user_plain_message = strip_tags(user_html_message)
                except EmailTemplate.DoesNotExist:
                    # Fallback to static subject and template
                    user_subject = "Account Banned"
                    user_html_message = render_to_string(
                        "community/user_ban_notification_low_attendance.html", user_context
                    )
                    user_plain_message = strip_tags(user_html_message)

                # Send email to the banned user
                send_email_task.delay(
                    subject=user_subject,
                    plain_message=user_plain_message,
                    recipient_list=[user.email],
                    html_message=user_html_message,
                )

                # Create notification for the banned user
                create_notification_for_users(
                    title_en="Account Temporarily Banned",
                    title_ar="تم تعليق الحساب مؤقتًا",
                    message_en=f"Your account has been temporarily banned due to missing {non_attended_count} volunteer opportunities. The ban will automatically lift after 1 month.",
                    message_ar=f"تم تعليق حسابك مؤقتًا بسبب تفويت {non_attended_count} فرص تطوعية. سيتم رفع الحظر تلقائيًا بعد شهر واحد.",
                    user_ids=[user.id],
                )

                # Get all admin users
                admins = CustomUser.objects.filter(user_type="admin", is_active=True)
                admin_ids = [admin.id for admin in admins]

                # Prepare context for admin email template
                admin_context = {
                    "banned_user": user,
                    "non_attended_count": non_attended_count,
                    "banned_user_full_name": user.get_full_name() or user.email,
                }

                # Render admin email template dynamically or fall back to static
                try:
                    admin_template = EmailTemplate.objects.get(
                        name="admin_user_ban_notification_low_attendance"
                    )
                    admin_subject = render_email_template_string(
                        admin_template.subject, admin_context
                    )
                    admin_html_message = render_email_template_with_base(
                        admin_template.content, admin_context
                    )
                    admin_plain_message = strip_tags(admin_html_message)
                except EmailTemplate.DoesNotExist:
                    logger.warning("Email template 'admin_ban_notification (en)' not found.")
                    admin_subject = f"User Banned: {admin_context['banned_user_full_name']}"
                    admin_html_message = render_to_string(
                        "emails/admin_user_ban_notification_low_attendance.html", admin_context
                    )
                    admin_plain_message = strip_tags(admin_html_message)

                # Send email to all admins
                admin_emails = [admin.email for admin in admins]
                if admin_emails:
                    send_email_task.delay(
                        subject=admin_subject,
                        plain_message=admin_plain_message,
                        recipient_list=admin_emails,
                        html_message=admin_html_message,
                    )

                # Create notification for admins
                if admin_ids:
                    create_notification_for_users(
                        title_en=f"User {user.email} Temporarily Banned",
                        title_ar=f"تم تعليق المستخدم {user.email} مؤقتًا",
                        message_en=f"The user {user.get_full_name() or user.email} has been temporarily banned for missing {non_attended_count} volunteer opportunities. The ban will automatically lift after 1 month.",
                        message_ar=f"تم تعليق المستخدم {user.get_full_name() or user.email} مؤقتًا بسبب تفويت {non_attended_count} فرص تطوعية. سيتم رفع الحظر تلقائيًا بعد شهر واحد.",
                        user_ids=admin_ids,
                    )

    except Exception as e:
        logger.error(f"Error in check_and_ban_non_attending_users task: {str(e)}")
        raise


@shared_task
def unban_users_after_one_month():
    """
    Task to unban users who were banned automatically after a configurable duration.
    Sends email and notification to unbanned users.
    """
    try:
        # Current time in Dubai timezone
        current_time = timezone.now().astimezone(pytz.timezone("Asia/Dubai"))

        # Fetch config or fallback values
        config = Config.objects.first()
        duration = config.time_duration if config else 1
        unit = config.time_unit if config else "months"

        # Compute dynamic threshold
        if unit == "days":
            threshold_time = current_time - timedelta(days=duration)
        elif unit == "weeks":
            threshold_time = current_time - timedelta(weeks=duration)
        elif unit == "months":
            threshold_time = current_time - relativedelta(months=duration)
        elif unit == "years":
            threshold_time = current_time - relativedelta(years=duration)
        else:
            # Default fallback: 1 month
            threshold_time = current_time - relativedelta(months=1)

        # Filter users eligible for automatic unbanning
        users_to_unban = CustomUser.objects.filter(
            is_banned=True,
            manually_banned=False,
            banned_time__lte=threshold_time,
        )

        for user in users_to_unban:
            user.is_banned = False
            user.manually_banned = True  # Mark that they were banned automatically
            user.save()
            logger.info(
                f"User {user.email} automatically unbanned after {duration} {unit}. Banned time: {user.banned_time}"
            )

            # Context for the dynamic template
            user_context = {"user": user}

            try:
                # Attempt to fetch and render from EmailTemplate
                template = EmailTemplate.objects.get(name="user_unban_email")
                subject = render_email_template_string(template.subject, user_context)
                html_msg = render_email_template_with_base(template.content, user_context)
                plain_msg = strip_tags(html_msg)
            except EmailTemplate.DoesNotExist:
                # Fallback to static template
                subject = "Account Unbanned"
                html_msg = render_to_string("community/user_unban_email.html", user_context)
                plain_msg = strip_tags(html_msg)

            # Send email
            send_email_task.delay(
                subject=subject,
                plain_message=plain_msg,
                recipient_list=[user.email],
                html_message=html_msg,
            )

            # Notification
            create_notification_for_users(
                title_en="Account Unbanned",
                title_ar="تم رفع الحظر عن الحساب",
                message_en="Your account has been unbanned. You can now access the platform again.",
                message_ar="تم رفع الحظر عن حسابك. يمكنك الآن الوصول إلى المنصة مرة أخرى.",
                user_ids=[user.id],
            )

        logger.info(f"Processed {users_to_unban.count()} users for automatic unbanning.")

    except Exception as e:
        logger.error(f"Error in unban_users_after_one_month task: {str(e)}")
        raise


from django.core.mail import EmailMultiAlternatives
from django.template import Context, Template
from django.template.loader import render_to_string
from django.utils.safestring import mark_safe
from django.utils.html import strip_tags
from apps.authentication.tasks import send_email_task

from apps.email_template.models import EmailTemplate


def render_email_template_string(template_string, context):
    """
    Renders a template string with a given context.
    """
    template = Template(template_string)
    return template.render(Context(context))


def render_email_template_with_base(template_content, context):
    """
    Renders the email content within a base template.
    """
    content = render_email_template_string(template_content, context)
    return render_to_string("authentication/base.html", {"email_body": mark_safe(content)})


def send_dynamic_email(template_name, user, context, language=None):
    """
    Prepares and sends an email using a dynamic template via Celery task.
    """
    preferred_language = language or getattr(user, "preferred_language", "en")

    # Try preferred language
    email_template = EmailTemplate.objects.filter(
        name=template_name, language=preferred_language
    ).first()

    # Fallback to English
    if not email_template:
        email_template = EmailTemplate.objects.filter(
            name=template_name, language="en"
        ).first()

    if not email_template:
        return  # No template found

    try:
        # Render subject and content
        subject_template = Template(email_template.subject)
        content_template = Template(email_template.content)

        ctx = Context(context)
        subject = str(subject_template.render(ctx))
        raw_html_body = content_template.render(ctx)

        # Final HTML (wrapped in base layout)
        html_content = str(
            render_to_string("authentication/base.html", {"email_body": raw_html_body})
        )
        plain_content = strip_tags(html_content)

        # Send email asynchronously via Celery
        send_email_task.delay(
            subject=subject,
            plain_message=str(plain_content),
            recipient_list=[user.email],
            html_message=str(html_content),
        )

    except Exception as e:
        print(f"Failed to queue email for {user.email}: {e}")
