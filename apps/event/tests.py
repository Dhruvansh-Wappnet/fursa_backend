from __future__ import annotations

from django.urls import reverse
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient
from rest_framework.test import APITestCase

from .constants import ApplicationStatus as aps
from .models import Application
from .models import Event
from .models import Image
from .models import Opportunity
from .models import Organization
from .models import Volunteer
from .models import VolunteerInstructions
from apps.authentication.models import CustomUser as User


class APITest(APITestCase):
    def setUp(self):
        # Create a User instance
        self.user = User.objects.create_user(
            username="testuser", email="testuser@example.com", password="password123"
        )

        # Generate and authenticate token for the user
        self.token = Token.objects.create(user=self.user)
        self.client = APIClient()
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token.key}")

        # Create test data
        self.event = Event.objects.create(title="Test Event")
        self.organization = Organization.objects.create(name="Test Organization")

        # Create a Volunteer instance linked to the User
        self.volunteer = Volunteer.objects.create(user=self.user)

        self.opportunity = Opportunity.objects.create(
            event=self.event,
            organizer=self.organization,
            opportunity_title="Test Opportunity",
            volunteers_needed=10,
        )
        self.image = Image.objects.create(event=self.event, opportunity=self.opportunity)
        self.application = Application.objects.create(
            volunteer=self.volunteer,
            event=self.event,
            application_status="Pending",
        )
        self.volunteer_instruction = VolunteerInstructions.objects.create(
            opportunity=self.opportunity,
            volunteer=self.volunteer,
            role="Test Role",
        )

    def test_opportunity_list_api(self):
        url = reverse("opportunity-list")  # Replace with actual URL name
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(len(response.data), 1)

    def test_opportunity_detail_api(self):
        url = reverse(
            "opportunity-detail", args=[self.opportunity.id]
        )  # Replace with actual URL name
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.data["opportunity_title"], self.opportunity.opportunity_title
        )

    def test_create_application_api(self):
        # Delete the existing application created in setUp to ensure uniqueness
        self.application.delete()

        url = reverse("application-list")  # Replace with your actual URL name
        payload = {
            "volunteer": self.volunteer.id,
            "event": self.event.id,
            "application_status": aps.PENDING,
        }
        response = self.client.post(url, payload, format="json")
        print("response: ", response.data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["application_status"], aps.APPROVED)

    def test_update_application_api(self):
        url = reverse(
            "application-detail", args=[self.application.id]
        )  # Replace with actual URL name
        payload = {"application_status": aps.APPROVED}
        response = self.client.patch(url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["application_status"], aps.APPROVED)

    def test_delete_application_api(self):
        url = reverse(
            "application-detail", args=[self.application.id]
        )  # Replace with actual URL name
        response = self.client.delete(url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)

    def test_volunteer_instructions_list_api(self):
        url = reverse("volunteer-instructions-list")  # Replace with actual URL name
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(len(response.data), 1)

    def test_volunteer_instructions_detail_api(self):
        url = reverse(
            "volunteer-instructions-detail", args=[self.volunteer_instruction.id]
        )  # Replace with actual URL name
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["role"], self.volunteer_instruction.role)

    def test_application_unique_constraint(self):
        url = reverse("application-list")  # Replace with actual URL name
        payload = {
            "volunteer": self.volunteer.id,
            "event": self.event.id,
            "application_status": aps.PENDING,
        }
        response = self.client.post(url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
