from __future__ import annotations

from datetime import datetime
from datetime import timedelta

from django.urls import reverse
from django.utils import timezone
from django.utils.timezone import make_aware
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework.test import APITestCase

from .constants import PriorityChoices as pc
from .constants import StatusChoices as sc
from .models import Role
from .models import Task
from apps.authentication.constants import UserType
from apps.authentication.models import CustomUser
from apps.collaboration.constants import OrgType
from apps.collaboration.models import Organization
from apps.event.models import Opportunity
from apps.profile.models import Volunteer
from apps.profile.models import VolunteerRegistration
from apps.profile.serializers import VolunteerSerializer


class BaseTestCase(APITestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = CustomUser.objects.create_user(
            username="testuser",
            email="test@example.com",
            password="testpass123",
            first_name="Test",
            last_name="User",
        )
        self.organization = Organization.objects.create(
            name="Test Corp",
            org_type=OrgType.CORPORATE,
            creator=self.user,
            email="corp@example.com",
            website="https://testcorp.com",
            phone_number="1234567890",
            address="123 Test St",
            country="Test Country",
            state="Test State",
            city="Test City",
            postal_code="12345",
        )
        self.client.force_authenticate(user=self.user)


class OrganizationAPITest(BaseTestCase):
    def test_create_organization(self):
        """Test creating a new organization"""
        url = reverse("organization-list")
        data = {
            "name": "New Corp",
            "org_type": OrgType.CORPORATE,
            "email": "newcorp@example.com",
            "website": "https://newcorp.com",
            "phone_number": "9876543210",
        }
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["name"], data["name"])
        self.assertEqual(response.data["creator"]["email"], self.user.email)

    def test_list_organizations(self):
        """Test listing organizations"""
        url = reverse("organization-list")
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["name"], self.organization.name)

    def test_retrieve_organization(self):
        """Test retrieving a single organization"""
        url = reverse("organization-detail", kwargs={"pk": self.organization.pk})
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["name"], self.organization.name)

    def test_update_organization(self):
        """Test updating an organization"""
        url = reverse("organization-detail", kwargs={"pk": self.organization.pk})
        data = {"name": "Updated Corp", "about": "Updated description"}
        response = self.client.patch(url, data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["name"], data["name"])

    def test_delete_organization(self):
        """Test deleting an organization"""
        url = reverse("organization-detail", kwargs={"pk": self.organization.pk})
        response = self.client.delete(url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Organization.objects.filter(pk=self.organization.pk).exists())


