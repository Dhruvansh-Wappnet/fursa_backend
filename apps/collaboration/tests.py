# from __future__ import annotations
# from django.urls import reverse
# from rest_framework import status
# from rest_framework.test import APIClient
# from rest_framework.test import APITestCase
# from apps.authentication.models import CustomUser
# from apps.collaboration.constants import OrgType
# from apps.collaboration.models import Organization
# from apps.collaboration.models import Team
# from apps.collaboration.models import TeamMember
from __future__ import annotations

from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework.test import APITestCase

from .models import Task
from apps.authentication.models import CustomUser as User
from apps.collaboration.constants import PriorityChoices
from apps.collaboration.constants import StatusChoices
from apps.collaboration.models import Organization
from apps.collaboration.models import Team

# class BaseTestCase(APITestCase):
#     def setUp(self):
#         self.client = APIClient()
#         self.user = CustomUser.objects.create_user(
#             username="testuser",
#             email="test@example.com",
#             password="testpass123",
#             first_name="Test",
#             last_name="User",
#         )
#         self.organization = Organization.objects.create(
#             name="Test Corp",
#             org_type=OrgType.CORPORATE,
#             creator=self.user,
#             email="corp@example.com",
#             website="https://testcorp.com",
#             phone_number="1234567890",
#             address="123 Test St",
#             country="Test Country",
#             state="Test State",
#             city="Test City",
#             postal_code="12345",
#         )
#         self.team = Team.objects.create(
#             name="Test Team",
#             organization=self.organization,
#             leader=self.user,
#             description="Test Team Description",
#         )
#         self.client.force_authenticate(user=self.user)
# class OrganizationAPITest(BaseTestCase):
#     def test_create_organization(self):
#         """Test creating a new organization"""
#         url = reverse("organization-list")
#         data = {
#             "name": "New Corp",
#             "org_type": OrgType.CORPORATE,
#             "email": "newcorp@example.com",
#             "website": "https://newcorp.com",
#             "phone_number": "9876543210",
#         }
#         response = self.client.post(url, data)
#         self.assertEqual(response.status_code, status.HTTP_201_CREATED)
#         self.assertEqual(response.data["name"], data["name"])
#         self.assertEqual(response.data["creator"]["email"], self.user.email)
#     def test_list_organizations(self):
#         """Test listing organizations"""
#         url = reverse("organization-list")
#         response = self.client.get(url)
#         self.assertEqual(response.status_code, status.HTTP_200_OK)
#         self.assertGreaterEqual(len(response.data), 1)
#         self.assertEqual(response.data[0]["name"], self.organization.name)
#     def test_retrieve_organization(self):
#         """Test retrieving a single organization"""
#         url = reverse("organization-detail", kwargs={"pk": self.organization.pk})
#         response = self.client.get(url)
#         self.assertEqual(response.status_code, status.HTTP_200_OK)
#         self.assertEqual(response.data["name"], self.organization.name)
#     def test_update_organization(self):
#         """Test updating an organization"""
#         url = reverse("organization-detail", kwargs={"pk": self.organization.pk})
#         data = {"name": "Updated Corp", "about": "Updated description"}
#         response = self.client.patch(url, data)
#         self.assertEqual(response.status_code, status.HTTP_200_OK)
#         self.assertEqual(response.data["name"], data["name"])
#     def test_delete_organization(self):
#         """Test deleting an organization"""
#         url = reverse("organization-detail", kwargs={"pk": self.organization.pk})
#         response = self.client.delete(url)
#         self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
#         self.assertFalse(Organization.objects.filter(pk=self.organization.pk).exists())
# class TeamAPITest(BaseTestCase):
#     def test_create_team(self):
#         """Test creating a new team"""
#         url = reverse("team-list")
#         data = {
#             "name": "New Team",
#             "organization_id": self.organization.id,
#             "leader_id": self.user.id,
#             "description": "New team description",
#         }
#         response = self.client.post(url, data)
#         self.assertEqual(response.status_code, status.HTTP_201_CREATED)
#         self.assertEqual(response.data["name"], data["name"])
#         self.assertEqual(response.data["organization"]["id"], self.organization.id)
#     def test_list_teams(self):
#         """Test listing teams"""
#         url = reverse("team-list")
#         response = self.client.get(url)
#         self.assertEqual(response.status_code, status.HTTP_200_OK)
#         self.assertGreaterEqual(len(response.data), 1)
#         self.assertEqual(response.data[0]["name"], self.team.name)
#     def test_retrieve_team(self):
#         """Test retrieving a single team"""
#         url = reverse("team-detail", kwargs={"pk": self.team.pk})
#         response = self.client.get(url)
#         self.assertEqual(response.status_code, status.HTTP_200_OK)
#         self.assertEqual(response.data["name"], self.team.name)
# class TeamMemberAPITest(BaseTestCase):
#     def setUp(self):
#         super().setUp()
#         self.team_member = TeamMember.objects.create(
#             team=self.team, user=self.user, role="Developer"
#         )
#     def test_create_team_member(self):
#         """Test creating a new team member"""
#         new_user = CustomUser.objects.create_user(
#             username="newuser", email="newuser@example.com", password="newpass123"
#         )
#         url = reverse("team-member-list")
#         data = {
#             "team_id": self.team.id,  # Changed from team to team_id
#             "user_id": new_user.id,  # Changed from user to user_id
#             "role": "Designer",
#         }
#         response = self.client.post(url, data)
#         self.assertEqual(response.status_code, status.HTTP_201_CREATED)
#         self.assertEqual(response.data["role"], data["role"])
#         self.assertEqual(response.data["team"]["id"], self.team.id)
#         self.assertEqual(response.data["user"]["email"], new_user.email)
#     def test_list_team_members(self):
#         """Test listing team members"""
#         url = reverse("team-member-list")
#         response = self.client.get(url)
#         self.assertEqual(response.status_code, status.HTTP_200_OK)
#         self.assertGreaterEqual(len(response.data), 1)
#     def test_retrieve_team_member(self):
#         """Test retrieving a single team member"""
#         url = reverse("team-member-detail", kwargs={"pk": self.team_member.pk})
#         response = self.client.get(url)
#         self.assertEqual(response.status_code, status.HTTP_200_OK)
#         self.assertEqual(response.data["role"], self.team_member.role)
# class AuthenticationTest(APITestCase):
#     def setUp(self):
#         self.client = APIClient()
#         self.url = reverse("organization-list")
#     def test_unauthorized_access(self):
#         """Test accessing API without authentication"""
#         response = self.client.get(self.url)
#         self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
#     def test_invalid_data(self):
#         """Test submitting invalid data"""
#         user = CustomUser.objects.create_user(
#             username="testuser", email="test@example.com", password="testpass123"
#         )
#         self.client.force_authenticate(user=user)
#         data = {
#             "name": "",  # Invalid: empty name
#             "email": "invalid-email",  # Invalid email format
#         }
#         response = self.client.post(self.url, data)
#         self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
# tests.py


