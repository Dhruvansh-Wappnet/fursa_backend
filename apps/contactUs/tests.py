from __future__ import annotations

from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from .models import ContactUsModel
from .serializers import ContactUsSerializer


class ContactUsAPITestCase(APITestCase):
    def setUp(self):
        self.contact_data = {
            "name": "John Doe",
            "email": "john.doe@example.com",
            "message": "This is a test message.",
        }
        self.contact = ContactUsModel.objects.create(**self.contact_data)
        self.url = reverse("contactus-list")

    def test_list_contacts(self):
        response = self.client.get(self.url)
        contacts = ContactUsModel.objects.filter(is_deleted=False)
        serializer = ContactUsSerializer(contacts, many=True)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["data"], serializer.data)

    def test_retrieve_contact(self):
        url = reverse("contactus-detail", kwargs={"pk": self.contact.pk})
        response = self.client.get(url)
        serializer = ContactUsSerializer(self.contact)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["data"], serializer.data)

    def test_create_contact(self):
        url = reverse("contactus-list")
        response = self.client.post(url, self.contact_data, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["data"]["name"], self.contact_data["name"])
        self.assertEqual(response.data["data"]["email"], self.contact_data["email"])
        self.assertEqual(response.data["data"]["message"], self.contact_data["message"])

    def test_update_contact(self):
        url = reverse("contactus-detail", kwargs={"pk": self.contact.pk})
        updated_data = {
            "name": "Jane Doe",
            "email": "jane.doe@example.com",
            "message": "This is an updated test message.",
        }
        response = self.client.put(url, updated_data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["data"]["name"], updated_data["name"])
        self.assertEqual(response.data["data"]["email"], updated_data["email"])
        self.assertEqual(response.data["data"]["message"], updated_data["message"])

    def test_partial_update_contact(self):
        url = reverse("contactus-detail", kwargs={"pk": self.contact.pk})
        updated_data = {"message": "This is a partially updated test message."}
        response = self.client.patch(url, updated_data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["data"]["message"], updated_data["message"])

    def test_soft_delete_contact(self):
        url = reverse("contactus-detail", kwargs={"pk": self.contact.pk})
        response = self.client.delete(url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.contact.refresh_from_db()
        self.assertTrue(self.contact.is_deleted)
