from __future__ import annotations

from unittest.mock import patch

from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.authentication.models import CustomUser as User
from apps.volunteerprofile.models import VolunteerProfile


class VolunteerProfileTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="testuser@example.com", password="password123"
        )
        self.client.force_authenticate(user=self.user)
        self.profile = VolunteerProfile.objects.create(
            user=self.user, nickname="Test Nickname"
        )

    def test_retrieve_volunteer_profile(self):
        url = reverse("volunteer-profile")
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["data"]["nickname"], "Test Nickname")

    def test_update_volunteer_profile(self):
        url = reverse("volunteer-profile")
        data = {"nickname": "Updated Nickname"}
        response = self.client.put(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.nickname, "Updated Nickname")

    def test_partial_update_volunteer_profile(self):
        url = reverse("volunteer-profile")
        data = {"nickname": "Partially Updated Nickname"}
        response = self.client.patch(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.nickname, "Partially Updated Nickname")

    def test_volunteer_profile_not_found(self):
        self.profile.delete()
        url = reverse("volunteer-profile")
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(response.data["message"], "Volunteer profile not found.")


class VolunteerQRCodeTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="testuser@example.com", password="password123"
        )
        self.client.force_authenticate(user=self.user)
        self.profile = VolunteerProfile.objects.create(
            user=self.user, nickname="Test Nickname"
        )

    @patch("apps.volunteerprofile.views.default_storage.url")
    def test_get_qr_code_url(self, mock_url):
        mock_url.return_value = "http://example.com/qr_code.png"
        self.profile.qr_code = "path/to/qr_code.png"
        self.profile.save()
        url = reverse("volunteer_qr_code")
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.data["data"]["qr_code_url"], "http://example.com/qr_code.png"
        )

    # def test_qr_code_not_generated(self):
    #     url = reverse('volunteer_qr_code')
    #     response = self.client.get(url)
    #     print('response: ', response.data)
    #     self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
    #     self.assertEqual(response.data['message'], 'QR code not generated.')

    def test_volunteer_profile_not_found(self):
        self.profile.delete()
        url = reverse("volunteer_qr_code")
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(response.data["message"], "Volunteer profile not found.")
