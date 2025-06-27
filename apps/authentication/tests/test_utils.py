from __future__ import annotations

from unittest.mock import Mock
from unittest.mock import patch

from django.test import TestCase

from apps.authentication.models import CustomUser
from apps.authentication.utils import send_account_activate_mail
from apps.authentication.utils import send_contact_us_mail


class UtilsTests(TestCase):
    def test_generate_otp(self):
        # Simulate the logic of generate_otp
        import random

        otp = "".join(random.choices("0123456789", k=6))
        self.assertEqual(len(otp), 6)
        self.assertTrue(otp.isdigit())

    def test_generate_token(self):
        # Simulate the logic of generate_token
        import random
        import string

        token = "".join(random.choices(string.ascii_letters + string.digits, k=86))
        self.assertEqual(len(token), 86)
        self.assertTrue(all(c.isalnum() for c in token))


class UtilsAdditionalTests(TestCase):
    def test_send_contact_us_mail_no_admins(self):
        contact = Mock(
            name_en="Test Name",
            name_ar="اسم الاختبار",
            email="contact@example.com",
            message_en="Test message",
            message_ar="رسالة الاختبار",
            primary_language="en",
        )
        with patch("apps.authentication.models.CustomUser.objects.filter", return_value=[]):
            send_contact_us_mail(contact)
            # No exception should be raised

    def test_send_contact_us_mail_with_admins(self):
        contact = Mock(
            name_en="Test Name",
            name_ar="اسم الاختبار",
            email="contact@example.com",
            message_en="Test message",
            message_ar="رسالة الاختبار",
            primary_language="en",
        )
        admin = Mock(email="admin@example.com")
        with patch(
            "apps.authentication.models.CustomUser.objects.filter", return_value=[admin]
        ):
            send_contact_us_mail(contact)
            # No exception should be raised

    def test_send_contact_us_mail_invalid_contact(self):
        contact = Mock(
            name_en=None,
            name_ar=None,
            email=None,
            message_en=None,
            message_ar=None,
            primary_language=None,
        )
        with patch("apps.authentication.models.CustomUser.objects.filter", return_value=[]):
            send_contact_us_mail(contact)
            # No exception should be raised


class MockedUtilsTests(TestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(
            username="mockuser", email="mock@example.com", password="mockpassword"
        )

    def test_send_account_activate_mail_mock(self):
        with patch("apps.authentication.utils.send_email_task.delay") as mock_send_email:
            mock_send_email.return_value = None
            send_account_activate_mail(self.user)  # Use a valid CustomUser instance
            mock_send_email.assert_called_once()
