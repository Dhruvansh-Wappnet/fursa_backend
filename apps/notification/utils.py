from __future__ import annotations

import logging

from apps.authentication.models import CustomUser as User
from apps.notification.models import Notification
from apps.notification.models import UserNotification

logger = logging.getLogger(__name__)


def create_notification_for_users(title: str, message: str, user_ids: list) -> dict:
    """
    Creates a notification and assigns it to multiple users.

    Args:
        title (str): Title of the notification.
        message (str): Message body of the notification.
        user_ids (list): List of user IDs to whom the notification should be assigned.

    Returns:
        dict: Success or error response with the total number of notifications created.
    """
    try:
        if not user_ids:
            return {"status": "error", "message": "User ID list cannot be empty."}

        # Create the Notification
        notification = Notification.objects.create(title=title, message=message)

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

        logger.info(f"Notification '{title}' assigned to {len(users)} users.")

        return {
            "status": "success",
            "message": f"Notification '{title}' created successfully.",
            "total_users_notified": len(users),
        }

    except Exception as e:
        logger.error(f"Error creating notification: {str(e)}")
        return {
            "status": "error",
            "message": "Failed to create notification.",
            "error": str(e),
        }
