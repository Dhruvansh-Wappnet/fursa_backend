from __future__ import annotations

from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Notification
from .models import UserNotification
from apps.authentication.models import CustomUser as User


class UserNotificationTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="testuser@example.com", password="password123"
        )
        self.client.force_authenticate(user=self.user)
        self.notification = Notification.objects.create(
            title="Test Notification", message="This is a test notification."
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
        data = {"notification_ids": [self.user_notification.id]}
        response = self.client.patch(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.user_notification.refresh_from_db()
        self.assertTrue(self.user_notification.is_read)

    def test_mark_all_notifications_read(self):
        url = reverse("mark-notifications-read")
        data = {"mark_all": True}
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
