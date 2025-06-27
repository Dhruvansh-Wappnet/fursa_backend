from __future__ import annotations

from unittest.mock import patch

from django.conf import settings
from django.test import TestCase

from apps.authentication.tasks import send_advanced_email_task
from apps.authentication.tasks import send_email_task


class TaskTests(TestCase):
    @patch("apps.authentication.tasks.send_mail")
    def test_send_email_task(self, mock_send_mail):
        mock_send_mail.return_value = 1  # Simulate successful email sending
        result = send_email_task("Subject", "Message", ["test@example.com"], "HTML Message")
        self.assertEqual(result, 1)
        mock_send_mail.assert_called_once_with(
            "Subject",
            "Message",
            settings.DEFAULT_FROM_EMAIL,
            ["test@example.com"],
            html_message="HTML Message",
        )


class TaskErrorTests(TestCase):
    @patch("apps.authentication.tasks.send_mail", side_effect=Exception("Email error"))
    def test_send_email_task_error(self, mock_send_mail):
        with self.assertRaises(Exception):
            send_email_task("Subject", "Message", ["test@example.com"], "HTML Message")
        mock_send_mail.assert_called_once()


class AdvancedTaskTests(TestCase):
    @patch("apps.authentication.tasks.EmailMessage.send")
    def test_send_advanced_email_task(self, mock_send):
        mock_send.return_value = 1  # Simulate successful email sending
        result = send_advanced_email_task(
            subject="Subject",
            plain_message="Message",
            recipient_list=["test@example.com"],
            reply_to=["reply@example.com"],
            html_message="<p>HTML Message</p>",
        )
        self.assertEqual(result, 1)
        mock_send.assert_called_once()


class AdvancedTaskErrorTests(TestCase):
    @patch("apps.authentication.tasks.EmailMessage.send", side_effect=Exception("Email error"))
    def test_send_advanced_email_task_error(self, mock_send):
        with self.assertRaises(Exception):
            send_advanced_email_task(
                subject="Subject",
                plain_message="Message",
                recipient_list=["test@example.com"],
                reply_to=["reply@example.com"],
                html_message="<p>HTML Message</p>",
            )
        mock_send.assert_called_once()


class MockedTaskTests(TestCase):
    def test_send_email_task_mock(self):
        with patch("apps.authentication.tasks.send_mail") as mock_send_mail:
            mock_send_mail.return_value = 1
            result = send_email_task(
                "Mock Subject", "Mock Message", ["mock@example.com"], "Mock HTML"
            )
            self.assertEqual(result, 1)
            mock_send_mail.assert_called_once_with(
                "Mock Subject",
                "Mock Message",
                settings.DEFAULT_FROM_EMAIL,
                ["mock@example.com"],
                html_message="Mock HTML",
            )
