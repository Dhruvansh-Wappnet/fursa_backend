from __future__ import annotations

from datetime import datetime
from datetime import timedelta

from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework.test import APITestCase

from .models import Volunteer
from .models import VolunteerRegistration
from apps.authentication.models import CustomUser as User
from apps.collaboration.models import Organization
from apps.collaboration.models import Role
from apps.event.models import Opportunity
from apps.event.models import Workshop
from apps.event.serializers import VolunteerSerializer  # Adjust the import paths


class VolunteerViewSetTestCase(APITestCase):
    def setUp(self):
        """Set up test data."""
        self.client = APIClient()

        self.user = User.objects.create_user(
            username="testuser",
            email="test@example.com",
            password="testpass123",
            first_name="Test",
            last_name="User",
        )

        self.volunteer = Volunteer.objects.create(
            user=self.user,
            volunteer_role="Facilitator",
            total_volunteer_hours=15.5,
            attended_workshops=3,
            total_opportunities_participated=5,
            total_offered_services=2,
            nickname="Test Nickname",
            fursa_badge="Gold",
            gender="Male",
            occupation="Engineer",
            experience_field="Software Development",
            causes="Education, Health",
            health_concerns="None",
        )

        self.client.force_authenticate(user=self.user)
        self.user.save()

        self.url = reverse("volunteer-detail", args=[self.volunteer.id])
        self.list_url = reverse("volunteer-list")
        self.client.force_authenticate(user=self.user)

    def test_retrieve_volunteer(self):
        """Test retrieving a single volunteer."""
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        serializer_data = VolunteerSerializer(self.volunteer).data
        self.assertEqual(response.data, serializer_data)

    def test_list_volunteers(self):
        """Test retrieving a list of volunteers."""
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        serializer_data = VolunteerSerializer(Volunteer.objects.all(), many=True).data
        self.assertEqual(response.data, serializer_data)

    def test_update_volunteer(self):
        """Test updating a volunteer."""
        updated_data = {
            "nickname": "Updated Nickname",
            "occupation": "Updated Occupation",
            "experience_field": "Updated Field",
        }
        response = self.client.put(self.url, updated_data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.volunteer.refresh_from_db()
        self.assertEqual(self.volunteer.nickname, updated_data["nickname"])
        self.assertEqual(self.volunteer.occupation, updated_data["occupation"])
        self.assertEqual(self.volunteer.experience_field, updated_data["experience_field"])

    def test_partial_update_volunteer(self):
        """Test partially updating a volunteer."""
        updated_data = {"nickname": "Partially Updated Nickname"}
        response = self.client.patch(self.url, updated_data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.volunteer.refresh_from_db()
        self.assertEqual(self.volunteer.nickname, updated_data["nickname"])

    def test_invalid_update_volunteer(self):
        """Test updating a volunteer with invalid data."""
        updated_data = {"total_volunteer_hours": -10}  # Invalid value
        response = self.client.put(self.url, updated_data, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_retrieve_non_existent_volunteer(self):
        """Test retrieving a non-existent volunteer."""
        url = reverse("volunteer-detail", args=[999])  # Non-existent ID
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_list_volunteers_unauthenticated(self):
        """Test retrieving a list of volunteers without authentication."""
        self.client.force_authenticate(user=None)
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class VolunteerRegistrationTests(APITestCase):
    def setUp(self):
        # Create test user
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

        self.volunteer = Volunteer.objects.create(
            user=self.user,
            volunteer_role="Helper",
            total_volunteer_hours=15.5,
            attended_workshops=3,
            total_opportunities_participated=5,
            total_offered_services=2,
            nickname="Test Nickname",
            fursa_badge="Gold",
            gender="Male",
            occupation="Engineer",
            experience_field="Software Development",
            causes="Education, Health",
            health_concerns="None",
        )
        self.organization = Organization.objects.create(name="Test Org")
        # Create test opportunity
        self.opportunity = Opportunity.objects.create(
            organizer=self.organization,
            title="Test Opportunity",
            description="Test Description",
            volunteers_needed=2,
            start_datetime=datetime.now() + timedelta(days=1),
            end_datetime=datetime.now() + timedelta(days=2),
        )

        # Create test workshop
        self.workshop = Workshop.objects.create(
            organizer=self.volunteer,
            title="Test Workshop",
            description="Test Description",
        )

        # Create test role
        self.role = Role.objects.create(name="Test Role")

        # Set up URLs
        self.list_url = reverse("volunteer-registration-list")
        self.bulk_assign_url = reverse("volunteer-registration-assign-roles-bulk")

    def test_create_registration_for_opportunity(self):
        """Test creating a new volunteer registration for an opportunity."""
        data = {
            "volunteer": self.volunteer.id,
            "opportunity": self.opportunity.id,
            "role": self.role.id,
        }
        response = self.client.post(self.list_url, data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(VolunteerRegistration.objects.count(), 1)
        self.assertEqual(
            VolunteerRegistration.objects.first().opportunity.id, self.opportunity.id
        )

    def test_create_registration_for_workshop(self):
        """Test creating a new volunteer registration for a workshop."""
        data = {
            "volunteer": self.volunteer.id,
            "workshop": self.workshop.id,
            "role": self.role.id,
        }
        response = self.client.post(self.list_url, data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(VolunteerRegistration.objects.count(), 1)
        self.assertEqual(VolunteerRegistration.objects.first().workshop.id, self.workshop.id)

    def test_prevent_duplicate_opportunity_registration(self):
        """Test that a volunteer cannot register twice for the same opportunity."""
        # Create first registration
        VolunteerRegistration.objects.create(
            opportunity=self.opportunity, volunteer=self.volunteer
        )

        # Attempt duplicate registration
        data = {"opportunity": self.opportunity.id, "role": self.role.id}
        response = self.client.post(self.list_url, data)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(VolunteerRegistration.objects.count(), 1)

    def test_prevent_registration_when_opportunity_full(self):
        """Test that registration is prevented when opportunity is full."""
        # Fill up the opportunity
        other_user = User.objects.create_user(
            email="other@example.com", password="testpass123", username="otheruser"
        )
        other_volunteer = Volunteer.objects.create(user=other_user)

        # Create registrations up to the limit
        VolunteerRegistration.objects.create(
            opportunity=self.opportunity, volunteer=other_volunteer
        )
        VolunteerRegistration.objects.create(
            opportunity=self.opportunity, volunteer=self.volunteer
        )

        # Attempt registration when full
        data = {"opportunity": self.opportunity.id, "role": self.role.id}
        response = self.client.post(self.list_url, data)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_bulk_role_assignment(self):
        """Test bulk assignment of roles to multiple registrations."""
        # Create multiple registrations
        reg1 = VolunteerRegistration.objects.create(
            opportunity=self.opportunity, volunteer=self.volunteer
        )

        other_user = User.objects.create_user(
            email="other@example.com", password="testpass123", username="XXXXXXXXX"
        )
        other_volunteer = Volunteer.objects.create(user=other_user)
        reg2 = VolunteerRegistration.objects.create(
            workshop=self.workshop, volunteer=other_volunteer
        )

        data = {"role": self.role.id, "registration_ids": [reg1.id, reg2.id]}

        response = self.client.patch(self.bulk_assign_url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Verify both registrations have the new role
        reg1.refresh_from_db()
        reg2.refresh_from_db()
        self.assertEqual(reg1.role, self.role)
        self.assertEqual(reg2.role, self.role)

    def test_bulk_role_assignment_invalid_ids(self):
        """Test bulk role assignment with invalid registration IDs."""
        reg = VolunteerRegistration.objects.create(
            opportunity=self.opportunity, volunteer=self.volunteer
        )

        data = {
            "role": self.role.id,
            "registration_ids": [reg.id, 999],  # 999 is an invalid ID
        }

        response = self.client.patch(self.bulk_assign_url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertIn("error", response.data)

    def test_validation_both_opportunity_and_workshop(self):
        """Test that registration cannot have both opportunity and workshop."""
        data = {
            "opportunity": self.opportunity.id,
            "workshop": self.workshop.id,
            "role": self.role.id,
        }
        response = self.client.post(self.list_url, data)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_validation_neither_opportunity_nor_workshop(self):
        """Test that registration must have either opportunity or workshop."""
        data = {"role": self.role.id}
        response = self.client.post(self.list_url, data)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_list_registrations(self):
        """Test retrieving list of volunteer registrations."""
        VolunteerRegistration.objects.create(
            opportunity=self.opportunity, volunteer=self.volunteer
        )
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)

    def test_delete_registration(self):
        """Test deleting a volunteer registration."""
        registration = VolunteerRegistration.objects.create(
            opportunity=self.opportunity, volunteer=self.volunteer
        )
        url = reverse("volunteer-registration-detail", args=[registration.id])
        response = self.client.delete(url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(VolunteerRegistration.objects.count(), 0)
