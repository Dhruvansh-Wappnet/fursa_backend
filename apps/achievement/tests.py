from __future__ import annotations

from datetime import date

from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Achievement
from apps.authentication.models import CustomUser as User


class TestAchievementAPI(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="testuser", password="testpass123")
        self.achievements = [
            Achievement.objects.create(
                title="First Achievement",
                description="Test description 1",
                achieved_date=date(2024, 1, 1),
            ),
            Achievement.objects.create(
                title="Second Achievement",
                description="Test description 2",
                achieved_date=date(2024, 1, 2),
            ),
        ]
        self.url = reverse("achievement-list")

    def authenticate(self):
        self.client.force_authenticate(user=self.user)

    def test_unauthorized_access(self):
        responses = [
            self.client.get(self.url),
            self.client.post(self.url, {"title": "Test"}),
            self.client.get(
                reverse("achievement-detail", kwargs={"pk": self.achievements[0].id})
            ),
            self.client.put(
                reverse("achievement-detail", kwargs={"pk": self.achievements[0].id}),
                {"title": "Test"},
            ),
            self.client.delete(
                reverse("achievement-detail", kwargs={"pk": self.achievements[0].id})
            ),
        ]
        for response in responses:
            self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_list_achievements(self):
        self.authenticate()
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 2)

    def test_create_achievement(self):
        self.authenticate()
        data = {
            "title": "New Achievement",
            "description": "Test description",
            "achieved_date": "2024-01-03",
        }
        response = self.client.post(self.url, data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Achievement.objects.count(), 3)

    def test_retrieve_achievement(self):
        self.authenticate()
        url = reverse("achievement-detail", kwargs={"pk": self.achievements[0].id})
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["title"], self.achievements[0].title)

    def test_update_achievement(self):
        self.authenticate()
        url = reverse("achievement-detail", kwargs={"pk": self.achievements[0].id})
        data = {
            "title": "Updated Achievement",
            "description": "Updated description",
            "achieved_date": "2024-01-04",
        }
        response = self.client.put(url, data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["title"], data["title"])

    def test_delete_achievement(self):
        self.authenticate()
        url = reverse("achievement-detail", kwargs={"pk": self.achievements[0].id})
        response = self.client.delete(url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(Achievement.objects.count(), 1)

    def test_search_achievement(self):
        self.authenticate()
        response = self.client.get(f"{self.url}?search=First")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["title"], "First Achievement")
