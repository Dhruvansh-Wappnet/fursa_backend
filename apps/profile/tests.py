from __future__ import annotations

from datetime import datetime
from datetime import timedelta

from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework.test import APITestCase

from .models import Volunteer
from .models import VolunteerRegistration
from .models import VolunteerYearlyHour
from apps.authentication.models import CustomUser as User
from apps.collaboration.models import Organization
from apps.collaboration.models import Role
from apps.event.models import Opportunity
from apps.event.models import Workshop
from apps.event.serializers import VolunteerSerializer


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


class VolunteerStatsViewSetTests(APITestCase):
    def setUp(self):
        # Create a test user
        self.user = User.objects.create_user(username="testuser", password="testpassword")

        # Authenticate the client
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

        # Create test data
        self.organization = Organization.objects.create(
            name="Test Organization", creator=self.user
        )

        # Set up test data
        self.volunteer = Volunteer.objects.create(user=self.user)
        self.opportunity = Opportunity.objects.create(
            organizer=self.organization,
            title="Test Opportunity",
            start_datetime=datetime.now(),
            end_datetime=datetime.now() + timedelta(days=1),
        )
        self.workshop = Workshop.objects.create(
            organizer=self.volunteer,
            title="Test Workshop",
            start_datetime=datetime.now(),
            end_datetime=datetime.now() + timedelta(days=1),
        )

        self.volunteer_registration = VolunteerRegistration.objects.create(
            volunteer=self.volunteer,
            opportunity=self.opportunity,
        )

        self.yearly_hours = VolunteerYearlyHour.objects.create(
            volunteer=self.volunteer,
            year=datetime(2025, 1, 1),
            hours_worked=10,
        )
        self.url = "/api/volunteer-statistics/"

    def test_get_stats_authenticated(self):
        """
        Test that authenticated users can access the stats endpoint.
        """
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("total_volunteers", response.data)
        self.assertIn("total_opportunities", response.data)
        self.assertIn("total_workshops", response.data)
        self.assertIn("total_volunteer_hours", response.data)

    def test_get_stats_unauthenticated(self):
        """
        Test that unauthenticated users cannot access the stats endpoint.
        """
        self.client.logout()  # Ensure the client is unauthenticated
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_get_stats_with_date_filters(self):
        """
        Test that stats are filtered correctly by start_date and end_date.
        """
        response = self.client.get(
            self.url,
            {
                "start_date": f"{datetime.now()}",
                "end_date": f"{datetime.now() + timedelta(days=1)}",
            },
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["total_volunteers"], 1)
        self.assertEqual(response.data["total_opportunities"], 1)
        self.assertEqual(response.data["total_workshops"], 1)
        self.assertEqual(response.data["total_volunteer_hours"], 10.0)

    # def test_get_stats_with_invalid_date(self):
    #     """
    #     Test that providing invalid date formats returns a 400 error.
    #     """
    #     response = self.client.get(self.url, {"start_date": "invalid-date"})

    #     self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_get_stats_with_no_data(self):
        """
        Test that the endpoint returns zeros when no data matches the filters.
        """
        response = self.client.get(
            self.url, {"start_date": "2030-01-01", "end_date": "2030-01-02"}
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["total_volunteers"], 0)
        self.assertEqual(response.data["total_opportunities"], 0)
        self.assertEqual(response.data["total_workshops"], 0)
        self.assertEqual(response.data["total_volunteer_hours"], 0)


