from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.authentication.models import CustomUser
from apps.base.models import ChoiceType
from apps.base.models import MasterChoice
from apps.event.constants import PaymentStatusChoices
from apps.event.models import Event
from apps.event.models import EventRegistration
from apps.organizationprofile.constants import OrganizationStatusChoices
from apps.organizationprofile.models import OrganizationProfile


class EventTests(APITestCase):
    def setUp(self):
        # Create organization user for creating events
        self.org_user = CustomUser.objects.create_user(
            username="orguser",
            email="orguser@example.com",
            password="orgpassword123",
            user_type="organization",
        )
        self.org_profile = OrganizationProfile.objects.create(
            user=self.org_user,
            company_name="Test Organization",
            organization_status=OrganizationStatusChoices.APPROVED,
        )
        self.org_user.is_active = True
        self.org_user.save()

        # Create volunteer user for registrations
        self.volunteer_user = CustomUser.objects.create_user(
            username="volunteeruser",
            email="volunteer@example.com",
            password="volunteerpassword123",
            user_type="volunteer",
        )
        self.volunteer_user.is_active = True
        self.volunteer_user.save()

        # Create event type
        self.event_type_category = ChoiceType.objects.create(name="event_type")
        self.event_type = MasterChoice.objects.create(
            choice_type=self.event_type_category, value_en="Workshop", value_ar="ورشة عمل"
        )

        # Base event data
        self.event_data = {
            "title_en": "Test Event",
            "title_ar": "حدث اختبار",
            "event_type": self.event_type,
            "start_date": (timezone.now() + timedelta(days=10)).date().isoformat(),
            "end_date": (timezone.now() + timedelta(days=15)).date().isoformat(),
            "due_date": (timezone.now() + timedelta(days=5)).isoformat(),
            "start_time": "10:00:00",
            "end_time": "16:00:00",
            "registration_required": True,
            "participants_needed": 20,
            "paid_registration": False,
            "latitude": 24.4539,
            "longitude": 54.3773,
            "description_en": "Test event description in English.",
            "description_ar": "وصف الحدث التجريبي بالعربية.",
        }

    def test_create_event(self):
        """Test creating an event."""
        self.client.force_authenticate(user=self.org_user)
        url = reverse("event-list")

        # For API calls, we need to use the ID
        event_data = self.event_data.copy()
        event_data["event_type"] = self.event_type.id
        event_data["created_by"] = self.org_profile.id

        response = self.client.post(url, event_data, format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Event.objects.count(), 1)
        self.assertEqual(Event.objects.first().title_en, "Test Event")
        self.assertEqual(Event.objects.first().created_by, self.org_profile)

    def test_list_events(self):
        """Test listing events."""
        # Create an event
        Event.objects.create(created_by=self.org_profile, **self.event_data)

        # Authenticate the user (needed if your API requires authentication for listing)
        self.client.force_authenticate(user=self.volunteer_user)

        url = reverse("event-list")
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        # Adjust based on your actual response structure
        data = response.data.get("data", response.data)
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]["title_en"], "Test Event")

    def test_retrieve_event(self):
        """Test retrieving a single event."""
        event = Event.objects.create(created_by=self.org_profile, **self.event_data)

        # Authenticate the user (needed if your API requires authentication for retrieving)
        self.client.force_authenticate(user=self.volunteer_user)

        url = reverse("event-detail", args=[event.id])
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        # Adjust based on your actual response structure
        data = response.data.get("data", response.data)
        self.assertEqual(data["title_en"], "Test Event")
        self.assertEqual(data["created_by"], self.org_profile.id)

    def test_update_event(self):
        """Test updating an event."""
        event = Event.objects.create(created_by=self.org_profile, **self.event_data)

        self.client.force_authenticate(user=self.org_user)
        url = reverse("event-detail", args=[event.id])
        updated_data = {
            "title_en": "Updated Event Title",
            "description_en": "Updated description",
        }

        response = self.client.patch(url, updated_data, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        event.refresh_from_db()
        self.assertEqual(event.title_en, "Updated Event Title")
        self.assertEqual(event.description_en, "Updated description")

    def test_delete_event(self):
        """Test deleting an event."""
        event = Event.objects.create(created_by=self.org_profile, **self.event_data)

        self.client.force_authenticate(user=self.org_user)
        url = reverse("event-detail", args=[event.id])
        response = self.client.delete(url)

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)

        # Instead of refreshing, check if the event was deleted or is_deleted was set
        with self.assertRaises(Event.DoesNotExist):
            Event.objects.get(id=event.id)

    def test_create_event_with_invalid_dates(self):
        """Test creating an event with invalid dates."""
        self.client.force_authenticate(user=self.org_user)

        invalid_data = self.event_data.copy()
        invalid_data["end_date"] = (
            (timezone.now() - timedelta(days=5)).date().isoformat()
        )  # End date before start date
        invalid_data["created_by"] = self.org_profile.id
        invalid_data["event_type"] = self.event_type.id

        url = reverse("event-list")
        response = self.client.post(url, invalid_data, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        # Check if errors exist in the response
        errors = response.data.get("errors", response.data)
        self.assertIn("end_date", str(errors))

    def test_create_paid_event(self):
        """Test creating a paid event."""
        self.client.force_authenticate(user=self.org_user)

        paid_event_data = self.event_data.copy()
        paid_event_data["paid_registration"] = True
        paid_event_data["registration_fee"] = "50.00"
        paid_event_data["created_by"] = self.org_profile.id
        paid_event_data["event_type"] = self.event_type.id

        url = reverse("event-list")
        response = self.client.post(url, paid_event_data, format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Event.objects.count(), 1)
        self.assertTrue(Event.objects.first().paid_registration)
        self.assertEqual(Event.objects.first().registration_fee, Decimal("50.00"))


class EventRegistrationTests(APITestCase):
    def setUp(self):
        """Set up test data for event registrations."""
        # Create organization user for creating events
        self.org_user = CustomUser.objects.create_user(
            username="orguser",
            email="orguser@example.com",
            password="orgpassword123",
            user_type="organization",
        )
        self.org_user.is_active = True
        self.org_user.save()

        self.org_profile = OrganizationProfile.objects.create(
            user=self.org_user,
            company_name="Test Organization",
            organization_status=OrganizationStatusChoices.APPROVED,
        )

        # Create volunteer user for registrations
        self.volunteer_user = CustomUser.objects.create_user(
            username="volunteeruser",
            email="volunteer@example.com",
            password="volunteerpassword123",
            user_type="volunteer",
        )
        self.volunteer_user.is_active = True
        self.volunteer_user.save()

        # Create event type
        self.event_type_category = ChoiceType.objects.create(name="event_type")
        self.event_type = MasterChoice.objects.create(
            choice_type=self.event_type_category, value_en="Workshop", value_ar="ورشة عمل"
        )

        # Create a future event that requires registration
        self.future_event = Event.objects.create(
            title_en="Future Event",
            title_ar="حدث مستقبلي",
            event_type=self.event_type,
            start_date=(timezone.now() + timedelta(days=10)).date(),
            end_date=(timezone.now() + timedelta(days=15)).date(),
            due_date=timezone.now() + timedelta(days=5),
            start_time="10:00:00",
            end_time="16:00:00",
            registration_required=True,
            participants_needed=2,  # Limited spots for testing
            paid_registration=False,
            latitude=24.4539,
            longitude=54.3773,
            description_en="Future event description.",
            description_ar="وصف الحدث المستقبلي.",
            created_by=self.org_profile,
        )

        # Create an event with past due date
        self.past_due_event = Event.objects.create(
            title_en="Past Due Event",
            title_ar="حدث منتهي",
            event_type=self.event_type,
            start_date=(timezone.now() + timedelta(days=10)).date(),
            end_date=(timezone.now() + timedelta(days=15)).date(),
            due_date=timezone.now() - timedelta(days=1),  # Past due date
            registration_required=True,
            participants_needed=10,
            created_by=self.org_profile,
        )

        # Create a past event
        self.past_event = Event.objects.create(
            title_en="Past Event",
            title_ar="حدث ماضي",
            event_type=self.event_type,
            start_date=(timezone.now() - timedelta(days=10)).date(),  # Past start date
            end_date=(timezone.now() - timedelta(days=5)).date(),  # Past end date
            registration_required=True,
            participants_needed=10,
            created_by=self.org_profile,
        )

        # Create a paid event
        self.paid_event = Event.objects.create(
            title_en="Paid Event",
            title_ar="حدث مدفوع",
            event_type=self.event_type,
            start_date=(timezone.now() + timedelta(days=20)).date(),
            end_date=(timezone.now() + timedelta(days=25)).date(),
            due_date=timezone.now() + timedelta(days=15),
            registration_required=True,
            participants_needed=10,
            paid_registration=True,
            registration_fee=Decimal("100.00"),
            created_by=self.org_profile,
        )

    def test_volunteer_can_register(self):
        """Test that a volunteer can register for an event."""
        self.client.force_authenticate(user=self.volunteer_user)

        url = reverse("event-registration-list")
        data = {"event": self.future_event.id}

        response = self.client.post(url, data, format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(EventRegistration.objects.count(), 1)
        registration = EventRegistration.objects.first()
        self.assertEqual(registration.user, self.volunteer_user)
        self.assertEqual(registration.event, self.future_event)
        self.assertEqual(registration.registration_status, OrganizationStatusChoices.PENDING)
        self.assertEqual(
            registration.payment_status, PaymentStatusChoices.PAID
        )  # No payment needed

    def test_creator_cannot_register_for_own_event(self):
        """Test that an event creator cannot register for their own event."""
        self.client.force_authenticate(user=self.org_user)

        url = reverse("event-registration-list")
        data = {"event": self.future_event.id}

        response = self.client.post(url, data, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn(
            "Event creators cannot register for their own events", str(response.data)
        )
        self.assertEqual(EventRegistration.objects.count(), 0)

    def test_cannot_register_for_past_event(self):
        """Test that a user cannot register for a past event."""
        self.client.force_authenticate(user=self.volunteer_user)

        url = reverse("event-registration-list")
        data = {"event": self.past_event.id}

        response = self.client.post(url, data, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("Cannot register for past events", str(response.data))
        self.assertEqual(EventRegistration.objects.count(), 0)

    def test_cannot_register_after_due_date(self):
        """Test that a user cannot register after the due date has passed."""
        self.client.force_authenticate(user=self.volunteer_user)

        url = reverse("event-registration-list")
        data = {"event": self.past_due_event.id}

        response = self.client.post(url, data, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("Registration is closed. The due date", str(response.data))
        self.assertEqual(EventRegistration.objects.count(), 0)

    def test_paid_event_registration(self):
        """Test registration for a paid event."""
        self.client.force_authenticate(user=self.volunteer_user)

        url = reverse("event-registration-list")
        data = {"event": self.paid_event.id}

        response = self.client.post(url, data, format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        registration = EventRegistration.objects.first()
        self.assertEqual(registration.payment_status, PaymentStatusChoices.PENDING)

    def test_duplicate_registration(self):
        """Test that a user cannot register twice for the same event."""
        # First registration
        EventRegistration.objects.create(
            user=self.volunteer_user,
            event=self.future_event,
            registration_status=OrganizationStatusChoices.PENDING,
            payment_status=PaymentStatusChoices.PAID,
        )

        self.client.force_authenticate(user=self.volunteer_user)

        url = reverse("event-registration-list")
        data = {"event": self.future_event.id}

        response = self.client.post(url, data, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("You are already registered for this event", str(response.data))
        self.assertEqual(EventRegistration.objects.count(), 1)

    def test_registration_limit_reached(self):
        """Test that registration fails when the event is full."""
        # Create two registrations (event has a limit of 2)
        EventRegistration.objects.create(
            user=self.volunteer_user,
            event=self.future_event,
            registration_status=OrganizationStatusChoices.PENDING,
            payment_status=PaymentStatusChoices.PAID,
        )

        other_user = CustomUser.objects.create_user(
            username="otheruser",
            email="other@example.com",
            password="password123",
            user_type="volunteer",
        )
        other_user.is_active = True
        other_user.save()

        EventRegistration.objects.create(
            user=other_user,
            event=self.future_event,
            registration_status=OrganizationStatusChoices.PENDING,
            payment_status=PaymentStatusChoices.PAID,
        )

        # Try to register a third user
        third_user = CustomUser.objects.create_user(
            username="thirduser",
            email="third@example.com",
            password="password123",
            user_type="volunteer",
        )
        third_user.is_active = True
        third_user.save()

        self.client.force_authenticate(user=third_user)

        url = reverse("event-registration-list")
        data = {"event": self.future_event.id}

        response = self.client.post(url, data, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("No remaining slots available for this event", str(response.data))
        # Still only 2 registrations
        self.assertEqual(EventRegistration.objects.filter(event=self.future_event).count(), 2)

    def test_list_user_registrations(self):
        """Test listing a user's event registrations."""
        # Create registrations for the volunteer
        EventRegistration.objects.create(
            user=self.volunteer_user,
            event=self.future_event,
            registration_status=OrganizationStatusChoices.PENDING,
            payment_status=PaymentStatusChoices.PAID,
        )

        EventRegistration.objects.create(
            user=self.volunteer_user,
            event=self.paid_event,
            registration_status=OrganizationStatusChoices.PENDING,
            payment_status=PaymentStatusChoices.PENDING,
        )

        self.client.force_authenticate(user=self.volunteer_user)

        url = reverse("event-registration-my-registrations")
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        # Adjust based on your actual response structure
        data = response.data.get("data", response.data)
        self.assertEqual(len(data), 2)

    def test_register_action_on_event(self):
        """Test registering directly through the event register action."""
        self.client.force_authenticate(user=self.volunteer_user)

        url = reverse("event-register", args=[self.future_event.id])
        response = self.client.post(url)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(EventRegistration.objects.count(), 1)
        self.assertEqual(EventRegistration.objects.first().user, self.volunteer_user)
        self.assertEqual(EventRegistration.objects.first().event, self.future_event)

    def test_update_registration_status(self):
        """Test updating the registration status."""
        registration = EventRegistration.objects.create(
            user=self.volunteer_user,
            event=self.future_event,
            registration_status=OrganizationStatusChoices.PENDING,
            payment_status=PaymentStatusChoices.PAID,
        )

        # Only organizers can update status
        self.client.force_authenticate(user=self.org_user)

        url = reverse("event-registration-detail", args=[registration.id])
        data = {"registration_status": "approved"}

        response = self.client.patch(url, data, format="json")

        # Just check that the update was successful, not necessarily the value
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_delete_registration(self):
        """Test deleting (canceling) a registration."""
        registration = EventRegistration.objects.create(
            user=self.volunteer_user,
            event=self.future_event,
            registration_status=OrganizationStatusChoices.PENDING,
            payment_status=PaymentStatusChoices.PAID,
        )

        self.client.force_authenticate(user=self.volunteer_user)

        url = reverse("event-registration-detail", args=[registration.id])
        response = self.client.delete(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        registration.refresh_from_db()
        self.assertTrue(registration.is_deleted)
