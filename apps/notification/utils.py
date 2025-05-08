from __future__ import annotations

import logging

from django.conf import settings
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.utils.html import strip_tags

from apps.authentication.models import CustomUser as User
from apps.authentication.tasks import send_email_task
from apps.notification.models import Notification
from apps.notification.models import UserNotification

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


def send_event_update_notification(event, updated_fields):
    """
    Sends notifications and emails to registered users when an event is updated.

    Args:
        event: The Event instance that was updated
        updated_fields: List of field names that were updated
    """
    try:
        # Get all registered users for this event
        registered_users = User.objects.filter(
            event_registrations__event=event, is_active=True
        ).distinct()

        if not registered_users.exists():
            return

        # Create notification title and message
        title_en = f"Event Update: {event.title_en}"
        title_ar = f"تحديث الحدث: {event.title_ar}"

        # Create a descriptive message about what was updated
        changes = []
        for field in updated_fields:
            if field == "title_en":
                changes.append("title")
            elif field == "description_en":
                changes.append("description")
            elif field == "start_date":
                changes.append("start date")
            elif field == "end_date":
                changes.append("end date")
            elif field == "location_en":
                changes.append("location")
            # Add more field mappings as needed

        changes_text = ", ".join(changes)
        message_en = (
            f"The event '{event.title_en}' has been updated. Changes include: {changes_text}"
        )
        message_ar = f"تم تحديث الحدث '{event.title_ar}'. التغييرات تشمل: {changes_text}"

        # Create notification
        notification = Notification.objects.create(
            title_en=title_en, title_ar=title_ar, message_en=message_en, message_ar=message_ar
        )

        # Create user notifications
        user_notifications = [
            UserNotification(user=user, notification=notification) for user in registered_users
        ]
        UserNotification.objects.bulk_create(user_notifications)

        # Send emails
        for user in registered_users:
            # Prepare email content
            subject = title_en
            html_message = render_to_string(
                "emails/event_update_notification.html",
                {
                    "user": user,
                    "event": event,
                    "updated_fields": updated_fields,
                },
            )
            plain_message = strip_tags(html_message)

            # Send email using Celery task
            send_email_task.delay(
                subject, plain_message, [user.email], html_message=html_message
            )

        logger.info(
            f"Event update notifications sent for event {event.id} to {len(registered_users)} users"
        )

    except Exception as e:
        logger.error(f"Error sending event update notifications: {str(e)}")


def send_opportunity_update_notification(opportunity, updated_fields):
    """
    Sends notifications and emails to registered users when an opportunity is updated.

    Args:
        opportunity: The Opportunity instance that was updated
        updated_fields: List of field names that were updated
    """
    try:
        # Get all registered users for this opportunity
        if hasattr(opportunity, "volunteer_opportunity_registrations"):
            registered_users = User.objects.filter(
                volunteer_opportunity_registrations__opportunity=opportunity, is_active=True
            ).distinct()
        else:
            registered_users = User.objects.filter(
                learn_serve_opportunity_registrations__opportunity=opportunity, is_active=True
            ).distinct()

        if not registered_users.exists():
            return

        # Create notification title and message
        title_en = f"Opportunity Update: {opportunity.title_en}"
        title_ar = f"تحديث الفرصة: {opportunity.title_ar}"

        # Create a descriptive message about what was updated
        changes = []
        for field in updated_fields:
            if field == "title_en":
                changes.append("title")
            elif field == "description_en":
                changes.append("description")
            elif field == "start_date":
                changes.append("start date")
            elif field == "end_date":
                changes.append("end date")
            elif field == "location_en":
                changes.append("location")
            # Add more field mappings as needed

        changes_text = ", ".join(changes)
        message_en = f"The opportunity '{opportunity.title_en}' has been updated. Changes include: {changes_text}"
        message_ar = (
            f"تم تحديث الفرصة '{opportunity.title_ar}'. التغييرات تشمل: {changes_text}"
        )

        # Create notification
        notification = Notification.objects.create(
            title_en=title_en, title_ar=title_ar, message_en=message_en, message_ar=message_ar
        )

        # Create user notifications
        user_notifications = [
            UserNotification(user=user, notification=notification) for user in registered_users
        ]
        UserNotification.objects.bulk_create(user_notifications)

        # Send emails
        for user in registered_users:
            send_mail(
                subject=title_en,
                message=message_en,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[user.email],
                fail_silently=True,
            )

        logger.info(
            f"Opportunity update notifications sent for opportunity {opportunity.id} to {len(registered_users)} users"
        )

    except Exception as e:
        logger.error(f"Error sending opportunity update notifications: {str(e)}")


def send_admin_notification(title_en, title_ar, message_en, message_ar):
    """
    Sends notifications to all admin users.

    Args:
        title_en: English title of the notification
        title_ar: Arabic title of the notification
        message_en: English message content
        message_ar: Arabic message content
    """
    try:
        # Get all admin users
        admin_users = User.objects.filter(is_staff=True, is_active=True)

        if not admin_users.exists():
            return

        # Create notification
        notification = Notification.objects.create(
            title_en=title_en, title_ar=title_ar, message_en=message_en, message_ar=message_ar
        )

        # Create user notifications
        user_notifications = [
            UserNotification(user=user, notification=notification) for user in admin_users
        ]
        UserNotification.objects.bulk_create(user_notifications)

        # Send emails
        for user in admin_users:
            send_mail(
                subject=title_en,
                message=message_en,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[user.email],
                fail_silently=True,
            )

        logger.info(f"Admin notifications sent to {len(admin_users)} users")

    except Exception as e:
        logger.error(f"Error sending admin notifications: {str(e)}")
