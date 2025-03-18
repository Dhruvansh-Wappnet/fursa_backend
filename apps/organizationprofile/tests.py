from __future__ import annotations

from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.authentication.constants import UserType
from apps.authentication.models import CustomUser
from apps.authentication.models import Interest
from apps.organizationprofile.constants import OrganizerTypeChoices
from apps.organizationprofile.constants import RegistrationTypeChoices
from apps.organizationprofile.models import OrganizationDocument
from apps.organizationprofile.models import OrganizationProfile


class OrganizerProfileAPITests(TestCase):
    def setUp(self):
        # Create test user with required fields
        self.user = CustomUser.objects.create_user(
            email="test@example.com",
            password="testpass123",
            user_type=UserType.ORGANIZATIONS,
            is_active=True,  # Add this
        )

        # Create organizer profile
        self.org_profile = OrganizationProfile.objects.create(
            user=self.user,
            company_name="Test Company",
            field="Technology",
            organizer_type=OrganizerTypeChoices.PUBLIC,
            registration_type=RegistrationTypeChoices.GOVERNMENT,
        )

        self.interest1 = Interest.objects.create(name="technology")
        self.interest2 = Interest.objects.create(name="education")

        self.url = reverse("organizer-profile")

        # Use APIClient instead of default client
        self.client = APIClient()
        # Proper API authentication
        self.client.force_authenticate(user=self.user)  # Change this line

    def test_get_profile_success(self):
        """Test retrieving organizer profile successfully"""
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["message"], "Organizer profile retrieved successfully.")
        self.assertEqual(response.data["data"]["company_name"], "Test Company")
        self.assertEqual(response.data["data"]["field"], "Technology")

    def test_get_profile_unauthenticated(self):
        """Test retrieving profile without authentication"""
        self.client.logout()
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    # def test_get_profile_not_found(self):
    #     """Test retrieving non-existent profile"""
    #     self.org_profile.delete()
    #     response = self.client.get(self.url)
    #     print('response: ', response.data)
    #     self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
    #     self.assertEqual(response.data['message'], "Organizer profile not found.")

    @patch("django.core.files.storage.FileSystemStorage.save")  # Change mock path
    def test_update_profile_full(self, mock_save):
        """Test full profile update with PUT request"""
        # Setup mock return
        mock_save.return_value = "test_path/doc.pdf"

        mock_file = SimpleUploadedFile("test_doc.pdf", b"file_content")

        data = {
            "company_name": "Updated Company",
            "field": "Education",
            "organizer_type": OrganizerTypeChoices.VOLUNTEERING_TEAM,
            "registration_type": RegistrationTypeChoices.PRIVATE,
            "registration_number": "12345",
            "license_number": "LIC123",
            "instagram_link": "https://instagram.com/test",
            "interest_names": ["technology", "education"],
            "new_documents": [mock_file],
        }

        response = self.client.put(self.url, data, format="multipart")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["message"], "Organizer profile updated successfully.")

        # Verify updates
        self.org_profile.refresh_from_db()
        self.user.refresh_from_db()

        self.assertEqual(self.org_profile.company_name, "Updated Company")
        self.assertEqual(self.org_profile.field, "Education")
        self.assertEqual(self.user.instagram_link, "https://instagram.com/test")

        # Verify interests
        self.assertEqual(self.user.interests.count(), 2)

    @patch("django.core.files.storage.FileSystemStorage.save")  # Change mock path
    def test_partial_update_profile(self, mock_save):
        """Test partial profile update with PATCH request"""
        # Setup mock return
        mock_save.return_value = "test_path/doc.pdf"

        data = {
            "company_name": "Partially Updated Company",
            "instagram_link": "https://instagram.com/partial",
        }

        response = self.client.patch(self.url, data, format="multipart")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["message"], "Organizer profile updated successfully.")

        # Verify updates
        self.org_profile.refresh_from_db()
        self.user.refresh_from_db()

        self.assertEqual(self.org_profile.company_name, "Partially Updated Company")
        self.assertEqual(self.user.instagram_link, "https://instagram.com/partial")
        # Other fields should remain unchanged
        self.assertEqual(self.org_profile.field, "Technology")

    def test_update_profile_invalid_data(self):
        """Test profile update with invalid data"""
        data = {
            "instagram_link": "invalid-url",  # Invalid URL format
        }

        response = self.client.patch(self.url, data, format="multipart")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data["message"], "Validation error occurred.")
        self.assertIn("instagram_link", response.data["errors"])

    @patch("django.core.files.storage.FileSystemStorage.save")  # Change mock path
    def test_document_upload(self, mock_save):
        """Test document upload functionality"""
        # Setup mock return
        mock_save.return_value = "test_path/doc.pdf"

        mock_file1 = SimpleUploadedFile("doc1.pdf", b"file_content_1")
        mock_file2 = SimpleUploadedFile("doc2.pdf", b"file_content_2")

        data = {"new_documents": [mock_file1, mock_file2]}

        response = self.client.patch(self.url, data, format="multipart")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            OrganizationDocument.objects.filter(organizer_profile=self.org_profile).count(), 2
        )

    def test_interest_handling(self):
        """Test interest addition and normalization"""
        data = {
            "interest_names": [
                "Technology ",
                " education",
                "NEW INTEREST",
            ]  # Note the spaces and case
        }

        response = self.client.patch(self.url, data, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Verify interests are normalized and saved
        self.user.refresh_from_db()
        interest_names = set(self.user.interests.values_list("name", flat=True))
        self.assertEqual(interest_names, {"technology", "education", "new interest"})

    def tearDown(self):
        # Cleanup
        OrganizationDocument.objects.all().delete()
        self.user.delete()
        Interest.objects.all().delete()
        super().tearDown()
