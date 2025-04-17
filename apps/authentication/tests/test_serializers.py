from __future__ import annotations

from unittest.mock import patch

from rest_framework.test import APITestCase

from apps.authentication.models import CustomUser
from apps.authentication.models import OTPVerification
from apps.authentication.models import TokenVerification
from apps.authentication.serializers import ChangePasswordSerializer
from apps.authentication.serializers import ForgotPasswordSerializer
from apps.authentication.serializers import LoginSerializer
from apps.authentication.serializers import ResendOtpSerializer
from apps.authentication.serializers import SocialAuthSerializer
from apps.authentication.serializers import UserSerializer
from apps.authentication.serializers import VerifyAccountOTPSerializer
from apps.base.constants import VerificationType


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
        # Create an actual valid token for the user
        token = TokenVerification.objects.create(
            user=self.user, verification_type=VerificationType.FORGOT_PASSWORD
        )

        data = {
            "email": self.user_data["email"],
            "token": token.token,
            "password": "newpassword123",
        }
        serializer = ChangePasswordSerializer(data=data)
        self.assertTrue(serializer.is_valid(), msg=serializer.errors)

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
        self.assertTrue(serializer.is_valid(), msg=serializer.errors)

    @patch("apps.authentication.utils.send_forgot_password_mail")
    @patch("apps.authentication.utils.send_account_activate_mail")
    def test_verify_account_otp_serializer(
        self, mock_send_account_activate_mail, mock_send_forgot_password_mail
    ):
        # Create a valid OTP for the user
        otp_obj = OTPVerification.objects.create(
            user=self.user, verification_type=VerificationType.ACCOUNT_ACTIVATION, otp="123456"
        )

        data = {
            "email": self.user_data["email"],
            "verify_type": "register",
            "otp": otp_obj.otp,
        }
        serializer = VerifyAccountOTPSerializer(data=data)
        self.assertTrue(serializer.is_valid(), msg=serializer.errors)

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
            "user_type": "volunteer",
        }
        serializer = SocialAuthSerializer(data=data)
        self.assertTrue(serializer.is_valid(), msg=serializer.errors)
