from __future__ import annotations

from unittest.mock import patch

from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Notification
from .models import UserNotification
from .utils import create_notification_for_users
from apps.authentication.models import CustomUser as User


class UserNotificationTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="testuser@example.com", password="password123"
        )
        self.client.force_authenticate(user=self.user)
        self.notification = Notification.objects.create(
            title_en="Test Notification EN",
            title_ar="Test Notification AR",
            message_en="This is a test notification in English.",
            message_ar="This is a test notification in Arabic.",
        )
        self.user_notification = UserNotification.objects.create(
            user=self.user, notification=self.notification
        )

    def test_list_notifications(self):
        url = reverse("user-notifications")
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("unread_count", response.data)
        self.assertEqual(response.data["unread_count"], 1)

    def test_mark_notifications_read(self):
        url = reverse("mark-notifications-read")
        data = {"notification_ids": [self.user_notification.id], "is_read": True}
        response = self.client.patch(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.user_notification.refresh_from_db()
        self.assertTrue(self.user_notification.is_read)

    def test_mark_all_notifications_read(self):
        url = reverse("mark-notifications-read")
        data = {"mark_all": True, "is_read": True}
        response = self.client.patch(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.user_notification.refresh_from_db()
        self.assertTrue(self.user_notification.is_read)

    def test_delete_notifications(self):
        url = reverse("delete-notifications")
        data = {"notification_ids": [self.user_notification.id]}
        response = self.client.delete(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.user_notification.refresh_from_db()
        self.assertTrue(self.user_notification.is_deleted)

    def test_delete_all_notifications(self):
        url = reverse("delete-notifications")
        data = {"delete_all": True}
        response = self.client.delete(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.user_notification.refresh_from_db()
        self.assertTrue(self.user_notification.is_deleted)


class NotificationModelTests(APITestCase):
    """Tests for the Notification model."""

    def setUp(self):
        self.notification = Notification.objects.create(
            title_en="Test Notification EN",
            title_ar="Test Notification AR",
            message_en="This is a test notification in English.",
            message_ar="This is a test notification in Arabic.",
        )

        self.user = User.objects.create_user(
            email="testuser@example.com", password="password123"
        )

        self.user_notification = UserNotification.objects.create(
            user=self.user, notification=self.notification
        )

    def test_notification_str_method(self):
        """Test the __str__ method for the Notification model."""
        self.assertEqual(str(self.notification), "Test Notification EN - Test Notification AR")

    def test_user_notification_str_method(self):
        """Test the __str__ method for the UserNotification model."""
        self.assertEqual(str(self.user_notification), "testuser@example.com")


class NotificationUtilsTests(APITestCase):
    """Tests for the notification utility functions."""

    def setUp(self):
        # Create test users
        self.user1 = User.objects.create_user(
            username="user1", email="user1@example.com", password="password123"
        )
        self.user2 = User.objects.create_user(
            username="user2", email="user2@example.com", password="password123"
        )

    @patch("apps.notification.utils.UserNotification.objects.bulk_create")
    @patch("apps.notification.utils.Notification.objects.create")
    def test_create_notification_for_users_success(self, mock_create, mock_bulk_create):
        """Test creating a notification for multiple users."""
        # Create a mock notification
        mock_notification = Notification(
            title_en="Test Notification EN",
            title_ar="Test Notification AR",
            message_en="This is a test notification in English",
            message_ar="This is a test notification in Arabic",
        )
        mock_create.return_value = mock_notification

        # Don't need to mock the return value of bulk_create
        mock_bulk_create.return_value = None

        result = create_notification_for_users(
            title_en="Test Notification EN",
            title_ar="Test Notification AR",
            message_en="This is a test notification in English",
            message_ar="This is a test notification in Arabic",
            user_ids=[self.user1.id, self.user2.id],
        )

        # Check the result
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["total_users_notified"], 2)

        # Verify the notification was created with the correct parameters
        mock_create.assert_called_once_with(
            title_en="Test Notification EN",
            title_ar="Test Notification AR",
            message_en="This is a test notification in English",
            message_ar="This is a test notification in Arabic",
        )

    def test_create_notification_empty_user_list(self):
        """Test creating a notification with an empty user list."""
        result = create_notification_for_users(
            title_en="Test Notification EN",
            title_ar="Test Notification AR",
            message_en="This is a test notification in English",
            message_ar="This is a test notification in Arabic",
            user_ids=[],
        )

        self.assertEqual(result["status"], "error")
        self.assertIn("User ID list cannot be empty", result["message"])

    @patch("apps.notification.utils.User.objects.filter")
    @patch("apps.notification.utils.Notification.objects.create")
    def test_create_notification_invalid_users(self, mock_create, mock_filter):
        """Test creating a notification with invalid user IDs."""
        # Set up the mocks
        mock_notification = Notification(
            title_en="Test Notification EN",
            title_ar="Test Notification AR",
            message_en="This is a test notification in English",
            message_ar="This is a test notification in Arabic",
        )
        mock_create.return_value = mock_notification

        # Make filter return an empty queryset
        mock_queryset = mock_filter.return_value
        mock_queryset.exists.return_value = False

        result = create_notification_for_users(
            title_en="Test Notification EN",
            title_ar="Test Notification AR",
            message_en="This is a test notification in English",
            message_ar="This is a test notification in Arabic",
            user_ids=[999, 1000],  # Non-existent user IDs
        )

        self.assertEqual(result["status"], "error")
        self.assertIn("No valid users found", result["message"])

    @patch("apps.notification.utils.Notification.objects.create")
    def test_create_notification_exception(self, mock_create):
        """Test error handling when creating a notification."""
        # Make the create method raise an exception
        mock_create.side_effect = Exception("Test exception")

        result = create_notification_for_users(
            title_en="Test Notification EN",
            title_ar="Test Notification AR",
            message_en="This is a test notification in English",
            message_ar="This is a test notification in Arabic",
            user_ids=[self.user1.id],
        )

        self.assertEqual(result["status"], "error")
        self.assertEqual(result["message"], "Failed to create notification.")
        self.assertEqual(result["error"], "Test exception")


class NotificationViewsEdgeCaseTests(APITestCase):
    """Tests for edge cases in the notification views."""

    def setUp(self):
        # Create a test user
        self.user = User.objects.create_user(
            email="testuser@example.com", password="password123"
        )
        self.client.force_authenticate(user=self.user)

        # Create notifications
        self.notification = Notification.objects.create(
            title_en="Test Notification", message_en="This is a test notification."
        )
        self.user_notification = UserNotification.objects.create(
            user=self.user, notification=self.notification
        )

    def test_list_notifications_no_pagination(self):
        """Test listing notifications without pagination."""
        url = reverse("user-notifications") + "?limit=0"  # Disable pagination
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("unread_count", response.data)

    def test_mark_notifications_invalid_request(self):
        """Test marking notifications with invalid request data."""
        url = reverse("mark-notifications-read")

        # Test without is_read field
        data = {"notification_ids": [self.user_notification.id]}
        response = self.client.patch(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        # Test without notification_ids or mark_all
        data = {"is_read": True}
        response = self.client.patch(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        # Test with both notification_ids and mark_all
        data = {
            "notification_ids": [self.user_notification.id],
            "mark_all": True,
            "is_read": True,
        }
        response = self.client.patch(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_mark_notifications_unread(self):
        """Test marking notifications as unread."""
        # First mark the notification as read
        self.user_notification.is_read = True
        self.user_notification.save()

        url = reverse("mark-notifications-read")
        data = {"notification_ids": [self.user_notification.id], "is_read": False}
        response = self.client.patch(url, data, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.user_notification.refresh_from_db()
        self.assertFalse(self.user_notification.is_read)

    def test_delete_notifications_invalid_request(self):
        """Test deleting notifications with invalid request data."""
        url = reverse("delete-notifications")

        # Test without notification_ids or delete_all
        data = {}
        response = self.client.delete(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        # Test with both notification_ids and delete_all
        data = {"notification_ids": [self.user_notification.id], "delete_all": True}
        response = self.client.delete(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