class RoleViewSetTest(BaseTestCase):
    def setUp(self):
        super().setUp()

        # Create a sample role to test with
        self.role_data = {
            "name": "Test Role",
            "instructions": "This is a test role.",
            "whatsapp_number": "+1234567890",
            "whatsapp_group_link": "https://example.com/whatsapp_group",
        }
        self.role = Role.objects.create(**self.role_data)
        self.url = reverse("role-list")  # URL for the role list endpoint

    def test_create_role(self):
        """
        Ensure we can create a new role with valid data.
        """
        data = {
            "name": "New Role",
            "instructions": "This is a new role.",
            "whatsapp_number": "+9876543210",
            "whatsapp_group_link": "https://example.com/new_whatsapp_group",
        }
        response = self.client.post(self.url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        # Ensure the new role is in the database
        self.assertEqual(Role.objects.count(), 2)
        new_role = Role.objects.get(id=response.data["id"])
        self.assertEqual(new_role.name, "New Role")
        self.assertEqual(new_role.instructions, "This is a new role.")

    def test_get_role_list(self):
        """
        Ensure we can retrieve a list of roles.
        """
        response = self.client.get(self.url, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)  # Since only 1 role was created in setUp
        self.assertEqual(response.data[0]["name"], "Test Role")

    def test_get_single_role(self):
        """
        Ensure we can retrieve a single role by its ID.
        """
        role_url = reverse(
            "role-detail", args=[self.role.id]
        )  # URL for the single role endpoint
        response = self.client.get(role_url, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["name"], self.role.name)

    def test_update_role(self):
        """
        Ensure we can update an existing role.
        """
        role_url = reverse("role-detail", args=[self.role.id])
        updated_data = {
            "name": "Updated Role Name",
            "instructions": "Updated instructions for the role.",
            "whatsapp_number": "+1122334455",
            "whatsapp_group_link": "https://example.com/updated_whatsapp_group",
        }
        response = self.client.put(role_url, updated_data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Ensure the role was updated in the database
        self.role.refresh_from_db()
        self.assertEqual(self.role.name, "Updated Role Name")
        self.assertEqual(self.role.instructions, "Updated instructions for the role.")

    def test_partial_update_role(self):
        """
        Ensure we can partially update an existing role.
        """
        role_url = reverse("role-detail", args=[self.role.id])
        updated_data = {"whatsapp_number": "+9999999999"}
        response = self.client.patch(role_url, updated_data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Ensure the role was partially updated in the database
        self.role.refresh_from_db()
        self.assertEqual(self.role.whatsapp_number, "+9999999999")

    def test_delete_role(self):
        """
        Ensure we can delete a role.
        """
        role_url = reverse("role-detail", args=[self.role.id])
        response = self.client.delete(role_url, format="json")
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)

        # Ensure the role is deleted from the database
        with self.assertRaises(Role.DoesNotExist):
            Role.objects.get(id=self.role.id)

    def test_unauthenticated_user_access(self):
        """
        Ensure that unauthenticated users cannot access the role endpoints.
        """
        self.client.logout()  # Log out the user to simulate unauthenticated access
        response = self.client.get(self.url, format="json")
        self.assertEqual(
            response.status_code, status.HTTP_401_UNAUTHORIZED
        )  # Should return 401 Unauthorized


class TaskViewSetTest(BaseTestCase):
    def setUp(self):
        super().setUp()

        # Create roles for testing role assignments
        self.role_1 = Role.objects.create(name="Role 1")
        self.role_2 = Role.objects.create(name="Role 2")

        # Create a sample task
        self.task_data = {
            "title": "Test Task",
            "description": "This is a test task.",
            "task_status": sc.TO_DO,
            "task_priority": pc.LOW,
        }
        self.task = Task.objects.create(**self.task_data)
        self.url = reverse("task-list")  # URL for the task list endpoint

    def test_create_task(self):
        """
        Ensure we can create a new task with valid data.
        """
        data = {
            "title": "New Task",
            "description": "This is a new task.",
            "task_status": sc.TO_DO,
            "task_priority": pc.LOW,
        }
        response = self.client.post(self.url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        # Ensure the new task is in the database
        self.assertEqual(Task.objects.count(), 2)
        new_task = Task.objects.get(id=response.data["id"])
        self.assertEqual(new_task.title, "New Task")
        self.assertEqual(new_task.description, "This is a new task.")

    def test_get_task_list(self):
        """
        Ensure we can retrieve a list of tasks.
        """
        response = self.client.get(self.url, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)  # Since only 1 task was created in setUp
        self.assertEqual(response.data[0]["title"], "Test Task")

    def test_get_single_task(self):
        """
        Ensure we can retrieve a single task by its ID.
        """
        task_url = reverse(
            "task-detail", args=[self.task.id]
        )  # URL for the single task endpoint
        response = self.client.get(task_url, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["title"], self.task.title)

    def test_update_task(self):
        """
        Ensure we can update an existing task.
        """
        task_url = reverse("task-detail", args=[self.task.id])
        updated_data = {
            "title": "Updated Task Title",
            "description": "Updated description for the task.",
            "task_status": sc.IN_PROGRESS,
            "task_priority": pc.MEDIUM,
        }
        response = self.client.put(task_url, updated_data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Ensure the task was updated in the database
        self.task.refresh_from_db()
        self.assertEqual(self.task.title, "Updated Task Title")
        self.assertEqual(self.task.description, "Updated description for the task.")

    def test_partial_update_task(self):
        """
        Ensure we can partially update an existing task.
        """
        task_url = reverse("task-detail", args=[self.task.id])
        updated_data = {"task_priority": pc.HIGH}
        response = self.client.patch(task_url, updated_data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Ensure the task was partially updated in the database
        self.task.refresh_from_db()
        self.assertEqual(self.task.task_priority, pc.HIGH)

    def test_delete_task(self):
        """
        Ensure we can delete a task.
        """
        task_url = reverse("task-detail", args=[self.task.id])
        response = self.client.delete(task_url, format="json")
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)

        # Ensure the task is deleted from the database
        with self.assertRaises(Task.DoesNotExist):
            Task.objects.get(id=self.task.id)

    def test_bulk_assign_roles(self):
        """
        Ensure we can bulk assign roles to multiple tasks.
        """
        task_ids = [self.task.id]
        role_ids = [self.role_1.id, self.role_2.id]
        url = reverse("task-assign-roles-bulk")  # URL for the bulk assign roles endpoint

        data = {"task_ids": task_ids, "role_ids": role_ids}

        response = self.client.patch(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Ensure roles are assigned to the task
        self.task.refresh_from_db()
        self.assertEqual(self.task.roles.count(), 2)  # 2 roles should be assigned
        self.assertTrue(self.role_1 in self.task.roles.all())
        self.assertTrue(self.role_2 in self.task.roles.all())

    def test_bulk_assign_roles_missing_task_ids(self):
        """
        Ensure that an error is returned when task_ids are missing in bulk assignment.
        """
        role_ids = [self.role_1.id, self.role_2.id]
        url = reverse("task-assign-roles-bulk")  # URL for the bulk assign roles endpoint

        data = {"role_ids": role_ids}

        response = self.client.patch(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            response.data["error"], "Both 'task_ids' and 'role_ids' are required."
        )

    def test_bulk_assign_roles_missing_role_ids(self):
        """
        Ensure that an error is returned when role_ids are missing in bulk assignment.
        """
        task_ids = [self.task.id]
        url = reverse("task-assign-roles-bulk")  # URL for the bulk assign roles endpoint

        data = {"task_ids": task_ids}

        response = self.client.patch(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            response.data["error"], "Both 'task_ids' and 'role_ids' are required."
        )

    def test_bulk_assign_roles_task_not_found(self):
        """
        Ensure that an error is returned when some tasks are not found in bulk assignment.
        """
        task_ids = [99999]  # Non-existent task ID
        role_ids = [self.role_1.id, self.role_2.id]
        url = reverse("task-assign-roles-bulk")  # URL for the bulk assign roles endpoint

        data = {"task_ids": task_ids, "role_ids": role_ids}

        response = self.client.patch(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(response.data["error"], "Some tasks not found.")

    def test_bulk_assign_roles_role_not_found(self):
        """
        Ensure that an error is returned when some roles are not found in bulk assignment.
        """
        task_ids = [self.task.id]
        role_ids = [99999]  # Non-existent role ID
        url = reverse("task-assign-roles-bulk")  # URL for the bulk assign roles endpoint

        data = {"task_ids": task_ids, "role_ids": role_ids}

        response = self.client.patch(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(response.data["error"], "Some roles not found.")


class OrganizationHoursAPITestCase(APITestCase):
    def setUp(self):
        # Create test user
        self.user = CustomUser.objects.create_user(
            username="testuser",
            email="test@example.com",
            password="testpass123",
            user_type=UserType.ORGANIZATIONS,
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

        # Create test organizations
        self.org1 = Organization.objects.create(
            name="Test Org 1",
            org_type=OrgType.CORPORATE,
            creator=self.user,
            email="org1@test.com",
        )

        self.org2 = Organization.objects.create(
            name="Test Org 2",
            org_type=OrgType.CORPORATE,
            creator=self.user,
            email="org2@test.com",
        )

        # Current year
        self.current_year = timezone.now().year

        # Create opportunities with different volunteering times
        self.opportunity1 = Opportunity.objects.create(
            title="Opportunity 1",
            organizer=self.org1,
            start_datetime=make_aware(datetime(self.current_year, 1, 1)),
            end_datetime=make_aware(datetime(self.current_year, 1, 2)),
            volunteering_time=timedelta(hours=5),
        )

        self.opportunity2 = Opportunity.objects.create(
            title="Opportunity 2",
            organizer=self.org1,
            start_datetime=make_aware(datetime(self.current_year, 2, 1)),
            end_datetime=make_aware(datetime(self.current_year, 2, 2)),
            volunteering_time=timedelta(hours=3),
        )

        self.opportunity3 = Opportunity.objects.create(
            title="Opportunity 3",
            organizer=self.org2,
            start_datetime=make_aware(datetime(self.current_year, 3, 1)),
            end_datetime=make_aware(datetime(self.current_year, 3, 2)),
            volunteering_time=timedelta(hours=4),
        )

        # Previous year opportunity
        self.past_opportunity = Opportunity.objects.create(
            title="Past Opportunity",
            organizer=self.org1,
            start_datetime=make_aware(datetime(self.current_year - 1, 1, 1)),
            end_datetime=make_aware(datetime(self.current_year - 1, 1, 2)),
            volunteering_time=timedelta(hours=2),
        )

        self.url = reverse("organization-hours")

    def test_get_organization_hours_current_year(self):
        """Test getting organization hours for current year without parameters"""
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        results = response.data["results"]

        # Org1 should be first with 8 hours total (5 + 3)
        self.assertEqual(results[0]["organization"]["email"], "org1@test.com")
        self.assertEqual(results[0]["total_volunteering_time"], "08:00:00")
        self.assertEqual(results[0]["event_count"], 2)

        # Org2 should be second with 4 hours
        self.assertEqual(results[1]["organization"]["email"], "org2@test.com")
        self.assertEqual(results[1]["total_volunteering_time"], "04:00:00")
        self.assertEqual(results[1]["event_count"], 1)

    def test_get_organization_hours_specific_year(self):
        """Test getting organization hours for a specific year"""
        response = self.client.get(f"{self.url}?year={self.current_year - 1}")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        results = response.data["results"]

        # Only past opportunity should be included
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["organization"]["email"], "org1@test.com")
        self.assertEqual(results[0]["total_volunteering_time"], "02:00:00")
        self.assertEqual(results[0]["event_count"], 1)

    def test_get_organization_hours_date_range(self):
        """Test getting organization hours for a specific date range"""
        start_date = f"{self.current_year}-01-01"
        end_date = f"{self.current_year}-02-28"

        response = self.client.get(f"{self.url}?start_date={start_date}&end_date={end_date}")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        results = response.data["results"]

        # Should only include opportunities 1 and 2
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["organization"]["email"], "org1@test.com")
        self.assertEqual(results[0]["total_volunteering_time"], "08:00:00")
        self.assertEqual(results[0]["event_count"], 2)

    def test_invalid_date_format(self):
        """Test response with invalid date format"""
        response = self.client.get(f"{self.url}?start_date=01-01-2023&end_date=02-28-2023")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("Invalid date format", response.data["error"])

    def test_invalid_year(self):
        """Test response with invalid year"""
        response = self.client.get(f"{self.url}?year=invalid")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_no_opportunities_found(self):
        """Test response when no opportunities found for given filters"""
        response = self.client.get(f"{self.url}?year={self.current_year + 1}")

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertIn("No opportunities found", response.data["error"])

    def test_pagination(self):
        """Test pagination of results with custom pagination class"""
        # Create more organizations and opportunities to test pagination
        for i in range(15):
            org = Organization.objects.create(
                name=f"Test Org {i+3}",
                org_type=OrgType.CORPORATE,
                creator=self.user,
                email=f"org{i+3}@test.com",
            )
            Opportunity.objects.create(
                title=f"Opportunity {i+4}",
                organizer=org,
                start_datetime=make_aware(datetime(self.current_year, 1, 1)),
                end_datetime=make_aware(datetime(self.current_year, 1, 2)),
                volunteering_time=timedelta(hours=1),
            )

        # Test first page
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["page_size"], 10)
        self.assertEqual(response.data["page_number"], 1)
        self.assertEqual(len(response.data["results"]), 10)
        self.assertEqual(response.data["count"], 17)
        self.assertEqual(response.data["page_count"], 10)

        # Test second page
        response = self.client.get(f"{self.url}?page=2")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["page_size"], 10)
        self.assertEqual(response.data["page_number"], 2)
        self.assertEqual(len(response.data["results"]), 7)
        self.assertEqual(response.data["count"], 17)
        self.assertEqual(response.data["page_count"], 7)

    def test_pagination_custom_page_size(self):
        """Test pagination with custom page size"""
        # Create test data
        for i in range(15):
            org = Organization.objects.create(
                name=f"Test Org {i+3}",
                org_type=OrgType.CORPORATE,
                creator=self.user,
                email=f"org{i+3}@test.com",
            )
            Opportunity.objects.create(
                title=f"Opportunity {i+4}",
                organizer=org,
                start_datetime=make_aware(datetime(self.current_year, 1, 1)),
                end_datetime=make_aware(datetime(self.current_year, 1, 2)),
                volunteering_time=timedelta(hours=1),
            )

        # Test with custom page size
        response = self.client.get(f"{self.url}?page_size=5")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["page_size"], 5)
        self.assertEqual(response.data["page_number"], 1)
        self.assertEqual(len(response.data["results"]), 5)
        self.assertEqual(response.data["count"], 17)
        self.assertEqual(response.data["page_count"], 5)

    def test_pagination_invalid_page(self):
        """Test pagination with invalid page number"""
        # Create some test data
        for i in range(5):
            org = Organization.objects.create(
                name=f"Test Org {i+3}",
                org_type=OrgType.CORPORATE,
                creator=self.user,
                email=f"org{i+3}@test.com",
            )
            Opportunity.objects.create(
                title=f"Opportunity {i+4}",
                organizer=org,
                start_datetime=make_aware(datetime(self.current_year, 1, 1)),
                end_datetime=make_aware(datetime(self.current_year, 1, 2)),
                volunteering_time=timedelta(hours=1),
            )

        # Test with invalid page number
        response = self.client.get(f"{self.url}?page=999")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 0)
        self.assertEqual(response.data["page_size"], 10)
        self.assertEqual(response.data["page_number"], 999)
        self.assertEqual(response.data["page_count"], 0)
        self.assertEqual(response.data["results"], [])

    def test_pagination_max_page_size(self):
        """Test pagination with page size exceeding max limit"""
        # Create test data
        for i in range(5):
            org = Organization.objects.create(
                name=f"Test Org {i+3}",
                org_type=OrgType.CORPORATE,
                creator=self.user,
                email=f"org{i+3}@test.com",
            )
            Opportunity.objects.create(
                title=f"Opportunity {i+4}",
                organizer=org,
                start_datetime=make_aware(datetime(self.current_year, 1, 1)),
                end_datetime=make_aware(datetime(self.current_year, 1, 2)),
                volunteering_time=timedelta(hours=1),
            )

        # Test with page size exceeding max_page_size
        response = self.client.get(f"{self.url}?page_size=150")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["page_size"], 100)
        self.assertEqual(response.data["page_number"], 1)
        self.assertEqual(response.data["count"], 7)
        self.assertEqual(response.data["page_count"], 7)


class OrganizationEventsAPIViewTestCase(APITestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(
            username="testuser", email="test@example", password="testpass"
        )
        self.client = APIClient()

        self.client.force_authenticate(user=self.user)

        # Setup: Create an Organization
        self.organization = Organization.objects.create(
            name="Test Organization", creator=self.user
        )

        # Create Opportunities linked to this Organization
        self.opportunity1 = Opportunity.objects.create(
            organizer=self.organization,
            title="Test Opportunity 1",
            start_datetime="2025-01-01T00:00:00Z",
            end_datetime="2025-01-10T00:00:00Z",
        )
        self.opportunity2 = Opportunity.objects.create(
            organizer=self.organization,
            title="Test Opportunity 2",
            start_datetime="2025-01-05T00:00:00Z",
            end_datetime="2025-01-15T00:00:00Z",
        )
        self.opportunity3 = Opportunity.objects.create(
            organizer=self.organization,
            title="Special Event",
            start_datetime="2025-02-01T00:00:00Z",
            end_datetime="2025-02-10T00:00:00Z",
        )

        # Define the URL for the endpoint
        self.url = reverse("organization-events", args=[self.organization.id])

    def test_get_organization_events(self):
        """Test the retrieval of events for a specific organization"""
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["results"]), 3)

    def test_organization_not_found(self):
        """Test when the organization does not exist"""
        invalid_url = reverse("organization-events", args=[999])
        response = self.client.get(invalid_url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(response.data, {"error": "Organization not found"})

    def test_start_date_filter(self):
        """Test filtering by start_date"""
        response = self.client.get(self.url, {"start_date": "2025-01-05"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["results"]), 2)

    def test_end_date_filter(self):
        """Test filtering by end_date"""
        response = self.client.get(self.url, {"end_date": "2025-01-10"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["results"]), 1)

    def test_date_range_filter(self):
        """Test filtering by both start_date and end_date"""
        response = self.client.get(
            self.url, {"start_date": "2025-01-01", "end_date": "2025-01-10"}
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["results"]), 1)

    def test_search_filter(self):
        """Test filtering by opportunity title"""
        response = self.client.get(self.url, {"search": "Special"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["results"]), 1)

    def test_combined_filters(self):
        """Test combining date and search filters"""
        response = self.client.get(
            self.url,
            {"start_date": "2025-01-01", "end_date": "2025-01-15", "search": "Test"},
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["results"]), 2)

    def test_invalid_start_date_format(self):
        """Test invalid date format"""
        response = self.client.get(self.url, {"start_date": "01-01-2025"})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_invalid_end_date_format(self):
        """Test invalid date format"""
        response = self.client.get(self.url, {"end_date": "01-01-2025"})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_pagination_with_no_results(self):
        """Test pagination when no events match the filter"""
        response = self.client.get(self.url, {"start_date": "2026-01-01"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["results"]), 0)

    def test_pagination_empty_results(self):
        """Test pagination when no opportunities exist for the organization"""
        empty_org = Organization.objects.create(name="Empty Organization")
        empty_url = reverse("organization-events", args=[empty_org.id])
        response = self.client.get(empty_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["results"]), 0)


