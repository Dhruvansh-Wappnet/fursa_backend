from __future__ import annotations

from io import BytesIO
from unittest.mock import MagicMock
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from PIL import Image
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework.test import APITestCase

from apps.authentication.models import CustomUser
from apps.base.models import ChoiceType
from apps.base.models import MasterChoice
from apps.opportunity.constants import LanguageChoices
from apps.opportunity.models import OpportunityImage
from apps.opportunity.models import VolunteerOpportunity
from apps.organizationprofile.constants import OrganizationStatusChoices
from apps.organizationprofile.models import OrganizationProfile
from apps.volunteerprofile.models import VolunteerProfile


# Helper function to create a mock image file
def create_mock_image_file(filename="test_image.jpg"):
    image = BytesIO()
    Image.new("RGB", (100, 100), color="red").save(image, "JPEG")
    image.seek(0)
    return SimpleUploadedFile(filename, image.getvalue(), content_type="image/jpeg")


class VolunteerOpportunityTests(TestCase):
    def setUp(self):
        # Set up the API client
        self.client = APIClient()

        # Create a test user
        self.user = CustomUser.objects.create_user(
            email="testuser@example.com",
            username="testuser",
            password="testpassword",
            user_type="volunteer",  # Ensure user_type is set as per CustomUser model
        )
        self.client.force_authenticate(user=self.user)

        # Create an OrganizationProfile for sponsor images
        self.organization = OrganizationProfile.objects.create(
            user=self.user,
            company_name="Test Organization",  # Use company_name instead of name
            organization_status=OrganizationStatusChoices.APPROVED,  # Use organization_status instead of status
        )

        # Mock the googletrans Translator
        self.translator_patch = patch("apps.opportunity.serializers.translator")
        self.mock_translator = self.translator_patch.start()
        self.mock_translate = MagicMock()
        self.mock_translator.translate = self.mock_translate

        # Mock translation responses
        self.mock_translate.side_effect = lambda text, src, dest: MagicMock(
            text=f"Translated {text}" if text else None
        )

    def tearDown(self):
        # Stop the translator patch
        self.translator_patch.stop()

    def test_create_volunteer_opportunity(self):
        """Test creating a VolunteerOpportunity with images."""
        url = reverse("volunteeropportunity-list")
        license_image = create_mock_image_file("license.jpg")
        image1 = create_mock_image_file("image1.jpg")
        image2 = create_mock_image_file("image2.jpg")

        data = {
            "approval_status": OrganizationStatusChoices.PENDING,
            "title_en": "Community Cleanup",
            "description_en": "Help clean up the local park.",
            "due_date": "2025-04-03T12:00:00Z",
            "start_date": "2025-04-01",
            "end_date": "2025-04-02",
            "participants_needed": 10,
            "age": 25,
            "start_time": "09:00:00",
            "end_time": "17:00:00",
            "latitude": 40.7128,
            "longitude": -74.0060,
            "link": "https://example.com",
            "is_calendar": "false",
            "primary_language": LanguageChoices.ENGLISH,
            "volunteer_hours_per_day": 4.5,
            "gender": "male",
            "is_public": "true",
            "license_image": license_image,
            "is_relief": "false",
            "is_interview_needed": "true",
            "is_urgent": "true",
            "is_supports_disabled": "false",
            "interest_names": ["Cleaning", "Environment"],
            "opportunity_images_0": image1,
            "opportunity_images_is_after_completed_0": "false",
            "opportunity_images_1": image2,
            "opportunity_images_is_after_completed_1": "true",
        }

        response = self.client.post(url, data, format="multipart")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        # Verify the created opportunity
        opportunity = VolunteerOpportunity.objects.get(id=response.data["id"])
        self.assertEqual(opportunity.title_en, "Community Cleanup")
        self.assertEqual(opportunity.title_ar, "Translated Community Cleanup")
        self.assertEqual(opportunity.description_en, "Help clean up the local park.")
        self.assertEqual(
            opportunity.description_ar, "Translated Help clean up the local park."
        )
        self.assertEqual(opportunity.primary_language, LanguageChoices.ENGLISH)
        self.assertEqual(opportunity.created_by, self.user)
        self.assertEqual(opportunity.interests.count(), 2)
        self.assertEqual(opportunity.opportunity_images.count(), 2)

        # Verify interests
        interests = opportunity.interests.all()
        self.assertEqual(interests[0].name_en, "cleaning")
        self.assertEqual(interests[1].name_en, "environment")

        # Verify images
        image_1 = opportunity.opportunity_images.get(image__contains="image1")
        self.assertFalse(image_1.is_after_completed)
        image_2 = opportunity.opportunity_images.get(image__contains="image2")
        self.assertTrue(image_2.is_after_completed)

    def test_create_volunteer_opportunity_missing_primary_language(self):
        """Test creating a VolunteerOpportunity without primary_language."""
        url = reverse("volunteeropportunity-list")
        data = {
            "title_en": "Community Cleanup",
            "description_en": "Help clean up the local park.",
            "start_date": "2025-04-01",
            "end_date": "2025-04-02",
            "participants_needed": 10,
        }

        response = self.client.post(url, data, format="multipart")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("primary_language", response.data)
        self.assertEqual(response.data["primary_language"], ["This field is required."])

    def test_create_volunteer_opportunity_with_sponsor_images(self):
        """Test creating a VolunteerOpportunity with sponsor images."""
        url = reverse("volunteeropportunity-list")
        sponsor_image1 = create_mock_image_file("sponsor1.jpg")
        sponsor_image2 = create_mock_image_file("sponsor2.jpg")

        data = {
            "title_en": "Community Cleanup",
            "description_en": "Help clean up the local park.",
            "start_date": "2025-04-01",
            "end_date": "2025-04-02",
            "participants_needed": 10,
            "primary_language": LanguageChoices.ENGLISH,
            "opportunity_sponsor_images_0": sponsor_image1,
            "opportunity_sponsor_images_organization_0": self.organization.id,
            "opportunity_sponsor_images_position_0": 1,
            "opportunity_sponsor_images_1": sponsor_image2,
            "opportunity_sponsor_images_organization_1": self.organization.id,
            "opportunity_sponsor_images_position_1": 2,
        }

        response = self.client.post(url, data, format="multipart")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        # Verify sponsor images
        opportunity = VolunteerOpportunity.objects.get(id=response.data["id"])
        self.assertEqual(opportunity.opportunity_sponsor_images.count(), 2)
        sponsor_image_1 = opportunity.opportunity_sponsor_images.get(
            image__contains="sponsor1"
        )
        self.assertEqual(sponsor_image_1.organization, self.organization)
        self.assertEqual(sponsor_image_1.position, 1)
        sponsor_image_2 = opportunity.opportunity_sponsor_images.get(
            image__contains="sponsor2"
        )
        self.assertEqual(sponsor_image_2.organization, self.organization)
        self.assertEqual(sponsor_image_2.position, 2)

    def test_create_volunteer_opportunity_invalid_organization(self):
        """Test creating a VolunteerOpportunity with an invalid organization ID."""
        url = reverse("volunteeropportunity-list")
        sponsor_image = create_mock_image_file("sponsor.jpg")

        data = {
            "title_en": "Community Cleanup",
            "description_en": "Help clean up the local park.",
            "start_date": "2025-04-01",
            "end_date": "2025-04-02",
            "participants_needed": 10,
            "primary_language": LanguageChoices.ENGLISH,
            "opportunity_sponsor_images_0": sponsor_image,
            "opportunity_sponsor_images_organization_0": 999,  # Invalid ID
            "opportunity_sponsor_images_position_0": 1,
        }

        response = self.client.post(url, data, format="multipart")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("opportunity_sponsor_images_organization_0", response.data)
        self.assertEqual(
            response.data["opportunity_sponsor_images_organization_0"],
            ["OrganizationProfile with id 999 does not exist."],
        )

    def test_update_volunteer_opportunity(self):
        """Test updating a VolunteerOpportunity with new images and primary_language."""
        # Create an opportunity first
        opportunity = VolunteerOpportunity.objects.create(
            created_by=self.user,
            title_en="Community Cleanup",
            title_ar="تنظيف المجتمع",
            description_en="Help clean up the local park.",
            description_ar="ساعد في تنظيف الحديقة المحلية.",
            start_date="2025-04-01",
            end_date="2025-04-02",
            participants_needed=10,
            primary_language=LanguageChoices.ENGLISH,
        )
        OpportunityImage.objects.create(
            volunteer_opportunity=opportunity,
            image=create_mock_image_file("old_image.jpg"),
            is_after_completed=False,
        )

        url = reverse("volunteeropportunity-detail", kwargs={"pk": opportunity.id})
        new_image1 = create_mock_image_file("new_image1.jpg")
        new_image2 = create_mock_image_file("new_image2.jpg")

        data = {
            "title_ar": "تنظيف المجتمع المحدث",
            "description_ar": "محدث: ساعد في تنظيف الحديقة المحلية والشوارع القريبة.",
            "participants_needed": 15,
            "primary_language": LanguageChoices.ARABIC,
            "interest_names": ["Cleaning", "Community Service"],
            "opportunity_images_0": new_image1,
            "opportunity_images_is_after_completed_0": "true",
            "opportunity_images_1": new_image2,
            "opportunity_images_is_after_completed_1": "false",
            "retranslate": "true",
        }

        response = self.client.patch(url, data, format="multipart")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Refresh the instance
        opportunity.refresh_from_db()
        self.assertEqual(opportunity.title_ar, "تنظيف المجتمع المحدث")
        self.assertEqual(opportunity.title_en, "Translated تنظيف المجتمع المحدث")
        self.assertEqual(
            opportunity.description_ar, "محدث: ساعد في تنظيف الحديقة المحلية والشوارع القريبة."
        )
        self.assertEqual(
            opportunity.description_en,
            "Translated محدث: ساعد في تنظيف الحديقة المحلية والشوارع القريبة.",
        )
        self.assertEqual(opportunity.primary_language, LanguageChoices.ARABIC)
        self.assertEqual(opportunity.participants_needed, 15)
        self.assertEqual(opportunity.interests.count(), 2)

        # Verify interests
        interests = opportunity.interests.all()
        self.assertEqual(interests[0].name_en, "cleaning")
        self.assertEqual(interests[1].name_en, "community service")

        # Verify new images
        self.assertEqual(opportunity.opportunity_images.count(), 2)
        self.assertFalse(
            opportunity.opportunity_images.filter(image__contains="old_image").exists()
        )
        image_1 = opportunity.opportunity_images.get(image__contains="new_image1")
        self.assertTrue(image_1.is_after_completed)
        image_2 = opportunity.opportunity_images.get(image__contains="new_image2")
        self.assertFalse(image_2.is_after_completed)

    def test_retranslate_volunteer_opportunity(self):
        """Test the retranslate action for a VolunteerOpportunity."""
        opportunity = VolunteerOpportunity.objects.create(
            created_by=self.user,
            title_en="Community Cleanup",
            title_ar="تنظيف المجتمع",
            description_en="Help clean up the local park.",
            description_ar="ساعد في تنظيف الحديقة المحلية.",
            start_date="2025-04-01",
            end_date="2025-04-02",
            participants_needed=10,
            primary_language=LanguageChoices.ENGLISH,
        )

        url = reverse("volunteeropportunity-retranslate", kwargs={"pk": opportunity.id})
        response = self.client.post(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Refresh the instance
        opportunity.refresh_from_db()
        self.assertEqual(opportunity.title_ar, "Translated Community Cleanup")
        self.assertEqual(
            opportunity.description_ar, "Translated Help clean up the local park."
        )

    def test_list_volunteer_opportunities(self):
        """Test listing VolunteerOpportunities for the authenticated user."""
        VolunteerOpportunity.objects.create(
            created_by=self.user,
            title_en="Community Cleanup",
            start_date="2025-04-01",
            end_date="2025-04-02",
            participants_needed=10,
            primary_language=LanguageChoices.ENGLISH,
        )
        # Create an opportunity for another user
        other_user = CustomUser.objects.create_user(
            email="otheruser@example.com",
            username="otheruser",
            password="otherpassword",
            user_type="volunteer",
        )
        VolunteerOpportunity.objects.create(
            created_by=other_user,
            title_en="Other Event",
            start_date="2025-04-01",
            end_date="2025-04-02",
            participants_needed=5,
            primary_language=LanguageChoices.ENGLISH,
        )

        url = reverse("volunteeropportunity-list")
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)  # Only the user's opportunity
        self.assertEqual(response.data[0]["title_en"], "Community Cleanup")

    def test_retrieve_volunteer_opportunity(self):
        """Test retrieving a single VolunteerOpportunity."""
        opportunity = VolunteerOpportunity.objects.create(
            created_by=self.user,
            title_en="Community Cleanup",
            start_date="2025-04-01",
            end_date="2025-04-02",
            participants_needed=10,
            primary_language=LanguageChoices.ENGLISH,
        )

        url = reverse("volunteeropportunity-detail", kwargs={"pk": opportunity.id})
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["title_en"], "Community Cleanup")

    def test_delete_volunteer_opportunity(self):
        """Test deleting a VolunteerOpportunity."""
        opportunity = VolunteerOpportunity.objects.create(
            created_by=self.user,
            title_en="Community Cleanup",
            start_date="2025-04-01",
            end_date="2025-04-02",
            participants_needed=10,
            primary_language=LanguageChoices.ENGLISH,
        )

        url = reverse("volunteeropportunity-detail", kwargs={"pk": opportunity.id})
        response = self.client.delete(url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertTrue(
            VolunteerOpportunity.objects.get(id=opportunity.id).is_deleted
        )  # Soft delete


class AllProfilesListViewTest(APITestCase):
    def setUp(self):
        self.client = APIClient()
        self.choice_type = ChoiceType.objects.create(name="org_type")
        self.volunteer_team_type = MasterChoice.objects.create(
            choice_type=self.choice_type, value_en="volunteer_team", value_ar="فريق تطوعي"
        )
        self.volunteer_user = CustomUser.objects.create_user(
            username="volunteer1",
            email="vol1@gmail.com",
            first_name="John",
            last_name="Doe",
            user_type="volunteer",
            password="testpass123",
        )
        self.org_user = CustomUser.objects.create_user(
            username="org1",
            email="org1@gmail.com",
            first_name="",
            last_name="Deep",
            user_type="organization",
            password="testpass123",
        )
        self.volunteer_profile = VolunteerProfile.objects.create(
            user=self.volunteer_user, nickname="vol1_nick", is_verified=True
        )
        self.org_profile = OrganizationProfile.objects.create(
            user=self.org_user,
            company_name="Test Org",
            _organizer_type=self.volunteer_team_type,
        )
        self.client.force_authenticate(user=self.volunteer_user)

    def tearDown(self):
        self.client.force_authenticate(user=None)

    def test_unauthenticated_access(self):
        """Test that unauthenticated users get a 401 response"""
        self.client.force_authenticate(user=None)
        url = reverse("all-profiles")
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(response.data["code"], 401)
        self.assertEqual(response.data["message"], "An error occurred")
        self.assertEqual(
            response.data["errors"], "Authentication credentials were not provided."
        )

    def test_authenticated_access_no_filters(self):
        """Test that authenticated users get all profiles without filters"""
        url = reverse("all-profiles")
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["code"], 200)
        self.assertEqual(response.data["message"], "Profiles retrieved successfully")
        self.assertEqual(len(response.data["data"]["volunteer"]), 1)
        self.assertEqual(response.data["data"]["volunteer"][0]["nickname"], "vol1_nick")
        self.assertEqual(
            response.data["data"]["volunteer"][0]["user_details"]["first_name"], "John"
        )
        self.assertEqual(len(response.data["data"]["organization"]), 1)
        self.assertEqual(response.data["data"]["organization"][0]["company_name"], "Test Org")
        self.assertEqual(
            response.data["data"]["organization"][0]["user_details"]["last_name"], "Deep"
        )
        self.assertEqual(len(response.data["data"]["volunteer_team"]), 1)
        self.assertEqual(
            response.data["data"]["volunteer_team"][0]["company_name"], "Test Org"
        )

    def test_authenticated_access_with_name_filter(self):
        """Test filtering by name"""
        url = reverse("all-profiles") + "?name=Deep"
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["code"], 200)
        self.assertEqual(response.data["message"], "Profiles retrieved successfully")
        self.assertEqual(len(response.data["data"]["volunteer"]), 0)
        self.assertEqual(len(response.data["data"]["organization"]), 1)
        self.assertEqual(
            response.data["data"]["organization"][0]["user_details"]["last_name"], "Deep"
        )
        self.assertEqual(len(response.data["data"]["volunteer_team"]), 1)

    def test_authenticated_access_with_nickname_filter(self):
        """Test filtering by nickname"""
        url = reverse("all-profiles") + "?nickname=vol1_nick"
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["code"], 200)
        self.assertEqual(response.data["message"], "Profiles retrieved successfully")
        self.assertEqual(len(response.data["data"]["volunteer"]), 1)
        self.assertEqual(response.data["data"]["volunteer"][0]["nickname"], "vol1_nick")
        self.assertEqual(len(response.data["data"]["organization"]), 0)
        self.assertEqual(len(response.data["data"]["volunteer_team"]), 0)

    def test_authenticated_access_with_user_type_filter(self):
        """Test filtering by user_type"""
        url = reverse("all-profiles") + "?user_type=organization"
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["code"], 200)
        self.assertEqual(response.data["message"], "Profiles retrieved successfully")
        self.assertEqual(len(response.data["data"]["volunteer"]), 0)
        self.assertEqual(len(response.data["data"]["organization"]), 1)
        self.assertEqual(
            response.data["data"]["organization"][0]["user_details"]["user_type"],
            "organization",
        )
        self.assertEqual(len(response.data["data"]["volunteer_team"]), 1)

    def test_authenticated_access_with_combined_filters(self):
        """Test filtering by name and user_type combined"""
        url = reverse("all-profiles") + "?name=Deep&user_type=organization"
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["code"], 200)
        self.assertEqual(response.data["message"], "Profiles retrieved successfully")
        self.assertEqual(len(response.data["data"]["volunteer"]), 0)
        self.assertEqual(len(response.data["data"]["organization"]), 1)
        self.assertEqual(
            response.data["data"]["organization"][0]["user_details"]["last_name"], "Deep"
        )
        self.assertEqual(
            response.data["data"]["organization"][0]["user_details"]["user_type"],
            "organization",
        )
        self.assertEqual(len(response.data["data"]["volunteer_team"]), 1)
