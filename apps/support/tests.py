from __future__ import annotations

from unittest.mock import MagicMock
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework import status
from rest_framework.test import APITestCase

from .models import ContactFormSubmission
from apps.authentication.constants import UserType as ut
from apps.authentication.models import CustomUser as User


class ContactFormSubmissionAPITestCase(APITestCase):
    def setUp(self):
        # Set up users
        self.volunteer_user = User.objects.create_user(
            username="volunteer",
            email="volunteer@example.com",
            password="password",
            user_type=ut.VOLUNTEERS,
        )
        self.org_user = User.objects.create_user(
            username="organization",
            email="organization@example.com",
            password="password",
            user_type=ut.ORGANIZATIONS,
        )
        self.regular_user = User.objects.create_user(
            username="regular",
            email="regular@example.com",
            password="password",
            user_type=ut.PUBLIC_USERS,
        )

        self.contact_submission_url = "/api/contact-submissions/"
        self.valid_data = {"message": "This is a test message."}

    def test_submit_contact_form_as_volunteer(self):
        self.client.force_authenticate(user=self.volunteer_user)
        response = self.client.post(self.contact_submission_url, self.valid_data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(
            response.data["message"],
            "Thank you for contacting us. We'll get back to you soon.",
        )
        self.assertTrue(
            ContactFormSubmission.objects.filter(user=self.volunteer_user).exists()
        )

    def test_submit_contact_form_as_organization(self):
        self.client.force_authenticate(user=self.org_user)
        response = self.client.post(self.contact_submission_url, self.valid_data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(
            response.data["message"],
            "Thank you for contacting us. We'll get back to you soon.",
        )
        self.assertTrue(ContactFormSubmission.objects.filter(user=self.org_user).exists())

    def test_submit_contact_form_as_regular_user(self):
        self.client.force_authenticate(user=self.regular_user)
        response = self.client.post(self.contact_submission_url, self.valid_data)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            response.data["detail"],
            "You do not have permission to submit the contact form.",
        )
        self.assertFalse(ContactFormSubmission.objects.filter(user=self.regular_user).exists())

    def test_submit_contact_form_with_files(self):
        self.client.force_authenticate(user=self.volunteer_user)

        # Create a mock file
        test_file = SimpleUploadedFile(
            name="test_file.txt", content=b"file_content", content_type="text/plain"
        )

        # Prepare the form data
        form_data = {
            "message": "This is a test message with files.",
            "files": [test_file],
        }

        # Create a mock submission instance
        mock_submission = ContactFormSubmission.objects.create(  # noqa
            user=self.volunteer_user, message=form_data["message"]
        )

        # Mock the attachment creation
        with patch(
            "apps.support.models.ContactAttachment.objects.create"
        ) as mock_create_attachment:
            # Configure the mock to return a mock attachment
            mock_attachment = MagicMock()
            mock_attachment.file = test_file
            mock_create_attachment.return_value = mock_attachment

            # Make the API call
            response = self.client.post(
                self.contact_submission_url, data=form_data, format="multipart"
            )

            # Assert the response
            self.assertEqual(response.status_code, status.HTTP_201_CREATED)
            self.assertIn(
                "Thank you for contacting us. We'll get back to you soon.",
                response.data["message"],
            )

            # Verify that create_attachment was called with correct parameters
            mock_create_attachment.assert_called_once()

            # Clean up the test file
            test_file.close()

    def test_submit_invalid_contact_form(self):
        self.client.force_authenticate(user=self.volunteer_user)
        invalid_data = {"message": ""}  # Empty message
        response = self.client.post(self.contact_submission_url, invalid_data)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("message", response.data)

    def test_unauthenticated_user(self):
        response = self.client.post(self.contact_submission_url, self.valid_data)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