class TaskAPITestCase(APITestCase):
    def setUp(self):
        # Create test users
        self.user = User.objects.create_user(
            username="testuser", email="test@example.com", password="testpass123"
        )
        self.other_user = User.objects.create_user(
            username="otheruser", email="other@example.com", password="testpass123"
        )

        # Create test organization and team
        self.organization = Organization.objects.create(name="Test Org", creator=self.user)
        self.team = Team.objects.create(
            name="Test Team", organization=self.organization, leader=self.user
        )

        # Set up authentication
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

        # Create test URLs
        self.task_list_url = reverse("task-list")

    def create_sample_task(self, **kwargs):
        """Helper method to create a sample task"""
        default_data = {
            "title": "Test Task",
            "description": "Test Description",
            "status": StatusChoices.TODO,
            "priority": PriorityChoices.MEDIUM,
            "team": self.team,
            "created_by": self.user,
        }
        default_data.update(kwargs)
        return Task.objects.create(**default_data)


class TaskListCreateTests(TaskAPITestCase):
    def test_create_task(self):
        """Test creating a new task"""
        data = {
            "title": "New Task",
            "description": "New Task Description",
            "status": StatusChoices.TODO,
            "priority": PriorityChoices.HIGH,
            "team": self.team.id,
        }

        response = self.client.post(self.task_list_url, data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Task.objects.count(), 1)
        self.assertEqual(Task.objects.get().title, "New Task")
        self.assertEqual(Task.objects.get().created_by, self.user)

    def test_list_tasks(self):
        """Test listing tasks"""
        # Create multiple tasks
        self.create_sample_task(title="Task 1")
        self.create_sample_task(title="Task 2")
        self.create_sample_task(title="Task 3", created_by=self.other_user)

        response = self.client.get(self.task_list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        # Should only see tasks they have access to
        self.assertEqual(len(response.data), 2)

    def test_create_task_invalid_data(self):
        """Test creating a task with invalid data"""
        data = {
            "title": "",  # Title is required
            "priority": "INVALID_PRIORITY",  # Invalid priority
        }

        response = self.client.post(self.task_list_url, data)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class TaskDetailTests(TaskAPITestCase):
    def setUp(self):
        super().setUp()
        self.task = self.create_sample_task()
        self.task_detail_url = reverse("task-detail", args=[self.task.id])

    def test_retrieve_task(self):
        """Test retrieving a specific task"""
        response = self.client.get(self.task_detail_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["title"], "Test Task")

    def test_update_task(self):
        """Test updating a task"""
        data = {
            "title": "Updated Task",
            "status": StatusChoices.IN_PROGRESS,
            "priority": PriorityChoices.HIGH,
        }

        response = self.client.patch(self.task_detail_url, data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.task.refresh_from_db()
        self.assertEqual(self.task.title, "Updated Task")
        self.assertEqual(self.task.status, StatusChoices.IN_PROGRESS)

    def test_delete_task(self):
        """Test deleting a task"""
        response = self.client.delete(self.task_detail_url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(Task.objects.count(), 0)


class TaskFilterSearchTests(TaskAPITestCase):
    def setUp(self):
        super().setUp()
        # Create tasks with different statuses and priorities
        self.task1 = self.create_sample_task(
            title="Urgent Bug Fix",
            status=StatusChoices.TODO,
            priority=PriorityChoices.URGENT,
        )
        self.task2 = self.create_sample_task(
            title="Feature Implementation",
            status=StatusChoices.IN_PROGRESS,
            priority=PriorityChoices.MEDIUM,
        )
        self.task3 = self.create_sample_task(
            title="Documentation",
            status=StatusChoices.COMPLETED,
            priority=PriorityChoices.LOW,
        )

    def test_filter_by_status(self):
        """Test filtering tasks by status"""
        response = self.client.get(f"{self.task_list_url}?status={StatusChoices.TODO}")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 3)
        self.assertEqual(response.data[0]["title"], "Urgent Bug Fix")

    def test_filter_by_priority(self):
        """Test filtering tasks by priority"""
        response = self.client.get(f"{self.task_list_url}?priority={PriorityChoices.URGENT}")
        print("resposnse: ", response.data)
        print("length of response: ", len(response.data))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 3)
        self.assertEqual(response.data[0]["title"], "Urgent Bug Fix")

    def test_search_tasks(self):
        """Test searching tasks"""
        response = self.client.get(f"{self.task_list_url}?search=bug")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 3)
        self.assertEqual(response.data[0]["title"], "Urgent Bug Fix")


class TaskPermissionTests(TaskAPITestCase):
    def test_unauthenticated_access(self):
        """Test that unauthenticated users cannot access the API"""
        self.client.force_authenticate(user=None)
        response = self.client.get(self.task_list_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_access_other_user_task(self):
        """Test that users can only access tasks they have permission for"""
        # Create a task by other user
        task = self.create_sample_task(created_by=self.other_user)
        task.team = None  # Remove team association
        task.save()

        response = self.client.get(reverse("task-detail", args=[task.id]))
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
