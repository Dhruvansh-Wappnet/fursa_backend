from __future__ import annotations

from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework.test import APITestCase

from .models import Sponsor
from .models import Tag
from apps.authentication.models import CustomUser as User


class TagAPITests(APITestCase):
    def setUp(self):
        # Creating a Tag instance for testing

        self.client = APIClient()

        self.user = User.objects.create_user(
            username="testuser",
            email="test@example.com",
            password="testpass123",
            first_name="Test",
            last_name="User",
        )

        self.client.force_authenticate(user=self.user)
        self.user.save()

        self.tag_data = {
            "name": "Test Tag",
            "description": "A description for test tag",
        }
        self.tag = Tag.objects.create(**self.tag_data)
        self.url = reverse("tag-list")

    def test_create_tag(self):
        data = {"name": "New Tag", "description": "Description for new tag"}
        response = self.client.post(self.url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["name"], data["name"])
        self.assertEqual(response.data["description"], data["description"])

    def test_get_tags(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["name"], self.tag.name)

    def test_update_tag(self):
        updated_data = {"name": "Updated Tag", "description": "Updated description"}
        response = self.client.put(
            reverse("tag-detail", args=[self.tag.id]), updated_data, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["name"], updated_data["name"])
        self.assertEqual(response.data["description"], updated_data["description"])

    def test_delete_tag(self):
        response = self.client.delete(reverse("tag-detail", args=[self.tag.id]))
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        # Ensure the tag is deleted from the database
        self.assertFalse(Tag.objects.filter(id=self.tag.id).exists())


class SponsorAPITests(APITestCase):
    def setUp(self):
        self.client = APIClient()

        self.user = User.objects.create_user(
            username="testuser",
            email="test@example.com",
            password="testpass123",
            first_name="Test",
            last_name="User",
        )

        self.client.force_authenticate(user=self.user)
        self.user.save()

        # Create a Sponsor instance for testing
        self.sponsor_data = {
            "name": "Test Sponsor",
            "description": "A description for test sponsor",
            "logo": None,  # We'll test without an image for now
            "website": "http://test-sponsor.com",
        }
        self.sponsor = Sponsor.objects.create(**self.sponsor_data)
        self.url = reverse(
            "sponsor-list"
        )  # URL for the Sponsor viewset (automatically provided by DRF router)

    def test_create_sponsor(self):
        data = {
            "name": "New Sponsor",
            "description": "Description for new sponsor",
            "website": "http://new-sponsor.com",
        }
        response = self.client.post(self.url, data, format="multipart")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["name"], data["name"])
        self.assertEqual(response.data["description"], data["description"])
        self.assertEqual(response.data["website"], data["website"])

    def test_get_sponsors(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)  # We only created one sponsor in setup
        self.assertEqual(response.data[0]["name"], self.sponsor.name)

    def test_update_sponsor(self):
        updated_data = {
            "name": "Updated Sponsor",
            "description": "Updated description",
            "website": "http://updated-sponsor.com",
        }
        response = self.client.put(
            reverse("sponsor-detail", args=[self.sponsor.id]),
            updated_data,
            format="multipart",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["name"], updated_data["name"])
        self.assertEqual(response.data["description"], updated_data["description"])
        self.assertEqual(response.data["website"], updated_data["website"])

    def test_delete_sponsor(self):
        response = self.client.delete(reverse("sponsor-detail", args=[self.sponsor.id]))
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        # Ensure the sponsor is deleted from the database
        self.assertFalse(Sponsor.objects.filter(id=self.sponsor.id).exists())
