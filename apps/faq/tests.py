# apps/faq/tests.py
from __future__ import annotations

from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from apps.faq.models import FAQ

User = get_user_model()


class FAQListViewTests(APITestCase):
    def setUp(self):
        # Create a test user with email, username, and password
        self.user = User.objects.create_user(
            username="testuser", email="testuser@example.com", password="testpass"
        )
        self.token = Token.objects.create(user=self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token.key}")
        self.url = reverse("faq-list")

        # Create some FAQ objects with correct field names
        FAQ.objects.create(
            question_en="What is this?",
            question_ar="ما هذا؟",
            answer_en="This is a test FAQ.",
            answer_ar="هذا هو FAQ اختبار.",
        )
        FAQ.objects.create(
            question_en="How does it work?",
            question_ar="كيف يعمل؟",
            answer_en="It works like this.",
            answer_ar="يعمل بهذه الطريقة.",
        )
        FAQ.objects.create(
            question_en="Why use it?",
            question_ar="لماذا نستخدمه؟",
            answer_en="Because it’s useful.",
            answer_ar="لأنه مفيد.",
        )

    def test_get_faqs_success(self):
        # Test retrieving FAQs with valid pagination
        response = self.client.get(self.url, {"page": 1, "limit": 2})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["data"]), 2)  # Should return 2 FAQs
        self.assertEqual(
            response.data["meta"]["pagination"]["total"], 3
        )  # Total FAQs (non-deleted)
        self.assertEqual(
            response.data["meta"]["pagination"]["total_pages"], 2
        )  # 2 pages (3 items, 2 per page)

    def test_invalid_page_number(self):
        # Test requesting a page that doesn't exist (e.g., page 999)
        response = self.client.get(self.url, {"page": 999, "limit": 2})
        self.assertEqual(
            response.status_code, status.HTTP_500_INTERNAL_SERVER_ERROR
        )  # Expect 500 due to current behavior
        self.assertIn("An error occurred while fetching FAQs", response.data["message"])

    def test_negative_page_number(self):
        # Test requesting a negative page number
        response = self.client.get(self.url, {"page": -1, "limit": 2})
        self.assertEqual(
            response.status_code, status.HTTP_500_INTERNAL_SERVER_ERROR
        )  # Expect 500 due to current behavior
        self.assertIn("An error occurred while fetching FAQs", response.data["message"])

    def test_non_integer_page_number(self):
        # Test requesting a non-integer page number
        response = self.client.get(self.url, {"page": "invalid", "limit": 2})
        self.assertEqual(
            response.status_code, status.HTTP_500_INTERNAL_SERVER_ERROR
        )  # Expect 500 due to current behavior
        self.assertIn("An error occurred while fetching FAQs", response.data["message"])

    def test_invalid_limit(self):
        # Test requesting an invalid limit (e.g., too large)
        response = self.client.get(self.url, {"page": 1, "limit": 150})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            len(response.data["data"]), 3
        )  # Should return all FAQs (max_page_size=100)
        self.assertEqual(
            response.data["meta"]["pagination"]["limit"], 100
        )  # Should cap at max_page_size
        self.assertEqual(response.data["meta"]["pagination"]["total"], 3)

    def test_unauthenticated_access(self):
        # Test accessing the view without authentication
        self.client.credentials()  # Remove authentication
        response = self.client.get(self.url, {"page": 1, "limit": 2})  # Explicitly set limit
        self.assertEqual(response.status_code, status.HTTP_200_OK)  # AllowAny permission
        self.assertEqual(
            len(response.data["data"]), 2
        )  # Should return paginated data (limit=2)

    def test_empty_faqs(self):
        # Test retrieving FAQs when none exist
        FAQ.objects.all().delete()  # Clear all FAQs
        response = self.client.get(self.url, {"page": 1, "limit": 2})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["data"]), 0)  # Expect empty data
        self.assertEqual(response.data["meta"]["pagination"]["total"], 0)
        self.assertEqual(response.data["meta"]["pagination"]["total_pages"], 1)

    def test_deleted_faqs_excluded(self):
        # Test that deleted FAQs are excluded
        faq = FAQ.objects.first()
        faq.is_deleted = True
        faq.save()
        response = self.client.get(self.url, {"page": 1, "limit": 2})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["data"]), 2)  # Should exclude the deleted FAQ
        self.assertEqual(
            response.data["meta"]["pagination"]["total"], 2
        )  # Total should be 2 (non-deleted)
