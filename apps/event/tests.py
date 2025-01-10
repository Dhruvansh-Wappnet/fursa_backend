from __future__ import annotations

import io
from datetime import datetime
from datetime import timedelta
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from PIL import Image
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework.test import APITestCase

from .constants import EventStatus as es
from .constants import EventType as et
from .models import Opportunity
from .models import Organization
from .models import Sponsor
from .models import Tag
from .models import Workshop
from .models import WorkshopInstructor
from apps.authentication.models import CustomUser
from apps.profile.models import Volunteer

# from unittest.mock import MagicMock
# from .models import WorkshopImage


class OpportunityViewSetTestCase(APITestCase):
    def setUp(self):
        """
        Set up initial data for testing
        """
        # Create test user
        self.client = APIClient()
        self.user = CustomUser.objects.create_user(
            username="testuser",
            email="test@example.com",
            password="testpass123",
            first_name="Test",
            last_name="User",
        )

        self.volunteer_profile = Volunteer.objects.create(
            user=self.user,
            volunteer_role="Volunteer",
            total_volunteer_hours=50.0,
            skill="Python",
            interest="Tech",
            causes="Tech for good",
        )

        self.user.save()

        self.client.force_authenticate(user=self.user)

        # Create test organization
        self.organization = Organization.objects.create(name="Test Org")

        # Create test tags
        self.tag1 = Tag.objects.create(name="Health")
        self.tag2 = Tag.objects.create(name="Education")

        # Create test sponsors
        self.sponsor = Sponsor.objects.create(name="Test Sponsor")

        # Create test opportunity
        self.opportunity = Opportunity.objects.create(
            title="Volunteer Opportunity 1",
            event_type=et.OPPORTUNITY,
            event_status=es.UPCOMING,
            start_datetime=datetime.now(),
            end_datetime=datetime.now() + timedelta(hours=2),
            location="Test Location",
            organizer=self.organization,
            skills_required="Python",
            causes="Tech for good",
            volunteers_needed=5,
            is_published=True,
            volunteering_time=timedelta(hours=1),
        )
        self.opportunity.tags.add(self.tag1, self.tag2)
        self.opportunity.sponsors.add(self.sponsor)

        # API URL
        self.url = reverse("opportunity-list")

    def test_opportunity_create_authenticated(self):
        """
        Test creating a new opportunity as an authenticated user.
        """
        data = {
            "title": "New Volunteer Opportunity",
            "event_type": et.OPPORTUNITY,
            "event_status": es.UPCOMING,
            "start_datetime": (datetime.now() + timedelta(hours=1)).isoformat(),
            "end_datetime": (datetime.now() + timedelta(hours=3)).isoformat(),
            "location": "New Location",
            "organizer": self.organization.id,
            "skills_required": "JavaScript",
            "causes": "Tech for good",
            "volunteers_needed": 3,
            "is_published": True,
            "volunteering_time": "1:30:00",
        }

        response = self.client.post(self.url, data, format="json")

        # Check response status
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        # Check the new opportunity in the response data
        self.assertEqual(response.data["title"], "New Volunteer Opportunity")
        self.assertEqual(response.data["location"], "New Location")
        self.assertEqual(response.data["skills_required"], "JavaScript")
        self.assertEqual(response.data["volunteers_needed"], 3)

    def test_opportunity_update_authenticated(self):
        """
        Test updating an existing opportunity as an authenticated user.
        """
        # Update opportunity data
        update_data = {
            "title": "Updated Volunteer Opportunity",
            "event_type": et.OPPORTUNITY,
            "event_status": es.COMPLETED,
            "start_datetime": (datetime.now() + timedelta(hours=1)).isoformat(),
            "end_datetime": (datetime.now() + timedelta(hours=3)).isoformat(),
            "organizer": self.organization.id,
            "location": "Updated Location",
            "skills_required": "Python, Django",
            "volunteers_needed": 10,
            "is_published": False,
        }

        # Set URL for updating specific opportunity
        update_url = reverse("opportunity-detail", kwargs={"pk": self.opportunity.id})

        response = self.client.put(update_url, update_data, format="json")

        # Check response status
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Check that the opportunity is updated
        self.opportunity.refresh_from_db()
        self.assertEqual(self.opportunity.title, "Updated Volunteer Opportunity")
        self.assertEqual(self.opportunity.location, "Updated Location")
        self.assertEqual(self.opportunity.skills_required, "Python, Django")
        self.assertEqual(self.opportunity.volunteers_needed, 10)
        self.assertFalse(self.opportunity.is_published)
        self.assertEqual(self.opportunity.event_status, es.COMPLETED)

    def test_opportunity_update_invalid_event_status(self):
        """
        Test updating an opportunity with an invalid event_status.
        """
        # Update data with invalid event status
        invalid_data = {
            "title": "Invalid Opportunity Update",
            "event_status": "INVALID_STATUS",  # Invalid status
        }

        update_url = reverse("opportunity-detail", kwargs={"pk": self.opportunity.id})

        response = self.client.put(update_url, invalid_data, format="json")

        # Check response status
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        # Ensure the opportunity has not been updated
        self.opportunity.refresh_from_db()
        self.assertNotEqual(self.opportunity.title, "Invalid Opportunity Update")

    def test_opportunity_list_authenticated(self):
        """
        Test that an authenticated user can retrieve the list of opportunities.
        """
        # Authenticate the user
        # self.client.login(username="testuser", password="testpassword")

        response = self.client.get(self.url)
        # Check response status
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["results"]), 1)  # Should return one opportunity

    def test_opportunity_filter_by_is_published(self):
        """
        Test filtering opportunities by is_published query parameter.
        """
        # self.client.login(username="testuser", password="testpassword")

        # Filter by is_published=True
        response = self.client.get(self.url, {"is_published": "true"})

        # Check response status
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["results"]), 1)  # Opportunity should be returned

        # Filter by is_published=False
        response = self.client.get(self.url, {"is_published": "false"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            len(response.data["results"]), 0
        )  # No opportunities with is_published=False

    def test_opportunity_filter_by_location(self):
        """
        Test filtering opportunities by location query parameter.
        """
        # self.client.login(username="testuser", password="testpassword")

        # Filter by location
        response = self.client.get(self.url, {"location": "Test Location"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            len(response.data["results"]), 1
        )  # Opportunity with matching location

        response = self.client.get(self.url, {"location": "Invalid Location"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["results"]), 0)  # No matching opportunities

    def test_opportunity_filter_by_event_status(self):
        """
        Test filtering opportunities by event status query parameter.
        """
        # self.client.login(username="testuser", password="testpassword")

        # Filter by valid event status
        response = self.client.get(self.url, {"event_status": es.UPCOMING})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            len(response.data["results"]), 1
        )  # Opportunity with matching event status

        # Filter by invalid event status
        response = self.client.get(self.url, {"event_status": "COMPLETED"})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_opportunity_filter_by_volunteering_time(self):
        """
        Test filtering opportunities by volunteering time query parameter.
        """
        # self.client.login(username="testuser", password="testpassword")

        # Filter by min_volunteering_time
        response = self.client.get(self.url, {"min_volunteering_time": 1})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            len(response.data["results"]), 1
        )  # Opportunity with volunteering time >= 1 hour

        # Filter by max_volunteering_time
        response = self.client.get(self.url, {"max_volunteering_time": 3})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            len(response.data["results"]), 1
        )  # Opportunity with volunteering time <= 3 hours

        # Filter with invalid format for time
        response = self.client.get(self.url, {"min_volunteering_time": "invalid"})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_opportunity_filter_by_skills_required(self):
        """
        Test filtering opportunities by skills required based on volunteer skills.
        """
        # self.client.login(username="testuser", password="testpassword")

        # Filter by matching skills
        response = self.client.get(self.url, {"expertise": "true"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["results"]), 1)  # Opportunity with matching skill

        # Filter by non-matching skills (assuming no skill match)
        self.user.volunteer_profile.skill = "JavaScript"
        self.user.volunteer_profile.save()
        response = self.client.get(self.url, {"expertise": "true"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["results"]), 0)  # No matching opportunities

    def test_opportunity_filter_by_tags(self):
        """
        Test filtering opportunities by tags.
        """
        # self.client.login(username="testuser", password="testpassword")

        # Filter by tag name
        response = self.client.get(self.url, {"tags": "Health"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["results"]), 1)  # Opportunity with matching tag

        response = self.client.get(self.url, {"tags": "Nonexistent"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            len(response.data["results"]), 0
        )  # No opportunities with the tag "Nonexistent"

    def test_opportunity_filter_by_dates(self):
        """
        Test filtering opportunities by start_date and end_date query parameters.
        """
        # self.client.login(username="testuser", password="testpassword")

        # Filter by start_date
        start_date = datetime.now().strftime("%Y-%m-%d")
        response = self.client.get(self.url, {"start_date": start_date})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["results"]), 1)  # Opportunity within date range

        # Filter by end_date
        end_date = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
        response = self.client.get(self.url, {"end_date": end_date})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["results"]), 1)  # Opportunity within date range

    def test_opportunity_validation_for_invalid_event_status(self):
        """
        Test validation error when providing an invalid event_status in the query parameter.
        """
        # self.client.login(username="testuser", password="testpassword")

        # Invalid event_status
        response = self.client.get(self.url, {"event_status": "invalid_status"})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class WorkshopViewSetListTestCase(APITestCase):
    def setUp(self):
        """Set up test data for all test cases."""
        self.url = reverse("workshop-list")

        self.client = APIClient()
        self.user = CustomUser.objects.create_user(
            username="testuser",
            email="test@example.com",
            password="testpass123",
            first_name="Test",
            last_name="User",
        )

        self.volunteer_profile = Volunteer.objects.create(
            user=self.user,
            volunteer_role="Volunteer",
            total_volunteer_hours=50.0,
            skill="Python",
            interest="Tech",
            causes="Tech for good",
        )

        self.user.save()

        self.client.force_authenticate(user=self.user)

        self.tag1 = Tag.objects.create(name="technology")
        # Create test workshops
        self.workshop1 = Workshop.objects.create(
            organizer=self.volunteer_profile,
            title="Tech Workshop",
            location="New York",
            is_published=True,
            event_type=et.WORKSHOP,
            event_status=es.UPCOMING,
            start_datetime=datetime.now(),
            end_datetime=datetime.now() + timedelta(hours=2),
        )
        self.workshop1.tags.add(self.tag1)

        self.tag2 = Tag.objects.create(name="art")

        self.workshop2 = Workshop.objects.create(
            organizer=self.volunteer_profile,
            title="Art Workshop",
            location="Los Angeles",
            is_published=False,
            event_type=et.WORKSHOP,
            event_status=es.COMPLETED,
            start_datetime=datetime.now(),
            end_datetime=datetime.now() + timedelta(hours=3),
        )
        self.workshop2.tags.add(self.tag2)

    def test_create_workshop(self):
        """Test creating a new workshop."""
        data = {
            "title": "New Workshop",
            "location": "San Francisco",
            "is_published": True,
            "event_type": et.WORKSHOP,
            "event_status": es.UPCOMING,
            "start_datetime": datetime.now().isoformat(),
            "end_datetime": (datetime.now() + timedelta(hours=2)).isoformat(),
            "tags": [self.tag1.id],
            "organizer": self.volunteer_profile.id,
        }
        response = self.client.post(self.url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Workshop.objects.count(), 3)
        self.assertEqual(Workshop.objects.last().title, "New Workshop")

    def test_update_workshop(self):
        """Test updating an existing workshop."""
        update_url = reverse("workshop-detail", kwargs={"pk": self.workshop1.pk})
        data = {
            "title": "Updated Tech Workshop",
            "location": "Boston",
            "is_published": False,
            "event_status": es.COMPLETED,
        }
        response = self.client.patch(update_url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.workshop1.refresh_from_db()
        self.assertEqual(self.workshop1.title, "Updated Tech Workshop")
        self.assertEqual(self.workshop1.location, "Boston")
        self.assertFalse(self.workshop1.is_published)
        self.assertEqual(self.workshop1.event_status, es.COMPLETED)

    def test_retrieve_all_workshops(self):
        """Test retrieving all workshops."""
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["results"]), 2)

    def test_filter_by_is_published(self):
        """Test filtering workshops by is_published."""
        response = self.client.get(self.url + "?is_published=true")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["results"]), 1)
        self.assertEqual(response.data["results"][0]["title"], "Tech Workshop")

    def test_filter_by_location(self):
        """Test filtering workshops by location."""
        response = self.client.get(self.url + "?location=New York")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["results"]), 1)
        self.assertEqual(response.data["results"][0]["location"], "New York")

    def test_filter_by_event_status(self):
        """Test filtering workshops by event_status."""
        response = self.client.get(self.url + f"?event_status={es.UPCOMING}")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["results"]), 1)
        self.assertEqual(response.data["results"][0]["event_status"], es.UPCOMING)

        # Invalid event_status
        response = self.client.get(self.url + "?event_status=INVALID_STATUS")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_filter_by_tags(self):
        """Test filtering workshops by tags."""
        response = self.client.get(self.url + "?tags=technology")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["results"]), 1)
        self.assertEqual(response.data["results"][0]["tags"][0]["name"], "technology")

    def test_date_filtering(self):
        """Test filtering workshops by start_date and end_date."""
        start_date = datetime.now().strftime("%Y-%m-%d")
        response = self.client.get(self.url + f"?start_date={start_date}")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["results"]), 2)

        end_date = (datetime.now() + timedelta(hours=2)).strftime("%Y-%m-%d")
        response = self.client.get(self.url + f"?end_date={end_date}")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["results"]), 2)

        end_date = (datetime.now() + timedelta(hours=3)).strftime("%Y-%m-%d")
        response = self.client.get(self.url + f"?start_date={start_date}&end_date={end_date}")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["results"]), 2)

        # Invalid start_date
        response = self.client.get(self.url + "?start_date=invalid-date")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_search_workshops(self):
        """Test searching workshops by title or organizer name."""

        response = self.client.get(self.url + "?search=Tech")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["results"]), 1)
        self.assertEqual(response.data["results"][0]["title"], "Tech Workshop")

    def test_combined_filters(self):
        """Test applying multiple filters together."""
        response = self.client.get(
            self.url + "?is_published=true&location=New York&tags=technology"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["results"]), 1)
        self.assertEqual(response.data["results"][0]["title"], "Tech Workshop")

    def test_no_workshops_found(self):
        """Test response when no workshops match the filters."""
        response = self.client.get(self.url + "?location=Nonexistent")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["results"]), 0)


