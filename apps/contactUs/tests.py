from __future__ import annotations

import json
from unittest.mock import MagicMock
from unittest.mock import patch

from django.http import JsonResponse
from django.test import RequestFactory
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework.test import APIRequestFactory

from .models import ContactUsModel
from .serializers import ContactUsSerializer
from .views import contact_us_view
from .views import ContactUsViewSet


class ContactUsModelTestCase(TestCase):
    """Test cases for the ContactUsModel."""

    def setUp(self):
        self.contact_data = {
            "name_en": "John Doe",
            "name_ar": "جون دو",
            "email": "johndoe@example.com",
            "message_en": "Hello, this is a test message.",
            "message_ar": "مرحبًا، هذه رسالة اختبار.",
            "primary_language": "en",
        }
        self.contact = ContactUsModel.objects.create(**self.contact_data)

    def test_contact_us_model_creation(self):
        """Test if the ContactUsModel instance is created successfully."""
        self.assertEqual(self.contact.name_en, self.contact_data["name_en"])
        self.assertEqual(self.contact.email, self.contact_data["email"])
        self.assertEqual(self.contact.primary_language, self.contact_data["primary_language"])

    def test_contact_us_model_str(self):
        """Test the string representation of the ContactUsModel."""
        self.assertEqual(str(self.contact), self.contact.name_en)


class ContactUsSerializerTestCase(TestCase):
    """Test cases for the ContactUsSerializer."""

    def setUp(self):
        self.contact_data = {
            "name_en": "John Doe",
            "name_ar": "جون دو",
            "email": "johndoe@example.com",
            "message_en": "Hello, this is a test message.",
            "message_ar": "مرحبًا، هذه رسالة اختبار.",
            "primary_language": "en",
        }
        self.ar_contact_data = {
            "name_ar": "أحمد علي",
            "email": "ahmad@example.com",
            "message_ar": "هذه رسالة اختبار باللغة العربية",
            "primary_language": "ar",
        }
        self.serializer = ContactUsSerializer(data=self.contact_data)

    def test_serializer_validation(self):
        """Test if the serializer validates data correctly."""
        self.assertTrue(self.serializer.is_valid())

    def test_serializer_translation(self):
        """Test the translation logic in the serializer."""
        self.serializer.is_valid()
        translated_data = self.serializer.translate_contact_data(
            self.serializer.validated_data
        )
        self.assertIn("name_ar", translated_data)
        self.assertIn("message_ar", translated_data)

    @patch("apps.contactUs.serializers.translator")
    def test_translate_from_arabic(self, mock_translator):
        """Test translation from Arabic to English"""
        mock_translator.translate.return_value = MagicMock(text="Test message in English")

        serializer = ContactUsSerializer(data=self.ar_contact_data)
        self.assertTrue(serializer.is_valid())

        translated_data = serializer.translate_contact_data(serializer.validated_data)
        self.assertIn("name_en", translated_data)
        self.assertIn("message_en", translated_data)
        mock_translator.translate.assert_called()

    @patch("apps.contactUs.serializers.translator")
    def test_update_method(self, mock_translator):
        """Test the update method in the serializer"""
        mock_translator.translate.return_value = MagicMock(text="Updated message")

        instance = ContactUsModel.objects.create(**self.contact_data)
        update_data = {"message_en": "Updated test message"}

        serializer = ContactUsSerializer(instance=instance, data=update_data, partial=True)
        self.assertTrue(serializer.is_valid())

        updated_instance = serializer.update(instance, serializer.validated_data)
        self.assertEqual(updated_instance.message_en, "Updated test message")
        mock_translator.translate.assert_called()


