from __future__ import annotations

from django.test import TestCase

from apps.authentication.models import CustomUser
from apps.authentication.models import OTPVerification
from apps.authentication.models import TokenVerification


class CustomUserTests(TestCase):
    def setUp(self):
        self.user_data = {
            "username": "testuser",
            "email": "testuser@example.com",
            "password": "testpassword123",
        }
        self.user = CustomUser.objects.create_user(**self.user_data)

    def test_create_user(self):
        self.assertEqual(self.user.email, self.user_data["email"])
        self.assertTrue(self.user.check_password(self.user_data["password"]))

    def test_create_superuser(self):
        superuser = CustomUser.objects.create_superuser(
            email="admin@example.com", password="adminpassword123"
        )
        self.assertTrue(superuser.is_staff)
        self.assertTrue(superuser.is_superuser)


class OTPVerificationTests(TestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(
            username="testuser",
            email="testuser@example.com",
            password="testpassword123",
        )
        self.otp_verification = OTPVerification.objects.create(user=self.user)

    def test_generate_otp(self):
        self.assertEqual(len(self.otp_verification.otp), 6)


class TokenVerificationTests(TestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(
            username="testuser",
            email="testuser@example.com",
            password="testpassword123",
        )
        self.token_verification = TokenVerification.objects.create(user=self.user)

    def test_generate_token(self):
        self.assertEqual(len(self.token_verification.token), 86)