class WorkshopInstructorViewSetTestCase(APITestCase):
    """Test cases for the WorkshopInstructorViewSet API."""

    def setUp(self):
        self.client = APIClient()
        self.user = CustomUser.objects.create_user(
            username="testuser",
            email="test@example.com",
            password="testpass123",
            first_name="Test",
            last_name="User",
        )

        self.volunteer_profile = Volunteer.objects.create(
            user=self.user,
            volunteer_role="Volunteer",
            total_volunteer_hours=50.0,
            skill="Python",
            interest="Tech",
            causes="Tech for good",
        )

        self.user.save()

        self.client.force_authenticate(user=self.user)

        # Create a sample workshop for testing
        self.workshop = Workshop.objects.create(
            organizer=self.volunteer_profile,
            title="Tech Workshop",
            location="New York",
            is_published=True,
            event_type=et.WORKSHOP,
            event_status=es.UPCOMING,
            start_datetime=datetime.now(),
            end_datetime=datetime.now() + timedelta(hours=2),
        )
        self.url = "/api/workshop-instructors/"

    def test_create_workshop_instructor(self):
        """Test creating a new workshop instructor."""
        data = {
            "name": "John Doe",
            "qualifications": "PhD in Computer Science",
            "qualifications_links": "http://example.com",
            "workshop": self.workshop.id,
        }
        response = self.client.post(self.url, data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["name"], data["name"])
        self.assertEqual(response.data["workshop"], data["workshop"])

    @patch("django.core.files.storage.default_storage.save")
    def test_create_workshop_instructor_with_profile_picture(self, mock_save):
        """Test creating a workshop instructor with a mocked profile picture upload."""

        # Mocking the file save method
        mock_save.return_value = "mocked/path/to/profile_picture.jpg"

        # Create a valid in-memory image
        image = Image.new("RGB", (100, 100), color="blue")
        buffer = io.BytesIO()
        image.save(buffer, format="JPEG")
        buffer.seek(0)

        # Mock image file upload
        profile_picture = SimpleUploadedFile(
            "profile.jpg", buffer.read(), content_type="image/jpeg"
        )

        data = {
            "name": "Jane Doe",
            "qualifications": "Master in AI",
            "qualifications_links": "http://example.com",
            "workshop": self.workshop.id,
            "profile_picture": profile_picture,
        }

        # Make the POST request
        response = self.client.post(self.url, data, format="multipart")

        # Assert response and data integrity
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["name"], data["name"])
        self.assertIn("profile_picture", response.data)
        self.assertIn("mocked/path/to/profile_picture.jpg", response.data["profile_picture"])

        # Verify that the save method was called
        mock_save.assert_called_once()

    def test_list_workshop_instructors(self):
        """Test retrieving a list of workshop instructors."""
        WorkshopInstructor.objects.create(
            name="John Smith",
            qualifications="Expert in Robotics",
            qualifications_links="http://example.com",
            workshop=self.workshop,
        )
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["name"], "John Smith")

    def test_retrieve_workshop_instructor(self):
        """Test retrieving a single workshop instructor."""
        instructor = WorkshopInstructor.objects.create(
            name="Alice Johnson",
            qualifications="PhD in Data Science",
            workshop=self.workshop,
        )
        response = self.client.get(f"{self.url}{instructor.id}/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["name"], instructor.name)

    def test_update_workshop_instructor(self):
        """Test updating an existing workshop instructor."""
        instructor = WorkshopInstructor.objects.create(
            name="Robert Brown",
            qualifications="Machine Learning Specialist",
            workshop=self.workshop,
        )
        data = {"name": "Robert Updated"}
        response = self.client.patch(f"{self.url}{instructor.id}/", data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["name"], "Robert Updated")

    def test_delete_workshop_instructor(self):
        """Test deleting a workshop instructor."""
        instructor = WorkshopInstructor.objects.create(
            name="Chris Green",
            qualifications="Cloud Computing Expert",
            workshop=self.workshop,
        )
        response = self.client.delete(f"{self.url}{instructor.id}/")
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(WorkshopInstructor.objects.filter(id=instructor.id).exists())

    def test_invalid_workshop_reference(self):
        """Test creating a workshop instructor with an invalid workshop ID."""
        data = {
            "name": "Invalid Workshop Test",
            "qualifications": "Invalid Test",
            "workshop": 9999,  # Nonexistent workshop ID
        }
        response = self.client.post(self.url, data)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("workshop", response.data)


# class EventListViewTestCase(APITestCase):
#     def setUp(self):
#         self.user = CustomUser.objects.create_user(
#             username="XXXXXXXX",
#             email="test@example.com",
#             password="XXXXXXXXXXX",
#             first_name="Test",
#             last_name="User",
#         )

#         self.client = APIClient()
#         self.client.force_authenticate(user=self.user)

#         self.organization = Organization.objects.create(
#             name="Test Organization", creator=self.user
#         )

#         self.volunteer = Volunteer.objects.create(user=self.user)
#         # Create sample data for testing
#         Opportunity.objects.create(
#             organizer=self.organization,
#             title="Opportunity 1",
#             is_published=True,
#             start_datetime="2025-01-01T10:00:00Z",
#             end_datetime="2025-01-01T12:00:00Z",
#         )
#         Opportunity.objects.create(
#             organizer=self.organization,
#             title="Opportunity 2",
#             is_published=True,
#             start_datetime="2025-01-02T10:00:00Z",
#             end_datetime="2025-01-02T12:00:00Z",
#         )
#         Workshop.objects.create(
#             organizer=self.volunteer,
#             title="Workshop 1",
#             is_published=True,
#             start_datetime="2025-01-01T14:00:00Z",
#             end_datetime="2025-01-01T16:00:00Z",
#         )
#         Workshop.objects.create(
#             organizer=self.volunteer,
#             title="Workshop 2",
#             is_published=True,
#             start_datetime="2025-01-02T14:00:00Z",
#             end_datetime="2025-01-02T16:00:00Z",
#         )

#     def test_get_all_events(self):
#         url = reverse("event-list")
#         response = self.client.get(url)
#         self.assertEqual(response.status_code, 200)
#         self.assertEqual(len(response.data["results"]), 4)

#     def test_get_opportunities_only(self):
#         url = reverse("event-list") + "?event_type=opportunity"
#         response = self.client.get(url)
#         self.assertEqual(response.status_code, 200)
#         self.assertEqual(
#             len(response.data["results"]), 2
#         )  # Should return only 2 opportunities
#         for event in response.data["results"]:
#             self.assertEqual(event["type"], "opportunity")

#     def test_get_workshops_only(self):
#         url = reverse("event-list") + "?event_type=workshop"
#         response = self.client.get(url)
#         self.assertEqual(response.status_code, 200)
#         self.assertEqual(
#             len(response.data["results"]), 2
#         )  # Should return only 2 workshops
#         for event in response.data["results"]:
#             self.assertEqual(event["type"], "workshop")

#     def test_no_events_for_invalid_event_type(self):
#         url = reverse("event-list") + "?event_type=conference"
#         response = self.client.get(url)
#         self.assertEqual(response.status_code, 200)
#         self.assertEqual(
#             len(response.data["results"]), 0
#         )  # Should return an empty list

#     def test_events_sorted_by_start_datetime(self):
#         # Create events with different start times
#         Opportunity.objects.create(
#             organizer=self.organization,
#             title="Opportunity 1",
#             is_published=True,
#             start_datetime="2025-01-01T10:00:00Z",
#             end_datetime="2025-01-01T12:00:00Z",
#         )
#         Opportunity.objects.create(
#             organizer=self.organization,
#             title="Opportunity 2",
#             is_published=True,
#             start_datetime="2025-01-02T10:00:00Z",
#             end_datetime="2025-01-02T12:00:00Z",
#         )
#         Workshop.objects.create(
#             organizer=self.volunteer,
#             title="Workshop 1",
#             is_published=True,
#             start_datetime="2025-01-01T14:00:00Z",
#             end_datetime="2025-01-01T16:00:00Z",
#         )
#         Workshop.objects.create(
#             organizer=self.volunteer,
#             title="Workshop 2",
#             is_published=True,
#             start_datetime="2025-01-02T14:00:00Z",
#             end_datetime="2025-01-02T16:00:00Z",
#         )

#         url = reverse("event-list")
#         response = self.client.get(url)
#         print("response: ", response.data)
#         self.assertEqual(response.status_code, 200)

#         # Check that events are sorted by start_datetime (descending order)
#         events = response.data["results"]
#         self.assertGreater(events[0]["start_datetime"], events[1]["start_datetime"])
#         self.assertGreater(events[1]["start_datetime"], events[2]["start_datetime"])
#         self.assertGreater(events[2]["start_datetime"], events[3]["start_datetime"])

#     def test_swagger_documentation(self):
#         url = reverse("event-list")  # The URL for your endpoint
#         response = self.client.get(url + "?event_type=opportunity")
#         # Ensure response is properly documented
#         self.assertEqual(response.status_code, 200)


# class WorkshopImageViewSetTestCase(APITestCase):
#     def setUp(self):
#         """
#         Set up some initial data for testing.
#         """
#         self.user = CustomUser.objects.create_user(
#             email="test@example", username="XXXXXXXX", password="XXXXXXXXXXXX"
#         )
#         self.client = APIClient()
#         self.client.force_authenticate(user=self.user)
#         self.volunteer = Volunteer.objects.create(user=self.user)

#         # Create a workshop
#         self.workshop = Workshop.objects.create(
#             organizer=self.volunteer,
#             title="Test Workshop",
#             description="Test Description",
#         )

#         # Create some WorkshopImage objects with and without images and files
#         self.image_with_file = WorkshopImage.objects.create(
#             workshop=self.workshop,
#             title="Image with file",
#             image="image_with_file.jpg",  # mock file path or real file in media folder
#             file="workshop_file.pdf",  # mock file path or real file in media folder
#         )
#         self.image_without_file = WorkshopImage.objects.create(
#             workshop=self.workshop,
#             title="Image without file",
#             image="image_without_file.jpg",  # mock file path
#             file=None,
#         )
#         self.image_without_image = WorkshopImage.objects.create(
#             workshop=self.workshop,
#             title="Image without image",
#             image=None,
#             file="workshop_file2.pdf",  # mock file path
#         )
#         self.image_empty = WorkshopImage.objects.create(
#             workshop=self.workshop,
#             title="Empty image and file",
#             image=None,
#             file=None,
#         )

#     @patch("apps.event.models.WorkshopImage.image", new_callable=MagicMock)
#     @patch("apps.event.models.WorkshopImage.file", new_callable=MagicMock)
#     def test_get_workshop_images(self, mock_image, mock_file):
#         """
#         Test that the workshop_images action returns only images with non-None values.
#         """
#         # Mock the image and file URLs to return just the file name
#         mock_image.url = "image_with_file.jpg"
#         mock_file.url = "workshop_file.pdf"

#         url = reverse(
#             "workshop-image-workshop-images", kwargs={"workshop_id": self.workshop.id}
#         )
#         response = self.client.get(url)
#         print("response: ", response.data)

#         # Check for successful response
#         self.assertEqual(response.status_code, status.HTTP_200_OK)

#         # Ensure the response contains valid image data
#         self.assertEqual(
#             len(response.data["results"]), 2
#         )  # Should include images with files or valid paths
#         self.assertEqual(response.data["results"][0]["image"], "image_with_file.jpg")
#         self.assertEqual(response.data["results"][1]["image"], "image_without_file.jpg")

#     @patch("apps.event.models.WorkshopImage.file", new_callable=MagicMock)
#     def test_get_workshop_files(self, mock_file):
#         """
#         Test that the workshop_files action returns only files with non-None values.
#         """
#         # Mock the file URL to return just the file name
#         mock_file.url = "workshop_file.pdf"

#         url = reverse(
#             "workshop-image-workshop-files", kwargs={"workshop_id": self.workshop.id}
#         )
#         response = self.client.get(url)

#         # Check for successful response
#         self.assertEqual(response.status_code, status.HTTP_200_OK)

#         # Ensure the response contains valid file data
#         self.assertIn("files", response.data)
#         self.assertEqual(
#             len(response.data["files"]), 3
#         )  # Should include files with valid paths
#         self.assertEqual(response.data["files"][0]["file"], "workshop_file.pdf")
#         self.assertEqual(response.data["files"][1]["file"], "workshop_file2.pdf")

#     @patch("apps.event.models.WorkshopImage.image.url", new_callable=MagicMock)
#     @patch("apps.event.models.WorkshopImage.file.url", new_callable=MagicMock)
#     def test_get_workshop_images_no_images(self, mock_image_url, mock_file_url):
#         """
#         Test that if no images are found (i.e., all are None or empty),
#         a NotFound exception is raised.
#         """
#         # Mock the image and file URLs to return None
#         mock_image_url.return_value = None
#         mock_file_url.return_value = None

#         # Delete all images and files
#         WorkshopImage.objects.filter(workshop=self.workshop).update(
#             image=None, file=None
#         )

#         url = reverse(
#             "workshop-image-workshop-images", kwargs={"workshop_id": self.workshop.id}
#         )
#         response = self.client.get(url)

#         # Check that the response status is 404 Not Found
#         self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
#         self.assertEqual(response.data["detail"], "No images found for this workshop.")

#     @patch("apps.event.models.WorkshopImage.file.url", new_callable=MagicMock)
#     def test_get_workshop_files_no_files(self, mock_file_url):
#         """
#         Test that if no files are found (i.e., all are None or empty),
#         a NotFound exception is raised.
#         """
#         # Mock the file URL to return None
#         mock_file_url.return_value = None

#         # Delete all files
#         WorkshopImage.objects.filter(workshop=self.workshop).update(file=None)

#         url = reverse(
#             "workshop-image-workshop-files", kwargs={"workshop_id": self.workshop.id}
#         )
#         response = self.client.get(url)

#         # Check that the response status is 404 Not Found
#         self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
#         self.assertEqual(response.data["detail"], "No files found for this workshop.")
