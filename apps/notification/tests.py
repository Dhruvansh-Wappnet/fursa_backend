from __future__ import annotations

from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework.test import APITestCase

from .models import Notification
from apps.authentication.models import CustomUser as User


class NotificationTests(APITestCase):
    def setUp(self):
        # Create test users
        self.user1 = User.objects.create_user(
            username="testuser1", email="test1@example.com", password="testpass123"
        )
        self.user2 = User.objects.create_user(
            username="testuser2", email="test2@example.com", password="testpass123"
        )

        # Create test notifications
        self.notification1 = Notification.objects.create(
            title="Test Notification 1", message="Test Message 1"
        )
        self.notification1.users.add(self.user1)

        self.notification2 = Notification.objects.create(
            title="Test Notification 2", message="Test Message 2"
        )
        self.notification2.users.add(self.user1)

        # Setup API client
        self.client = APIClient()
        self.client.force_authenticate(user=self.user1)

        # URLs
        self.list_url = reverse("notification-list")
        self.bulk_read_url = reverse("notification-bulk-read")
        self.bulk_delete_url = reverse("notification-bulk-delete")

    def test_create_notification(self):
        """Test creating a new notification"""
        data = {
            "title": "New Notification",
            "message": "New Message",
            "user_ids": [self.user1.id, self.user2.id],
        }

        response = self.client.post(self.list_url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Notification.objects.count(), 3)
        self.assertEqual(Notification.objects.get(id=response.data["id"]).users.count(), 2)

    def test_list_notifications(self):
        """Test listing notifications for authenticated user"""
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["results"]["notifications"]), 2)
        self.assertEqual(response.data["results"]["unread_count"], 2)

    def test_bulk_mark_as_read(self):
        """Test marking multiple notifications as read"""
        data = {"ids": [self.notification1.id, self.notification2.id], "is_read": True}

        response = self.client.patch(self.bulk_read_url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Verify notifications are marked as read
        notifications = Notification.objects.filter(id__in=data["ids"])
        for notification in notifications:
            self.assertTrue(notification.is_read)

    def test_bulk_mark_as_unread(self):
        """Test marking multiple notifications as unread"""
        # First mark notifications as read
        self.notification1.is_read = True
        self.notification1.save()
        self.notification2.is_read = True
        self.notification2.save()

        data = {"ids": [self.notification1.id, self.notification2.id], "is_read": False}

        response = self.client.patch(self.bulk_read_url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Verify notifications are marked as unread
        notifications = Notification.objects.filter(id__in=data["ids"])
        for notification in notifications:
            self.assertFalse(notification.is_read)

    def test_bulk_delete_notifications(self):
        """Test deleting multiple notifications"""
        data = {"ids": [self.notification1.id, self.notification2.id]}

        response = self.client.delete(self.bulk_delete_url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(Notification.objects.count(), 0)

    def test_unauthorized_access(self):
        """Test unauthorized access to notifications"""
        # Create an unauthenticated client
        client = APIClient()
        response = client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_access_other_user_notifications(self):
        """Test accessing notifications of another user"""
        # Create notification for user2
        notification3 = Notification.objects.create(
            title="User 2 Notification", message="This belongs to user 2"
        )
        notification3.users.add(self.user2)

        # Try to access with user1
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            len(response.data["results"]["notifications"]), 2
        )  # Should only see own notifications

    def test_bulk_operations_validation(self):
        """Test validation for bulk operations"""
        # Test empty IDs
        data = {"ids": []}
        response = self.client.patch(self.bulk_read_url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        # Test non-existent IDs
        data = {"ids": [999, 1000]}
        response = self.client.delete(self.bulk_delete_url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_notification_model_str(self):
        """Test the string representation of Notification model"""
        notification = Notification.objects.create(
            title="Test String Method", message="Testing __str__"
        )
        self.assertEqual(str(notification), "Test String Method")
