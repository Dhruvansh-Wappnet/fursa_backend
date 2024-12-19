from __future__ import annotations

from datetime import date

from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework.test import APITestCase

from .models import Achievement
from .models import Interest
from .models import Skill
from .models import Volunteer
from apps.authentication.models import CustomUser as User


class ModelTests(TestCase):
    def setUp(self):
        # Create test user with required username
        self.user = User.objects.create_user(
            username="testuser",
            email="test@example.com",
            password="testpass123",
            first_name="Test",
            last_name="User",
        )

        # Create test objects
        self.achievement = Achievement.objects.create(
            title="Test Achievement",
            description="Test Description",
            achieved_date=date.today(),
        )

        self.skill = Skill.objects.create(
            name="Test Skill", description="Test Skill Description"
        )

        self.interest = Interest.objects.create(
            name="Test Interest", description="Test Interest Description"
        )

        self.volunteer = Volunteer.objects.create(
            user=self.user,
            volunteer_role="Test Role",
            total_volunteer_hours=10.5,
            completed_workshops=5,
        )

    def test_achievement_creation(self):
        self.assertTrue(isinstance(self.achievement, Achievement))
        self.assertEqual(str(self.achievement), "Test Achievement")

    def test_skill_creation(self):
        self.assertTrue(isinstance(self.skill, Skill))
        self.assertEqual(str(self.skill), "Test Skill")

    def test_interest_creation(self):
        self.assertTrue(isinstance(self.interest, Interest))
        self.assertEqual(str(self.interest), "Test Interest")

    def test_volunteer_creation(self):
        self.assertTrue(isinstance(self.volunteer, Volunteer))
        self.assertEqual(str(self.volunteer), f"{self.user.email} - Test Role")

    def test_volunteer_relationships(self):
        # Test many-to-many relationships
        self.volunteer.achievements.add(self.achievement)
        self.volunteer.skills.add(self.skill)
        self.volunteer.interests.add(self.interest)

        self.assertEqual(self.volunteer.achievements.count(), 1)
        self.assertEqual(self.volunteer.skills.count(), 1)
        self.assertEqual(self.volunteer.interests.count(), 1)


class APITests(APITestCase):
    def setUp(self):
        self.client = APIClient()
        # Create test user with required username
        self.user = User.objects.create_user(
            username="testuser",
            email="test@example.com",
            password="testpass123",
            first_name="Test",
            last_name="User",
        )
        self.client.force_authenticate(user=self.user)

        # Create test objects
        self.achievement = Achievement.objects.create(
            title="Test Achievement",
            description="Test Description",
            achieved_date=date.today(),
        )

        self.skill = Skill.objects.create(
            name="Test Skill", description="Test Skill Description"
        )

        self.interest = Interest.objects.create(
            name="Test Interest", description="Test Interest Description"
        )

        self.volunteer = Volunteer.objects.create(
            user=self.user,
            volunteer_role="Test Role",
            total_volunteer_hours=10.5,
            completed_workshops=5,
        )

    def test_achievement_list(self):
        url = reverse("achievement-list")
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue("results" in response.data)
        self.assertEqual(len(response.data["results"]), 1)

    def test_achievement_detail(self):
        url = reverse("achievement-detail", kwargs={"pk": self.achievement.pk})
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["title"], "Test Achievement")

    def test_achievement_search(self):
        url = reverse("achievement-list")
        response = self.client.get(f"{url}?search=Test Achievement")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue("results" in response.data)
        self.assertEqual(len(response.data["results"]), 1)

        response = self.client.get(f"{url}?search=Nonexistent")
        self.assertEqual(len(response.data["results"]), 0)

    def test_skill_list(self):
        url = reverse("skill-list")
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue("results" in response.data)
        self.assertEqual(len(response.data["results"]), 1)

    def test_skill_detail(self):
        url = reverse("skill-detail", kwargs={"pk": self.skill.pk})
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["name"], "Test Skill")

    def test_interest_list(self):
        url = reverse("interest-list")
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue("results" in response.data)
        self.assertEqual(len(response.data["results"]), 1)

    def test_interest_detail(self):
        url = reverse("interest-detail", kwargs={"pk": self.interest.pk})
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["name"], "Test Interest")

    def test_volunteer_detail(self):
        url = reverse("volunteer-detail", kwargs={"id": self.volunteer.id})
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["volunteer_role"], "Test Role")
        self.assertEqual(response.data["total_volunteer_hours"], 10.5)
        self.assertEqual(response.data["completed_workshops"], 5)

    def test_volunteer_update(self):
        url = reverse("volunteer-detail", kwargs={"id": self.volunteer.id})
        update_data = {
            "total_volunteer_hours": 15.5,
            "completed_workshops": 6,
            "achievements": [self.achievement.id],
            "skills": [self.skill.id],
            "interests": [self.interest.id],
        }
        response = self.client.patch(url, update_data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(float(response.data["total_volunteer_hours"]), 15.5)
        self.assertEqual(response.data["completed_workshops"], 6)
        self.assertEqual(len(response.data["achievements"]), 1)
        self.assertEqual(len(response.data["skills"]), 1)
        self.assertEqual(len(response.data["interests"]), 1)

    def test_volunteer_readonly_fields(self):
        url = reverse("volunteer-detail", kwargs={"id": self.volunteer.id})
        original_role = self.volunteer.volunteer_role
        update_data = {
            "volunteer_role": "New Role",  # This should not update
            "user": 999,  # This should not update
        }
        response = self.client.patch(url, update_data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.data["volunteer_role"], original_role
        )  # Should remain unchanged
        self.volunteer.refresh_from_db()
        self.assertEqual(self.volunteer.volunteer_role, original_role)