class OrganizationOpportunityVolunteersAPITestCase(APITestCase):
    def setUp(self):
        # Create test user and organization
        self.user = CustomUser.objects.create_user(
            email="test@example.com", username="testuser", password="testpassword"
        )
        self.user2 = CustomUser.objects.create_user(
            email="test2@example.com", username="testuser2", password="testpassword"
        )
        self.user3 = CustomUser.objects.create_user(
            email="test3@example.com", username="testuser3", password="testpassword"
        )
        self.client = APIClient()
        self.organization = Organization.objects.create(
            name="Test Organization", creator=self.user
        )

        # Create opportunities and volunteer registrations
        self.opportunity1 = Opportunity.objects.create(
            title="Opportunity 1", organizer=self.organization
        )
        self.opportunity2 = Opportunity.objects.create(
            title="Opportunity 2", organizer=self.organization
        )

        self.volunteer1 = Volunteer.objects.create(user=self.user2)
        self.volunteer2 = Volunteer.objects.create(user=self.user3)

        VolunteerRegistration.objects.create(
            volunteer=self.volunteer1, opportunity=self.opportunity1
        )
        VolunteerRegistration.objects.create(
            volunteer=self.volunteer2, opportunity=self.opportunity2
        )

        self.url = reverse("organization-opportunity-volunteers", args=[self.organization.id])
        self.client.force_authenticate(user=self.user)

    def test_get_volunteers_success(self):
        response = self.client.get(self.url)

        # Verify the response contains expected data
        total_opportunities = Opportunity.objects.filter(organizer=self.organization).count()
        volunteers = {self.volunteer1, self.volunteer2}
        serialized_volunteers = VolunteerSerializer(volunteers, many=True).data

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["results"]["total_opportunities"], total_opportunities)
        self.assertEqual(response.data["results"]["volunteers"], serialized_volunteers)

    def test_organization_not_found(self):
        invalid_url = reverse("organization-opportunity-volunteers", args=[999])
        response = self.client.get(invalid_url)

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(response.data["detail"], "No Organization matches the given query.")

    def test_user_without_permission(self):
        # Create a different user who doesn't own the organization
        other_user = CustomUser.objects.create_user(
            username="otheruser", password="otherpassword"
        )
        self.client.force_authenticate(user=other_user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            response.data["detail"],
            "You do not have permission to view this organization's opportunities.",
        )

    def test_empty_volunteer_list(self):
        # Clear all Volunteer Registrations
        VolunteerRegistration.objects.all().delete()

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["results"]["volunteers"], [])
        self.assertEqual(response.data["results"]["total_opportunities"], 2)
