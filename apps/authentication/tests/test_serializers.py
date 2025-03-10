from __future__ import annotations

from unittest.mock import patch

from rest_framework.test import APITestCase

from apps.authentication.models import CustomUser
from apps.authentication.serializers import ChangePasswordSerializer
from apps.authentication.serializers import ForgotPasswordSerializer
from apps.authentication.serializers import LoginSerializer
from apps.authentication.serializers import ResendOtpSerializer
from apps.authentication.serializers import SocialAuthSerializer
from apps.authentication.serializers import UserSerializer
from apps.authentication.serializers import VerifyAccountOTPSerializer


class SerializerTests(APITestCase):
    def setUp(self):
        self.user_data = {
            "username": "testuser",
            "email": "testuser@example.com",
            "password": "testpassword123",
        }
        self.user = CustomUser.objects.create_user(**self.user_data)
        self.user.is_active = True
        self.user.save()

    @patch("apps.authentication.utils.send_forgot_password_mail")
    @patch("apps.authentication.utils.send_account_activate_mail")
    def test_user_serializer(
        self, mock_send_account_activate_mail, mock_send_forgot_password_mail
    ):
        serializer = UserSerializer(instance=self.user)
        self.assertEqual(serializer.data["email"], self.user_data["email"])

    @patch("apps.authentication.utils.send_forgot_password_mail")
    @patch("apps.authentication.utils.send_account_activate_mail")
    def test_login_serializer(
        self, mock_send_account_activate_mail, mock_send_forgot_password_mail
    ):
        data = {
            "email": self.user_data["email"],
            "password": self.user_data["password"],
        }
        serializer = LoginSerializer(data=data)
        self.assertTrue(serializer.is_valid())
        self.assertEqual(serializer.validated_data["user"], self.user)

    @patch("apps.authentication.utils.send_forgot_password_mail")
    @patch("apps.authentication.utils.send_account_activate_mail")
    def test_forgot_password_serializer(
        self, mock_send_account_activate_mail, mock_send_forgot_password_mail
    ):
        data = {"email": self.user_data["email"]}
        serializer = ForgotPasswordSerializer(data=data)
        self.assertTrue(serializer.is_valid())

    @patch("apps.authentication.utils.send_forgot_password_mail")
    @patch("apps.authentication.utils.send_account_activate_mail")
    def test_change_password_serializer(
        self, mock_send_account_activate_mail, mock_send_forgot_password_mail
    ):
        data = {
            "email": self.user_data["email"],  # Added email field
            "token": "sometoken",
            "password": "newpassword123",  # Ensure password field is included
        }
        serializer = ChangePasswordSerializer(data=data)
        self.assertTrue(serializer.is_valid(), msg=serializer.errors)  # Added error message

    @patch("apps.authentication.utils.send_forgot_password_mail")
    @patch("apps.authentication.utils.send_account_activate_mail")
    def test_resend_otp_serializer(
        self, mock_send_account_activate_mail, mock_send_forgot_password_mail
    ):
        self.user.is_active = False  # Ensure user is not active
        self.user.save()
        data = {
            "email": self.user_data["email"],
            "resend_type": "register",
        }
        serializer = ResendOtpSerializer(data=data)
        self.assertTrue(serializer.is_valid(), msg=serializer.errors)  # Added error message

    @patch("apps.authentication.utils.send_forgot_password_mail")
    @patch("apps.authentication.utils.send_account_activate_mail")
    def test_verify_account_otp_serializer(
        self, mock_send_account_activate_mail, mock_send_forgot_password_mail
    ):
        # Create a valid OTP for the user
        from apps.authentication.models import OTPVerification

        OTPVerification.objects.create(
            user=self.user, otp="123456", verification_type="register"
        )
        data = {
            "email": self.user_data["email"],
            "verify_type": "register",
            "otp": "123456",
        }
        serializer = VerifyAccountOTPSerializer(data=data)
        self.assertTrue(serializer.is_valid(), msg=serializer.errors)  # Added error message

    @patch("apps.authentication.utils.send_forgot_password_mail")
    @patch("apps.authentication.utils.send_account_activate_mail")
    def test_social_auth_serializer(
        self, mock_send_account_activate_mail, mock_send_forgot_password_mail
    ):
        data = {
            "first_name": "Test",
            "last_name": "User",
            "email": "socialuser@example.com",
            "social_media_id": "123456789",
            "social_media_provider": "google",
            "user_type": "volunteer",  # Added user_type field
        }
        serializer = SocialAuthSerializer(data=data)
        self.assertTrue(serializer.is_valid(), msg=serializer.errors)  # Added error message