class ContactUsViewSetTestCase(TestCase):
    """Test cases for the ContactUsViewSet."""

    def setUp(self):
        self.client = APIClient()
        self.factory = APIRequestFactory()
        self.contact_data = {
            "name_en": "John Doe",
            "name_ar": "جون دو",
            "email": "johndoe@example.com",
            "message_en": "Hello, this is a test message.",
            "message_ar": "مرحبًا، هذه رسالة اختبار.",
            "primary_language": "en",
        }
        self.contact = ContactUsModel.objects.create(**self.contact_data)
        self.base_url = "/api/contact-us/"  # Ensure this matches your actual API endpoint

    def test_list_contacts(self):
        """Test listing all contacts."""
        response = self.client.get(self.base_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("data", response.json())

    def test_create_contact(self):
        """Test creating a new contact."""
        new_contact_data = {
            "name_en": "Jane Doe",
            "email": "janedoe@example.com",
            "message_en": "Hi, this is another test message.",
            "primary_language": "en",
        }
        response = self.client.post(self.base_url, data=new_contact_data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIn("data", response.json())

    def test_update_contact(self):
        """Test updating an existing contact."""
        updated_data = {"name_en": "John Smith"}
        response = self.client.patch(f"{self.base_url}{self.contact.id}/", data=updated_data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.contact.refresh_from_db()
        self.assertEqual(self.contact.name_en, updated_data["name_en"])

    def test_soft_delete_contact(self):
        """Test soft deleting a contact."""
        response = self.client.delete(f"{self.base_url}{self.contact.id}/")
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.contact.refresh_from_db()
        self.assertTrue(self.contact.is_deleted)

    def test_retrieve_contact(self):
        """Test retrieving a specific contact."""
        response = self.client.get(f"{self.base_url}{self.contact.id}/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("data", response.json())
        self.assertEqual(response.json()["data"]["id"], self.contact.id)

    def test_partial_update_contact(self):
        """Test partially updating a contact."""
        updated_data = {"message_en": "Updated message content"}
        response = self.client.patch(f"{self.base_url}{self.contact.id}/", data=updated_data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.contact.refresh_from_db()
        self.assertEqual(self.contact.message_en, updated_data["message_en"])

    def test_queryset_method(self):
        """Test the get_queryset method directly."""
        # Create a deleted contact
        deleted_contact = ContactUsModel.objects.create(
            name_en="Deleted Contact", email="deleted@example.com", is_deleted=True
        )

        # Create view instance
        view = ContactUsViewSet()

        # Get queryset and verify it only contains non-deleted contacts
        queryset = view.get_queryset()
        self.assertEqual(
            queryset.count(), ContactUsModel.objects.filter(is_deleted=False).count()
        )
        self.assertIn(self.contact, queryset)
        self.assertNotIn(deleted_contact, queryset)


class ContactUsViewTestCase(TestCase):
    """Test cases for the contact_us_view function."""

    def setUp(self):
        self.factory = RequestFactory()
        self.contact_data = {
            "name_en": "Tester",
            "email": "tester@example.com",
            "message_en": "This is a test message from the form",
            "primary_language": "en",
        }

    @patch("apps.contactUs.views.render")
    def test_contact_us_view_get(self, mock_render):
        """Test the GET method of contact_us_view."""
        mock_render.return_value = MagicMock(status_code=200)

        request = self.factory.get("/contact-us/")
        response = contact_us_view(request)

        mock_render.assert_called_once_with(request, "authentication/contact_us_form.html")
        self.assertEqual(response.status_code, 200)

    @patch("apps.contactUs.views.send_contact_us_mail")
    def test_contact_us_view_post_success(self, mock_send_mail):
        """Test the POST method with valid data."""
        request = self.factory.post("/contact-us/", data=self.contact_data)
        response = contact_us_view(request)

        self.assertIsInstance(response, JsonResponse)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(json.loads(response.content), {"success": True})
        mock_send_mail.assert_called_once()

    @patch("apps.contactUs.views.send_contact_us_mail")
    def test_contact_us_view_post_invalid(self, mock_send_mail):
        """Test the POST method with invalid data."""
        # Missing required email field
        invalid_data = {"name_en": "Tester", "message_en": "Test message"}
        request = self.factory.post("/contact-us/", data=invalid_data)
        response = contact_us_view(request)

        self.assertIsInstance(response, JsonResponse)
        self.assertEqual(response.status_code, 400)
        response_data = json.loads(response.content)
        self.assertFalse(response_data["success"])
        self.assertIn("error", response_data)
        mock_send_mail.assert_not_called()