class TotalVolunteerHoursByDateRangeAPITest(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="testuser", password="testpassword")

        # Authenticate the client
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)
        self.url = reverse("total-volunteer-hours-by-year")

        self.volunteer = Volunteer.objects.create(user=self.user)

        # Sample data for testing
        VolunteerYearlyHour.objects.create(
            volunteer=self.volunteer, year=datetime(2023, 1, 1), hours_worked=120
        )
        VolunteerYearlyHour.objects.create(
            volunteer=self.volunteer, year=datetime(2023, 2, 1), hours_worked=80
        )
        VolunteerYearlyHour.objects.create(
            volunteer=self.volunteer, year=datetime(2024, 1, 1), hours_worked=150
        )

    def test_get_with_no_parameters(self):
        """Test the API without any query parameters."""
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("total_volunteer_hours_all", response.data)

    def test_get_with_valid_year(self):
        """Test filtering by valid year."""
        response = self.client.get(self.url, {"year": "2023"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["total_volunteer_hours_all"], 200)

    def test_get_with_invalid_year(self):
        """Test filtering by invalid year format."""
        response = self.client.get(self.url, {"year": "invalid-year"})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data["error"], "Invalid year format. Use YYYY.")

    def test_get_with_valid_month(self):
        """Test filtering by valid month."""
        response = self.client.get(self.url, {"month": "01"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["total_volunteer_hours_all"], 270)

    def test_get_with_invalid_month(self):
        """Test filtering by invalid month format."""
        response = self.client.get(self.url, {"month": "13"})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data["error"], "Invalid month format. Use MM (01-12).")

    def test_get_with_valid_date_range(self):
        """Test filtering by valid start_date and end_date."""
        response = self.client.get(
            self.url, {"start_date": "2023-01-01", "end_date": "2023-12-31"}
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["total_volunteer_hours_all"], 200)

    def test_get_with_invalid_start_date(self):
        """Test filtering by invalid start_date format."""
        response = self.client.get(self.url, {"start_date": "invalid-date"})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data["error"], "Invalid date format. Use YYYY-MM-DD.")

    def test_get_with_valid_start_date_only(self):
        """Test filtering with only a valid start_date."""
        response = self.client.get(self.url, {"start_date": "2024-01-01"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["total_volunteer_hours_all"], 150)

    def test_get_with_valid_end_date_only(self):
        """Test filtering with only a valid end_date."""
        response = self.client.get(self.url, {"end_date": "2023-12-31"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["total_volunteer_hours_all"], 200)

    def test_get_with_no_matching_records(self):
        """Test filtering with a date range that has no matching records."""
        response = self.client.get(
            self.url, {"start_date": "2025-01-01", "end_date": "2025-12-31"}
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(response.data["error"], "No volunteer hours found.")


class VolunteerDetailsAPITestCase(APITestCase):
    def setUp(self):
        # Create mock data for testing
        self.user = User.objects.create_user(username="testuser", password="testpassword")

        # Authenticate the client
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

        self.volunteer = Volunteer.objects.create(user=self.user)
        self.volunteer_yearly_hour = VolunteerYearlyHour.objects.create(
            volunteer=self.volunteer, year=datetime(2023, 1, 1), hours_worked=100
        )

        self.url = reverse("volunteer-hours-current-year")

    def test_get_volunteer_details_no_filters(self):
        # Get the current year
        self.volunteer_yearly_hour2 = VolunteerYearlyHour.objects.create(
            volunteer=self.volunteer, year=datetime.now(), hours_worked=100
        )
        # Test without any filters (should return current year's data by default)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("results", response.data)
        self.assertEqual(response.data["count"], 1)  # Assuming only 1 volunteer is created

    def test_get_volunteer_details_with_year_filter(self):
        # Test with year filter (e.g., year=2023)
        response = self.client.get(self.url, {"year": 2023})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("results", response.data)

        # Check if the volunteer's details are returned for 2023
        volunteer_data = response.data["results"][0]
        self.assertEqual(volunteer_data["id"], self.volunteer.id)
        self.assertEqual(
            volunteer_data["volunteer_hours_year"], 100
        )  # Check if the hours are returned correctly

    def test_get_volunteer_details_with_month_filter(self):
        # Test with both year and month filters (e.g., year=2023, month=1)
        response = self.client.get(self.url, {"year": 2023, "month": 1})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("results", response.data)

        # Check if the volunteer's details are returned for 2023 January
        volunteer_data = response.data["results"][0]
        self.assertEqual(volunteer_data["id"], self.volunteer.id)
        self.assertEqual(
            volunteer_data["volunteer_hours_year"], 100
        )  # Check if the hours are returned correctly

    def test_get_volunteer_details_with_date_range_filter(self):
        # Test with date range filter (e.g., start_date=2023-01-01, end_date=2023-12-31)
        response = self.client.get(
            self.url, {"start_date": "2023-01-01", "end_date": "2023-12-31"}
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("results", response.data)

        # Check if the volunteer's details are returned for the specified date range
        volunteer_data = response.data["results"][0]
        self.assertEqual(volunteer_data["id"], self.volunteer.id)
        self.assertEqual(
            volunteer_data["volunteer_hours_year"], 100
        )  # Check if the hours are returned correctly

    def test_get_volunteer_details_invalid_date_format(self):
        # Test with invalid date format for start_date and end_date
        response = self.client.get(
            self.url, {"start_date": "2023-01-32", "end_date": "2023-12-31"}
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("error", response.data)
        self.assertEqual(
            response.data["error"],
            "Invalid date format. Use YYYY-MM-DD for start_date and end_date.",
        )

    def test_get_volunteer_details_with_invalid_year(self):
        # Test with invalid year format (e.g., year=abcd)
        response = self.client.get(self.url, {"year": "abcd"})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("error", response.data)
        self.assertEqual(response.data["error"], "Invalid year format. Use YYYY.")

    def test_get_volunteer_details_empty_results(self):
        # Test when there are no volunteers in the given range
        response = self.client.get(self.url, {"year": 2024})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("results", response.data)
        self.assertEqual(response.data["count"], 0)  # Assuming no volunteer data for 2024

    def test_get_volunteer_details_with_pagination(self):
        # Assuming you've already populated the test data in the database.
        # Example of making a GET request without pagination query parameters
        response = self.client.get(self.url)

        # Check if the response is valid
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Check if the paginated response contains the necessary fields
        self.assertIn("count", response.data)
        self.assertIn("page_size", response.data)
        self.assertIn("page_number", response.data)
        self.assertIn("page_count", response.data)
        self.assertIn("results", response.data)

        # Check if 'next' and 'previous' are not present in the response
        self.assertNotIn("next", response.data)
        self.assertNotIn("previous", response.data)

    def test_get_volunteer_details_internal_server_error(self):
        # Test internal server error handling
        # Mock an exception in the view
        with self.assertRaises(Exception):
            response = self.client.get(self.url, {"year": 2023})
            self.assertEqual(response.status_code, status.HTTP_500_INTERNAL_SERVER_ERROR)
            self.assertIn("error", response.data)
