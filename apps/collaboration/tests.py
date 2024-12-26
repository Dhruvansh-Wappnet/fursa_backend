# from rest_framework.test import APITestCase
# from rest_framework import status
# from django.urls import reverse
# from apps.authentication.models import CustomUser as User
# from .models import Organization, Team, TeamMember
# from .constants import OrgType as ot
# class OrganizationTeamAPITestCase(APITestCase):
#     def setUp(self):
#         # Create a user
#         self.user = User.objects.create_user(
#             username="testuser", email="testuser@example.com", password="password123"
#         )
#         self.client.force_authenticate(user=self.user)  # Authenticate the user
#         self.organization = Organization.objects.create(
#             name="Test Organization",
#             org_type="Corporate",
#             creator=self.user,
#             email="org@example.com",
#         )
#         # Create a team with the organization
#         self.team = Team.objects.create(
#             name="Test Team",
#             organization=self.organization,
#             leader=self.user,
#             description="A test team for unit testing",
#         )
#         # Create a team member
#         self.team_member = TeamMember.objects.create(
#             team=self.team, user=self.user, role="Developer"
#         )
#     def test_create_organization(self):
#         url = reverse("organization-list")
#         payload = {
#             "name": "New Organization",
#             "org_type": ot.CORPORATE,
#             "creator": self.user.id,
#             "email": "neworg@example.com",
#         }
#         response = self.client.post(url, data=payload)
#         self.assertEqual(response.status_code, status.HTTP_201_CREATED)
#         self.assertEqual(response.data["name"], payload["name"])
#     def test_list_organizations(self):
#         url = reverse("organization-list")
#         response = self.client.get(url)
#         self.assertEqual(response.status_code, status.HTTP_200_OK)
#         self.assertEqual(len(response.data), 1)
#     def test_create_team(self):
#         url = reverse("team-list")
#         print("[[[[[[[[[[[[[[[[[[]]]]]]]]]]]]]]]]]]", self.organization.id)
#         payload = {
#             "name": "New Team",
#             "organization": self.organization.id,
#             # "leader": self.user.id,
#             "description": "A new team",
#         }
#         response = self.client.post(url, data=payload)
#         print("response: ", response)
#         print("=========================", response.data)
#         self.assertEqual(response.status_code, status.HTTP_201_CREATED)
#         self.assertEqual(response.data["name"], payload["name"])
#     def test_list_teams(self):
#         url = reverse("team-list")
#         response = self.client.get(url)
#         self.assertEqual(response.status_code, status.HTTP_200_OK)
#         self.assertEqual(len(response.data), 1)
#     def test_create_team_member(self):
#         url = reverse("team-member-list")
#         payload = {
#             "team": self.team.id,
#             "user": self.user.id,
#             "role": "Tester",
#         }
#         response = self.client.post(url, data=payload)
#         self.assertEqual(response.status_code, status.HTTP_201_CREATED)
#         self.assertEqual(response.data["role"], payload["role"])
#     def test_list_team_members(self):
#         url = reverse("team-member-list")
#         response = self.client.get(url)
#         self.assertEqual(response.status_code, status.HTTP_200_OK)
#         self.assertEqual(len(response.data), 1)
#     def test_update_team(self):
#         url = reverse("team-detail", args=[self.team.id])
#         payload = {
#             "name": "Updated Team",
#             "organization": self.organization.id,
#             "leader": self.user.id,
#             "description": "Updated description",
#         }
#         response = self.client.put(url, data=payload)
#         self.assertEqual(response.status_code, status.HTTP_200_OK)
#         self.assertEqual(response.data["name"], payload["name"])
#     def test_delete_team(self):
#         url = reverse("team-detail", args=[self.team.id])
#         response = self.client.delete(url)
#         self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
#     def test_delete_team_member(self):
#         url = reverse("team-member-detail", args=[self.team_member.id])
#         response = self.client.delete(url)
#         self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
from __future__ import annotations

from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework.test import APITestCase

from apps.authentication.models import CustomUser
from apps.collaboration.constants import OrgType
from apps.collaboration.models import Organization
from apps.collaboration.models import Team
from apps.collaboration.models import TeamMember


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

        self.team = Team.objects.create(
            name="Test Team",
            organization=self.organization,
            leader=self.user,
            description="Test Team Description",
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


class TeamAPITest(BaseTestCase):
    def test_create_team(self):
        """Test creating a new team"""
        url = reverse("team-list")
        data = {
            "name": "New Team",
            "organization_id": self.organization.id,
            "leader_id": self.user.id,
            "description": "New team description",
        }

        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["name"], data["name"])
        self.assertEqual(response.data["organization"]["id"], self.organization.id)

    def test_list_teams(self):
        """Test listing teams"""
        url = reverse("team-list")
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["name"], self.team.name)

    def test_retrieve_team(self):
        """Test retrieving a single team"""
        url = reverse("team-detail", kwargs={"pk": self.team.pk})
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["name"], self.team.name)


class TeamMemberAPITest(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.team_member = TeamMember.objects.create(
            team=self.team, user=self.user, role="Developer"
        )

    def test_create_team_member(self):
        """Test creating a new team member"""
        new_user = CustomUser.objects.create_user(
            username="newuser", email="newuser@example.com", password="newpass123"
        )

        url = reverse("team-member-list")
        data = {
            "team_id": self.team.id,  # Changed from team to team_id
            "user_id": new_user.id,  # Changed from user to user_id
            "role": "Designer",
        }

        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["role"], data["role"])
        self.assertEqual(response.data["team"]["id"], self.team.id)
        self.assertEqual(response.data["user"]["email"], new_user.email)

    def test_list_team_members(self):
        """Test listing team members"""
        url = reverse("team-member-list")
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(len(response.data), 1)

    def test_retrieve_team_member(self):
        """Test retrieving a single team member"""
        url = reverse("team-member-detail", kwargs={"pk": self.team_member.pk})
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["role"], self.team_member.role)


class AuthenticationTest(APITestCase):
    def setUp(self):
        self.client = APIClient()
        self.url = reverse("organization-list")

    def test_unauthorized_access(self):
        """Test accessing API without authentication"""
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_invalid_data(self):
        """Test submitting invalid data"""
        user = CustomUser.objects.create_user(
            username="testuser", email="test@example.com", password="testpass123"
        )
        self.client.force_authenticate(user=user)

        data = {
            "name": "",  # Invalid: empty name
            "email": "invalid-email",  # Invalid email format
        }

        response = self.client.post(self.url, data)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
