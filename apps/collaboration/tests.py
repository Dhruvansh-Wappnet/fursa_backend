from __future__ import annotations

from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework.test import APITestCase

from .models import Role
from .models import Task
from apps.authentication.models import CustomUser
from apps.collaboration.constants import OrgType
from apps.collaboration.models import Organization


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
            "task_status": "TODO",
            "task_priority": "LOW",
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
            "task_status": "TODO",
            "task_priority": "LOW",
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
            "task_status": "IN_PROGRESS",
            "task_priority": "MEDIUM",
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
        updated_data = {"task_priority": "HIGH"}
        response = self.client.patch(task_url, updated_data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Ensure the task was partially updated in the database
        self.task.refresh_from_db()
        self.assertEqual(self.task.task_priority, "HIGH")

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
