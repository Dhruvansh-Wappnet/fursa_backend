from __future__ import annotations

from datetime import timedelta

from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework.test import APITestCase

from apps.authentication.constants import UserType
from apps.authentication.models import CustomUser
from apps.event.models import Event
from apps.opportunity.models import LearnServeOpportunity
from apps.opportunity.models import VolunteerOpportunity
from apps.organizationprofile.models import OrganizationProfile


class CalendarViewTests(APITestCase):
    def setUp(self):
        # Create test users
        self.volunteer_user = CustomUser.objects.create_user(
            email="volunteer@test.com",
            username="volunteer_user",
            password="testpass123",
            user_type=UserType.VOLUNTEERS,
        )
        self.org_user = CustomUser.objects.create_user(
            email="org@test.com",
            username="org_user",
            password="testpass123",
            user_type=UserType.ORGANIZATIONS,
        )

        # Create organization profile for org user
        self.org_profile = OrganizationProfile.objects.create(
            user=self.org_user, company_name="Test Org"
        )

        # Create test opportunities and events
        today = timezone.now().date()

        # Volunteer opportunities
        self.vol_opp1 = VolunteerOpportunity.objects.create(
            title_en="Test Volunteer 1",
            title_ar="تطوع اختبار ١",
            start_date=today,
            end_date=today,
            start_time="09:00:00",
            end_time="12:00:00",
            is_calendar=True,
            opportunity_status="active",
            created_by=self.org_user,
        )

        self.vol_opp2 = VolunteerOpportunity.objects.create(
            title_en="Test Volunteer 2",
            title_ar="تطوع اختبار ٢",
            start_date=today + timedelta(days=7),
            end_date=today + timedelta(days=7),
            start_time="14:00:00",
            end_time="16:00:00",
            is_calendar=True,
            opportunity_status="upcoming",
            created_by=self.org_user,
        )

        # Learn opportunities
        self.learn_opp1 = LearnServeOpportunity.objects.create(
            title_en="Test Learn 1",
            title_ar="تعلم اختبار ١",
            start_date=today,
            end_date=today,
            start_time="10:00:00",
            end_time="11:00:00",
            is_calendar=True,
            opportunity_status="active",
            created_by=self.org_user,
        )

        # Events
        self.event1 = Event.objects.create(
            title_en="Test Event 1",
            title_ar="حدث اختبار ١",
            start_date=today,
            end_date=today,
            start_time="13:00:00",
            end_time="15:00:00",
            created_by=self.org_profile,
        )

        # Create registrations
        self.vol_opp1.registrations.create(user=self.volunteer_user)
        self.learn_opp1.learn_serve_registrations.create(user=self.volunteer_user)
        self.event1.event_registrations.create(user=self.volunteer_user)

        # Setup API client
        self.client = APIClient()

    def test_time_range_filtering(self):
        """Test filtering by different time ranges"""
        # Login as volunteer user
        self.client.force_authenticate(user=self.volunteer_user)

        # Test day filter
        response = self.client.get("/api/calendar/?time_range=day")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["data"]), 3)  # Should get today's items

        # Test week filter
        response = self.client.get("/api/calendar/?time_range=week")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            len(response.data["data"]), 3
        )  # Should get all items in the week except vol_opp2

        # Test month filter
        response = self.client.get("/api/calendar/?time_range=month")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            len(response.data["data"]), 3
        )  # Should get all items in the month except vol_opp2

        # Test year filter
        response = self.client.get("/api/calendar/?time_range=year")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            len(response.data["data"]), 3
        )  # Should get all items in the year except vol_opp2

    def test_item_type_filtering(self):
        """Test filtering by item type"""
        # Login as volunteer user
        self.client.force_authenticate(user=self.volunteer_user)

        # Test volunteer filter
        response = self.client.get("/api/calendar/?item_type=volunteer")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            len(response.data["data"]), 1
        )  # Should get only registered volunteer opportunity

        # Test learn filter
        response = self.client.get("/api/calendar/?item_type=learn")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["data"]), 1)  # Should get only learn opportunities

        # Test event filter
        response = self.client.get("/api/calendar/?item_type=event")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["data"]), 1)  # Should get only events

    def test_user_type_specific_filtering(self):
        """Test filtering based on user type"""
        # Test volunteer user view
        self.client.force_authenticate(user=self.volunteer_user)
        response = self.client.get("/api/calendar/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["data"]), 3)  # Should get registered items only

        # Test organization user view
        self.client.force_authenticate(user=self.org_user)
        response = self.client.get("/api/calendar/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["data"]), 4)  # Should get all created items

    def test_serializer_functionality(self):
        """Test serializer functionality"""
        # Login as volunteer user
        self.client.force_authenticate(user=self.volunteer_user)

        # Test simple format
        response = self.client.get("/api/calendar/?simple=true")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Check if response has required fields
        item = response.data["data"][0]
        self.assertIn("id", item)
        self.assertIn("title_en", item)
        self.assertIn("title_ar", item)
        self.assertIn("start_date", item)
        self.assertIn("end_date", item)
        self.assertIn("start_time", item)
        self.assertIn("end_time", item)
        self.assertIn("type", item)
        self.assertIn("status", item)
        self.assertIn("item_id", item)
        self.assertIn("opportunity_status", item)

        # Test full format
        response = self.client.get("/api/calendar/?simple=false")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Check if response has additional fields
        self.assertIn("calendar_items", response.data["data"])
        self.assertIn("grouped_by_date", response.data["data"])

    def test_pagination(self):
        """Test pagination functionality"""
        # Login as volunteer user
        self.client.force_authenticate(user=self.volunteer_user)

        # Test with pagination
        response = self.client.get("/api/calendar/?paginate=true")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("meta", response.data)
        self.assertIn("data", response.data)

        # Test without pagination
        response = self.client.get("/api/calendar/?paginate=false")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["meta"], {})

    def test_date_specific_filtering(self):
        """Test filtering by specific date range"""
        # Login as volunteer user
        self.client.force_authenticate(user=self.volunteer_user)

        today = timezone.now().date()
        start_date = today.strftime("%Y-%m-%d")
        end_date = (today + timedelta(days=7)).strftime("%Y-%m-%d")

        response = self.client.get(
            f"/api/calendar/?start_date={start_date}&end_date={end_date}"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            len(response.data["data"]), 3
        )  # Should get registered items in the date range

    def test_invalid_date_format(self):
        """Test handling of invalid date format"""
        # Login as volunteer user
        self.client.force_authenticate(user=self.volunteer_user)

        response = self.client.get("/api/calendar/?date=invalid-date")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data["code"], 400)
        self.assertIn("Invalid date format", response.data["message"])

    def test_organization_profile_not_found(self):
        """Test handling of missing organization profile"""
        # Login as organization user
        self.client.force_authenticate(user=self.org_user)

        # Delete organization profile
        self.org_profile.delete()

        response = self.client.get("/api/calendar/")
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(response.data["code"], 404)
        self.assertIn("Organization profile not found", response.data["message"])
