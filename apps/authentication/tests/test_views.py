from __future__ import annotations

from unittest.mock import patch

from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.authentication.models import CustomUser
from apps.authentication.models import OTPVerification
from apps.authentication.models import TokenVerification
from apps.base.constants import VerificationType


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

    @patch("apps.authentication.serializers.send_account_activate_mail")
    def test_registration(self, mock_send_account_activate_mail):
        url = reverse("register-list")
        data = {
            "username": "newuser",
            "email": "newuser@example.com",
            "password": "newpassword123",
            "user_type": "volunteer",
        }
        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(CustomUser.objects.count(), 2)
        self.assertEqual(
            CustomUser.objects.get(username="newuser").email, "newuser@example.com"
        )
        mock_send_account_activate_mail.assert_called_once_with(
            CustomUser.objects.get(username="newuser")
        )

    def test_login(self):
        url = reverse("login-login")
        data = {
            "email": self.user_data["email"],
            "password": self.user_data["password"],
        }
        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("auth_token", response.data["data"]["data"])

    @patch("apps.authentication.serializers.send_forgot_password_mail")
    def test_forgot_password(self, mock_send_forgot_password_mail):
        url = reverse("login-forgot-password")
        data = {"email": self.user_data["email"]}
        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        mock_send_forgot_password_mail.assert_called_once_with(self.user)

    def test_change_password(self):
        token = TokenVerification.objects.create(
            user=self.user, verification_type=VerificationType.FORGOT_PASSWORD
        )
        url = reverse("login-change-password")
        data = {
            "email": self.user_data["email"],
            "token": token.token,
            "password": "newpassword123",
        }
        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    @patch("apps.authentication.serializers.send_account_activate_mail")
    def test_resend_otp(self, mock_send_account_activate_mail):
        self.user.is_active = False
        self.user.save()
        url = reverse("resend_otp_or_token")
        data = {
            "email": self.user_data["email"],
            "resend_type": "register",
            "type": "register",
        }
        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        mock_send_account_activate_mail.assert_called_once_with(self.user)

    def test_verify_otp(self):
        otp_obj = OTPVerification.objects.create(
            user=self.user,
            verification_type=VerificationType.ACCOUNT_ACTIVATION,
            otp="123456",
        )
        url = reverse("verify_otp_or_token")
        data = {
            "email": self.user_data["email"],
            "type": "register",
            "otp": otp_obj.otp,
        }
        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_account_info(self):
        self.client.force_authenticate(user=self.user)
        url = reverse("account-info")
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["data"]["email"], self.user_data["email"])

    def test_social_auth(self):
        url = reverse("social-auth")
        data = {
            "first_name": "Test",
            "last_name": "User",
            "email": "socialuser@example.com",
            "social_media_id": "123456789",
            "social_media_provider": "google",
            "user_type": "volunteer",
        }
        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("auth_token", response.data["data"])
