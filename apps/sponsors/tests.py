from __future__ import annotations

from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.base.models import ChoiceType
from apps.base.models import MasterChoice
from apps.organizationprofile.constants import OrganizationStatusChoices
from apps.sponsors.models import Sponsor
from apps.sponsors.models import SponsorDocument


class SponsorTests(APITestCase):
    def setUp(self):
        """Set up test data for Sponsor tests."""
        # Create a ChoiceType instance for sponsor_type
        self.sponsor_type_choice_type = ChoiceType.objects.create(name="sponsor_type")

        # Create sponsor types
        self.sponsor_type_choice = MasterChoice.objects.create(
            choice_type=self.sponsor_type_choice_type,  # Use the ChoiceType instance
            value_en="Corporate",
        )
        self.non_profit_type_choice = MasterChoice.objects.create(
            choice_type=self.sponsor_type_choice_type,
            value_en="Non-Profit",
        )

        # Create sponsors
        self.sponsor1 = Sponsor.objects.create(
            org_name="Corporate Sponsor",
            person_name="John Doe",
            email="corporate@example.com",
            _sponsor_type=self.sponsor_type_choice,
            approval_status=OrganizationStatusChoices.APPROVED,
        )
        self.sponsor2 = Sponsor.objects.create(
            org_name="Non-Profit Sponsor",
            person_name="Jane Doe",
            email="nonprofit@example.com",
            _sponsor_type=self.non_profit_type_choice,
            approval_status=OrganizationStatusChoices.APPROVED,
        )
        self.sponsor3 = Sponsor.objects.create(
            org_name="Pending Sponsor",
            person_name="Pending User",
            email="pending@example.com",
            _sponsor_type=self.sponsor_type_choice,
            approval_status=OrganizationStatusChoices.PENDING,
        )

    def test_list_sponsors(self):
        """Test listing sponsors with approval_status='Approved'."""
        url = reverse("sponsor-list")
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["data"]), 2)  # Only approved sponsors

    def test_filter_sponsors_by_type(self):
        """Test filtering sponsors by sponsor_type."""
        url = reverse("sponsor-list") + "?sponsor_type=Corporate"
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["data"]), 1)
        self.assertEqual(response.data["data"][0]["org_name"], "Corporate Sponsor")

    def test_retrieve_sponsor(self):
        """Test retrieving a single sponsor."""
        url = reverse("sponsor-detail", args=[self.sponsor1.id])
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["data"]["org_name"], "Corporate Sponsor")

    def test_create_sponsor(self):
        """Test creating a new sponsor."""
        url = reverse("sponsor-list")
        data = {
            "org_name": "New Sponsor",
            "person_name": "New User",
            "email": "new@example.com",
            "_sponsor_type": self.sponsor_type_choice.id,
        }
        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["message"], "Sponsor created successfully")
        self.assertEqual(Sponsor.objects.count(), 4)

    def test_update_sponsor(self):
        """Test updating an existing sponsor."""
        url = reverse("sponsor-detail", args=[self.sponsor1.id])
        data = {
            "org_name": "Updated Sponsor",
            "person_name": "Updated User",
            "email": "updated@example.com",
        }
        response = self.client.put(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.sponsor1.refresh_from_db()
        self.assertEqual(self.sponsor1.org_name, "Updated Sponsor")

    def test_partial_update_sponsor(self):
        """Test partially updating an existing sponsor."""
        url = reverse("sponsor-detail", args=[self.sponsor1.id])
        data = {"org_name": "Partially Updated Sponsor"}
        response = self.client.patch(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.sponsor1.refresh_from_db()
        self.assertEqual(self.sponsor1.org_name, "Partially Updated Sponsor")

    def test_delete_sponsor(self):
        """Test soft deleting a sponsor."""
        url = reverse("sponsor-detail", args=[self.sponsor1.id])
        response = self.client.delete(url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.sponsor1.refresh_from_db()
        self.assertTrue(self.sponsor1.is_deleted)

    def test_upload_sponsor_documents(self):
        """Test uploading documents for a sponsor."""
        url = reverse("sponsor-detail", args=[self.sponsor1.id])
        with open("test_document.pdf", "wb") as f:
            f.write(b"Test document content")
        with open("test_document.pdf", "rb") as f:
            data = {
                "org_name": self.sponsor1.org_name,  # Include required fields
                "person_name": self.sponsor1.person_name,
                "email": self.sponsor1.email,
                "new_sponsor_documents": [f],  # Attach the document
            }
            response = self.client.put(url, data, format="multipart")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(SponsorDocument.objects.filter(partner=self.sponsor1).count(), 1)

    def test_retrieve_soft_deleted_sponsor(self):
        """Test retrieving a soft-deleted sponsor."""
        self.sponsor1.is_deleted = True
        self.sponsor1.save()
        url = reverse("sponsor-detail", args=[self.sponsor1.id])
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
