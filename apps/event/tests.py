from __future__ import annotations

from datetime import datetime
from datetime import timedelta

from django.urls import reverse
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

# import io
# from django.core.files.uploadedfile import SimpleUploadedFile
# from PIL import Image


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

    # def test_create_workshop_instructor_with_profile_picture(self):
    #     """Test creating a workshop instructor with a profile picture."""
    #     # Create a valid image file
    #     image = Image.new("RGB", (100, 100), color="blue")
    #     buffer = io.BytesIO()
    #     image.save(buffer, format="JPEG")
    #     buffer.seek(0)

    #     profile_picture = SimpleUploadedFile(
    #         "profile.jpg", buffer.read(), content_type="image/jpeg"
    #     )
    #     data = {
    #         "name": "Jane Doe",
    #         "qualifications": "Master in AI",
    #         "qualifications_links": "http://example.com",
    #         "workshop": self.workshop.id,
    #         "profile_picture": profile_picture,
    #     }
    #     response = self.client.post(self.url, data, format="multipart")
    #     self.assertEqual(response.status_code, status.HTTP_201_CREATED)
    #     self.assertEqual(response.data["name"], data["name"])
    #     self.assertIn("profile_picture", response.data)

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
