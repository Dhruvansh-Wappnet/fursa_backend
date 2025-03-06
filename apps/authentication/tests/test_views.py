from __future__ import annotations

from unittest.mock import patch

from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.authentication.models import CustomUser
from apps.authentication.models import TokenVerification


class AuthenticationTests(APITestCase):
    def setUp(self):
        self.user_data = {
            "username": "testuser",
            "email": "testuser@example.com",
            "password": "testpassword123",
        }
        self.user = CustomUser.objects.create_user(**self.user_data)
        self.user.is_active = True
        self.user.save()

    @patch("apps.authentication.views.send_mail")
    def test_registration(self, mock_send_mail):
        url = reverse("register-list")
        data = {
            "username": "newuser",
            "email": "newuser@example.com",
            "password": "newpassword123",
        }
        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(CustomUser.objects.count(), 2)
        self.assertEqual(
            CustomUser.objects.get(username="newuser").email, "newuser@example.com"
        )
        mock_send_mail.assert_called_once()

    def test_login(self):
        url = reverse("login-login")
        data = {
            "email": self.user_data["email"],
            "password": self.user_data["password"],
        }
        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("auth_token", response.data["data"])

    @patch("apps.authentication.views.send_mail")
    def test_forgot_password(self, mock_send_mail):
        url = reverse("login-forgot-password")
        data = {"email": self.user_data["email"]}
        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        mock_send_mail.assert_called_once()

    @patch("apps.authentication.views.default_storage.save")
    def test_change_password(self, mock_storage_save):
        token = TokenVerification.objects.create(user=self.user)
        url = reverse("login-change-password")
        data = {
            "token": token.token,
            "new_password": "newpassword123",
        }
        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        mock_storage_save.assert_not_called()

    @patch("apps.authentication.views.send_mail")
    def test_resend_otp(self, mock_send_mail):
        url = reverse("resend_otp_or_token")
        data = {
            "email": self.user_data["email"],
            "type": "register",
        }
        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        mock_send_mail.assert_called_once()

    def test_verify_otp(self):
        token = TokenVerification.objects.create(user=self.user)
        url = reverse("verify_otp_or_token")
        data = {
            "email": self.user_data["email"],
            "type": "register",
            "otp": token.token,
        }
        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_account_info(self):
        self.client.force_authenticate(user=self.user)
        url = reverse("account-info")
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["email"], self.user_data["email"])

    def test_social_auth(self):
        url = reverse("social-auth")
        data = {
            "first_name": "Test",
            "last_name": "User",
            "email": "socialuser@example.com",
            "social_media_id": "123456789",
            "social_media_provider": "google",
        }
        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("token", response.data["data"]["user"])
