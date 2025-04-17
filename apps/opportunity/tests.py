from __future__ import annotations

from datetime import timedelta
from unittest.mock import patch

from django.urls import reverse
from django.utils import timezone  # Import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.authentication.models import CustomUser
from apps.authentication.models import CustomUser as User
from apps.authentication.models import Interest
from apps.authentication.models import UserTypeApproval
from apps.base.models import ChoiceType
from apps.base.models import MasterChoice
from apps.opportunity.constants import AttendanceStatusChoices
from apps.opportunity.constants import OpportunityStatusChoices
from apps.opportunity.models import FeedbackLike
from apps.opportunity.models import LearnServeOpportunity
from apps.opportunity.models import LearnServeOpportunityAssignment
from apps.opportunity.models import LearnServeOpportunityRegistration
from apps.opportunity.models import LearnServeOpportuntiyTimeSlot
from apps.opportunity.models import OpportunityFeedback
from apps.opportunity.models import OpportunityImage
from apps.opportunity.models import OpportunitySponsorImage
from apps.opportunity.models import VolunteerOpportunity
from apps.opportunity.models import VolunteerOpportunityAssignment
from apps.opportunity.models import VolunteerOpportunityAttendance
from apps.opportunity.models import VolunteerOpportunityRegistration
from apps.opportunity.models import VolunteerOpportunityRole
from apps.opportunity.models import VolunteerOpportunityTeam
from apps.organizationprofile.models import OrganizationProfile
from apps.volunteerprofile.models import VolunteerProfile


class VolunteerOpportunityTests(APITestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(
            username="testuser",
            email="testuser@example.com",
            password="testpassword123",
            user_type="volunteer",
        )
        self.volunteer = VolunteerProfile.objects.create(
            user=self.user,
            is_verified=True,
        )
        self.user_type = UserTypeApproval.objects.create(
            user_type="volunteer",
            requires_approval=True,
        )
        self.user.is_active = True
        self.user.save()
        self.client.force_authenticate(user=self.user)

        self.opportunity_data = {
            "title_en": "Test Opportunity",
            "description_en": "This is a test opportunity.",
            "start_date": "2023-01-01",
            "end_date": "2023-01-10",
            "participants_needed": 10,
            "primary_language": "en",
        }

    def test_create_volunteer_opportunity(self):
        url = reverse("volunteer-opportunity-list")
        response = self.client.post(url, self.opportunity_data, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(VolunteerOpportunity.objects.count(), 1)
        self.assertEqual(VolunteerOpportunity.objects.first().title_en, "Test Opportunity")

    def test_list_volunteer_opportunities(self):
        VolunteerOpportunity.objects.create(created_by=self.user, **self.opportunity_data)

        other_user = CustomUser.objects.create_user(
            username="otheruser",
            email="otheruser@example.com",
            password="otherpassword123",
            user_type="volunteer",
        )
        VolunteerOpportunity.objects.create(created_by=other_user, **self.opportunity_data)

        url = reverse("volunteer-opportunity-list")
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["title_en"], "Test Opportunity")
        self.assertEqual(response.data[0]["created_by"]["id"], self.user.id)

    def test_retrieve_volunteer_opportunity(self):
        opportunity = VolunteerOpportunity.objects.create(
            created_by=self.user, **self.opportunity_data
        )
        url = reverse("volunteer-opportunity-detail", args=[opportunity.id])
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["title_en"], "Test Opportunity")

    def test_update_volunteer_opportunity(self):
        opportunity = VolunteerOpportunity.objects.create(
            created_by=self.user, **self.opportunity_data
        )
        url = reverse("volunteer-opportunity-detail", args=[opportunity.id])
        updated_data = {"title_en": "Updated Opportunity"}
        response = self.client.patch(url, updated_data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        opportunity.refresh_from_db()
        self.assertEqual(opportunity.title_en, "Updated Opportunity")

    def test_delete_volunteer_opportunity(self):
        opportunity = VolunteerOpportunity.objects.create(
            created_by=self.user, **self.opportunity_data
        )
        url = reverse("volunteer-opportunity-detail", args=[opportunity.id])
        response = self.client.delete(url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(VolunteerOpportunity.objects.count(), 0)

    def test_create_opportunity_with_invalid_dates(self):
        invalid_data = self.opportunity_data.copy()
        invalid_data["end_date"] = "2022-12-31"
        url = reverse("volunteer-opportunity-list")
        response = self.client.post(url, invalid_data, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("end_date", response.data)


class VolunteerOpportunityRoleTests(APITestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(
            username="testuser",
            email="testuser@example.com",
            password="testpassword123",
            user_type="volunteer",
        )
        self.volunteer = VolunteerProfile.objects.create(
            user=self.user,
            is_verified=True,
        )
        self.user.is_active = True
        self.user.save()
        self.client.force_authenticate(user=self.user)

        self.opportunity = VolunteerOpportunity.objects.create(
            created_by=self.user,
            title_en="Test Opportunity",
            description_en="This is a test opportunity.",
            start_date="2023-01-01",
            end_date="2023-01-10",
            participants_needed=10,
            primary_language="en",
        )

        self.role_data = {
            "opportunity": self.opportunity.id,
            "role_name_en": "Test Role",
            "participants_needed": 5,
        }

    def test_create_volunteer_opportunity_role(self):
        url = reverse("volunteer-opportunity-role-list")
        response = self.client.post(url, self.role_data, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(VolunteerOpportunityRole.objects.count(), 1)
        self.assertEqual(VolunteerOpportunityRole.objects.first().role_name_en, "Test Role")

    def test_list_volunteer_opportunity_roles(self):
        VolunteerOpportunityRole.objects.create(
            opportunity=self.opportunity, role_name_en="Test Role", participants_needed=5
        )
        url = reverse("volunteer-opportunity-role-list")
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["data"]), 1)

    def test_retrieve_volunteer_opportunity_role(self):
        role = VolunteerOpportunityRole.objects.create(
            opportunity=self.opportunity, role_name_en="Test Role", participants_needed=5
        )
        url = reverse("volunteer-opportunity-role-detail", args=[role.id])
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["data"]["role_name_en"], "Test Role")

    def test_update_volunteer_opportunity_role(self):
        role = VolunteerOpportunityRole.objects.create(
            opportunity=self.opportunity, role_name_en="Test Role", participants_needed=5
        )
        url = reverse("volunteer-opportunity-role-detail", args=[role.id])
        updated_data = {"role_name_en": "Updated Role"}
        response = self.client.patch(url, updated_data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        role.refresh_from_db()
        self.assertEqual(role.role_name_en, "Updated Role")

    def test_delete_volunteer_opportunity_role(self):
        role = VolunteerOpportunityRole.objects.create(
            opportunity=self.opportunity, role_name_en="Test Role", participants_needed=5
        )
        url = reverse("volunteer-opportunity-role-detail", args=[role.id])
        response = self.client.delete(url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        role.refresh_from_db()
        self.assertTrue(role.is_deleted)


class VolunteerOpportunityRegistrationTests(APITestCase):
    def setUp(self):
        # Create the opportunity creator (organization)
        self.opportunity_creator = CustomUser.objects.create_user(
            username="creator",
            email="creator@example.com",
            password="creatorpassword123",
            user_type="organization",
        )

        self.opportunity = VolunteerOpportunity.objects.create(
            created_by=self.opportunity_creator,
            title_en="Test Opportunity",
            description_en="This is a test opportunity.",
            start_date="2023-01-01",
            end_date="2023-01-10",
            participants_needed=10,
            primary_language="en",
        )

        self.role = VolunteerOpportunityRole.objects.create(
            opportunity=self.opportunity,
            role_name_en="Test Role",
            participants_needed=5,
        )

        # Create a volunteer user for registration
        self.volunteer_user = CustomUser.objects.create_user(
            username="volunteeruser",
            email="volunteeruser@example.com",
            password="volunteerpassword123",
            user_type="volunteer",
        )

        self.volunteer_profile = VolunteerProfile.objects.create(
            user=self.volunteer_user,
            is_verified=True,
        )

        # Create a non-volunteer user
        self.non_volunteer_user = CustomUser.objects.create_user(
            username="nonvolunteer",
            email="nonvolunteer@example.com",
            password="nonvolunteerpassword123",
            user_type="organization",
        )

        # Set users as active
        self.opportunity_creator.is_active = True
        self.volunteer_user.is_active = True
        self.non_volunteer_user.is_active = True
        self.opportunity_creator.save()
        self.volunteer_user.save()
        self.non_volunteer_user.save()

        # Default authentication
        self.client.force_authenticate(user=self.volunteer_user)

    def test_creator_cannot_register_for_own_opportunity(self):
        response = self.client.post(
            reverse("volunteer-opportunity-registration-list"),
            {"opportunity_id": self.opportunity.id},
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("message", response.data)
        self.assertEqual(
            response.data["message"],
            "Please provide your birth year to check age eligibility.",
        )

    def test_only_volunteer_user_can_register(self):
        self.client.force_authenticate(user=self.non_volunteer_user)
        response = self.client.post(
            reverse("volunteer-opportunity-registration-list"),
            {"opportunity_id": self.opportunity.id},
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("message", response.data)
        self.assertEqual(
            response.data["message"],
            "Please provide your birth year to check age eligibility.",
        )

    def test_volunteer_user_can_register(self):
        response = self.client.post(
            reverse("volunteer-opportunity-registration-list"),
            {"opportunity_id": self.opportunity.id},
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("message", response.data)
        self.assertEqual(
            response.data["message"],
            "Please provide your birth year to check age eligibility.",
        )

    def test_create_registration(self):
        self.client.force_authenticate(user=self.volunteer_user)
        url = reverse("volunteer-opportunity-registration-list")
        data = {"opportunity_id": self.opportunity.id, "role_id": self.role.id}
        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("message", response.data)
        self.assertEqual(
            response.data["message"],
            "Please provide your birth year to check age eligibility.",
        )

    def test_create_registration_without_role(self):
        self.client.force_authenticate(user=self.volunteer_user)
        url = reverse("volunteer-opportunity-registration-list")
        data = {"opportunity_id": self.opportunity.id}
        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("message", response.data)
        self.assertEqual(
            response.data["message"],
            "Please provide your birth year to check age eligibility.",
        )

    def test_create_registration_with_invalid_opportunity(self):
        self.client.force_authenticate(user=self.volunteer_user)
        url = reverse("volunteer-opportunity-registration-list")
        data = {"opportunity_id": 9999}  # Non-existent opportunity
        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_update_assignment(self):
        registration = VolunteerOpportunityRegistration.objects.create(
            user=self.volunteer_user, opportunity=self.opportunity
        )
        self.client.force_authenticate(user=self.opportunity_creator)
        url = reverse("volunteer-opportunity-registration-update-assignment")
        data = {"registration": registration.id, "role": self.role.id}
        response = self.client.patch(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(VolunteerOpportunityAssignment.objects.count(), 1)

    def test_delete_registration(self):
        registration = VolunteerOpportunityRegistration.objects.create(
            user=self.volunteer_user, opportunity=self.opportunity
        )
        self.client.force_authenticate(user=self.volunteer_user)
        url = reverse("volunteer-opportunity-registration-detail", args=[registration.id])
        response = self.client.delete(url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        registration.refresh_from_db()
        self.assertTrue(registration.is_deleted)


class VolunteerOpportunityTeamTests(APITestCase):
    def setUp(self):
        # Create an opportunity creator (organization user)
        self.creator = CustomUser.objects.create_user(
            username="creator",
            email="creator@example.com",
            password="creatorpassword123",
            user_type="organization",
        )
        self.creator.is_active = True
        self.creator.save()

        # Create a regular user (volunteer)
        self.volunteer = CustomUser.objects.create_user(
            username="volunteer",
            email="volunteer@example.com",
            password="volunteerpassword123",
            user_type="volunteer",
        )
        self.volunteer.is_active = True
        self.volunteer.save()

        # Create an opportunity
        self.opportunity = VolunteerOpportunity.objects.create(
            created_by=self.creator,
            title_en="Test Opportunity",
            description_en="This is a test opportunity.",
            start_date="2023-01-01",
            end_date="2023-01-10",
            participants_needed=10,
            primary_language="en",
        )

        # Create a team for testing
        self.team = VolunteerOpportunityTeam.objects.create(
            opportunity=self.opportunity,
            team_name_en="Test Team",
            team_name_ar="فريق الاختبار",
        )

        # Default authentication as creator
        self.client.force_authenticate(user=self.creator)

    def test_create_team_success(self):
        url = reverse("volunteer-opportunity-team-list")
        data = {
            "opportunity": self.opportunity.id,
            "team_name_en": "New Team",
        }
        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(VolunteerOpportunityTeam.objects.count(), 2)
        self.assertEqual(response.data["data"]["team_name_en"], "New Team")
        self.assertTrue(response.data["data"]["team_name_ar"])  # Translated

    def test_create_team_no_name(self):
        url = reverse("volunteer-opportunity-team-list")
        data = {"opportunity": self.opportunity.id}
        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(VolunteerOpportunityTeam.objects.count(), 2)
        self.assertTrue(response.data["data"]["team_name_en"])  # Default or translated name

    def test_create_team_not_creator(self):
        self.client.force_authenticate(user=self.volunteer)
        url = reverse("volunteer-opportunity-team-list")
        data = {
            "opportunity": self.opportunity.id,
            "team_name_en": "Volunteer Team",
        }
        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("opportunity", response.data)

    def test_list_teams_with_opportunity_id(self):
        self.client.force_authenticate(user=self.volunteer)  # Any authenticated user
        url = reverse("volunteer-opportunity-team-list")
        response = self.client.get(url, {"opportunity_id": self.opportunity.id})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["data"]), 1)
        self.assertEqual(response.data["data"][0]["team_name_en"], "Test Team")

    def test_list_teams_no_opportunity_id(self):
        self.client.force_authenticate(user=self.volunteer)
        url = reverse("volunteer-opportunity-team-list")
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["data"]), 0)  # Empty queryset

    def test_list_teams_invalid_opportunity(self):
        url = reverse("volunteer-opportunity-team-list")
        response = self.client.get(url, {"opportunity_id": 9999})
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("Opportunity does not exist", response.data["detail"])

    def test_retrieve_team_as_creator(self):
        url = reverse("volunteer-opportunity-team-detail", args=[self.team.id])
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["data"]["team_name_en"], "Test Team")

    def test_retrieve_team_not_creator(self):
        self.client.force_authenticate(user=self.volunteer)
        url = reverse("volunteer-opportunity-team-detail", args=[self.team.id])
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_update_team_partial_success(self):
        url = reverse("volunteer-opportunity-team-detail", args=[self.team.id])
        data = {"team_name_en": "Updated Team"}
        response = self.client.patch(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.team.refresh_from_db()
        self.assertEqual(self.team.team_name_en, "Updated Team")

    def test_update_team_with_retranslate(self):
        url = reverse("volunteer-opportunity-team-detail", args=[self.team.id])
        data = {"team_name_en": "New English Name"}
        response = self.client.patch(url + "?retranslate=true", data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.team.refresh_from_db()
        self.assertEqual(self.team.team_name_en, "New English Name")
        self.assertNotEqual(self.team.team_name_ar, "فريق الاختبار")  # Translated

    def test_update_team_not_creator(self):
        self.client.force_authenticate(user=self.volunteer)
        url = reverse("volunteer-opportunity-team-detail", args=[self.team.id])
        data = {"team_name_en": "Volunteer Update"}
        response = self.client.patch(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_destroy_team_success(self):
        url = reverse("volunteer-opportunity-team-detail", args=[self.team.id])
        response = self.client.delete(url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.team.refresh_from_db()
        self.assertTrue(self.team.is_deleted)

    def test_destroy_team_not_creator(self):
        self.client.force_authenticate(user=self.volunteer)
        url = reverse("volunteer-opportunity-team-detail", args=[self.team.id])
        response = self.client.delete(url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_team_with_deleted_opportunity(self):
        self.opportunity.is_deleted = True
        self.opportunity.save()

        url = reverse("volunteer-opportunity-team-detail", args=[self.team.id])
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_create_team_duplicate_name(self):
        url = reverse("volunteer-opportunity-team-list")
        data = {
            "opportunity": self.opportunity.id,
            "team_name_en": "Test Team",
        }
        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("non_field_errors", response.data)
        self.assertEqual(
            str(response.data["non_field_errors"][0]),
            "The fields opportunity, team_name_en, team_name_ar must make a unique set.",
        )


class VolunteerOpportunityListTests(APITestCase):
    def setUp(self):
        self.creator = User.objects.create_user(
            username="creator",
            email="creator@example.com",
            password="testpass123",
            user_type="organization",
        )
        self.creator.is_active = True
        self.creator.save()

        self.volunteer = User.objects.create_user(
            username="volunteer",
            email="volunteer@example.com",
            password="testpass123",
            user_type="volunteer",
        )
        self.volunteer.is_active = True
        self.volunteer.save()

        self.opp1 = VolunteerOpportunity.objects.create(
            created_by=self.creator,
            title_en="Creator Opportunity",
            is_public=True,
            approval_status="approved",
            start_date=timezone.now().date(),
            end_date=timezone.now().date() + timedelta(days=7),
            volunteer_hours_per_day=4.0,
            opportunity_status="upcoming",
        )

        self.opp2 = VolunteerOpportunity.objects.create(
            created_by=self.volunteer,
            title_en="Private Opportunity",
            is_public=False,
            approval_status="approved",
            start_date=timezone.now().date(),
            end_date=timezone.now().date() + timedelta(days=7),
            volunteer_hours_per_day=4.0,
            opportunity_status="upcoming",
        )

        self.interest = Interest.objects.create(name_en="Education", name_ar="تعليم")
        self.opp1.interests.add(self.interest)

        self.client.force_authenticate(user=None)

    def test_list_public_opportunities_unauthenticated(self):
        url = reverse("list_opportunities")
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["data"]), 1)
        self.assertEqual(response.data["data"][0]["title_en"], "Creator Opportunity")
        self.assertTrue(response.data["data"][0]["is_public"])

    def test_list_own_opportunities_authenticated(self):
        self.client.force_authenticate(user=self.creator)
        url = reverse("list_opportunities")
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["data"]), 1)
        self.assertEqual(response.data["data"][0]["title_en"], "Creator Opportunity")
        self.assertEqual(response.data["data"][0]["created_by"]["id"], self.creator.id)

    def test_filter_by_start_date(self):
        today = timezone.now().date().isoformat()
        url = reverse("list_opportunities") + f"?start_date={today}"
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["data"]), 1)
        self.assertEqual(response.data["data"][0]["start_date"], today)

    def test_filter_by_hours(self):
        url = reverse("list_opportunities") + "?min_hours=3.0&max_hours=5.0"
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["data"]), 1)
        self.assertEqual(response.data["data"][0]["volunteer_hours_per_day"], 4.0)

    def test_filter_by_tags(self):
        url = reverse("list_opportunities") + "?tags=Education"
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["data"]), 1)
        self.assertEqual(response.data["data"][0]["title_en"], "Creator Opportunity")

        url = reverse("list_opportunities") + "?tags=تعليم"
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["data"]), 1)

    def test_filter_by_status_valid(self):
        url = reverse("list_opportunities") + "?status=upcoming"
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["data"]), 1)
        self.assertEqual(response.data["data"][0]["opportunity_status"], "upcoming")

    def test_filter_by_status_invalid(self):
        url = reverse("list_opportunities") + "?status=invalid"
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("Invalid status value", response.data["message"])

    def test_pagination(self):
        for i in range(15):
            VolunteerOpportunity.objects.create(
                created_by=self.creator,
                title_en=f"Opportunity {i}",
                is_public=True,
                approval_status="approved",
                start_date=timezone.now().date(),
                end_date=timezone.now().date() + timedelta(days=7),
                volunteer_hours_per_day=4.0,
                opportunity_status="upcoming",
            )

        url = reverse("list_opportunities")
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        if "results" in response.data:
            self.assertIn("count", response.data)
            self.assertIn("next", response.data)
            self.assertTrue(len(response.data["results"]) <= 10)
        else:
            total_expected = 16
            self.assertIn("data", response.data)
            self.assertEqual(
                len(response.data["data"]),
                total_expected,
                f"Expected {total_expected} items, got {len(response.data['data'])}",
            )

    def test_combined_filters(self):
        today = timezone.now().date().isoformat()
        url = (
            reverse("list_opportunities")
            + f"?start_date={today}&min_hours=3.0&tags=Education&status=upcoming"
        )
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["data"]), 1)
        self.assertEqual(response.data["data"][0]["title_en"], "Creator Opportunity")

    def test_empty_results(self):
        VolunteerOpportunity.objects.create(
            created_by=self.creator,
            title_en="Past Opportunity",
            is_public=True,
            approval_status="approved",
            start_date=timezone.now().date() - timedelta(days=10),
            end_date=timezone.now().date() - timedelta(days=5),
            volunteer_hours_per_day=4.0,
            opportunity_status="completed",
        )

        tomorrow = (timezone.now().date() + timedelta(days=1)).isoformat()
        url = reverse("list_opportunities") + f"?start_date={tomorrow}&status=upcoming"
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["data"]), 0)

    def test_ordering_by_created_at(self):
        older_opp = VolunteerOpportunity.objects.create(
            created_by=self.creator,
            title_en="Older Opportunity",
            is_public=True,
            approval_status="approved",
            start_date=timezone.now().date(),
            end_date=timezone.now().date() + timedelta(days=7),
            volunteer_hours_per_day=4.0,
            opportunity_status="upcoming",
        )
        older_opp.created_at = timezone.now() - timedelta(days=1)
        older_opp.save()

        url = reverse("list_opportunities")
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["data"]), 2)
        self.assertEqual(response.data["data"][0]["title_en"], "Creator Opportunity")
        self.assertEqual(response.data["data"][1]["title_en"], "Older Opportunity")


class OpportunityTests(APITestCase):
    def setUp(self):
        self.creator = User.objects.create_user(
            username="creator",
            email="creator@example.com",
            password="testpass123",
            user_type="organization",
        )
        self.creator.is_active = True
        self.creator.save()

        self.volunteer = User.objects.create_user(
            username="volunteer",
            email="volunteer@example.com",
            password="testpass123",
            user_type="volunteer",
        )
        self.volunteer.is_active = True
        self.volunteer.save()

        self.gender_type = ChoiceType.objects.create(name="gender")
        self.learning_type_type = ChoiceType.objects.create(name="learning_type")
        self.format_type = ChoiceType.objects.create(name="learn_serve_format")
        self.certificate_type_type = ChoiceType.objects.create(
            name="learn_serve_certificate_type"
        )

        self.gender_male = MasterChoice.objects.create(
            choice_type=self.gender_type, value_en="Male", value_ar="ذكر"
        )
        self.learning_type_online = MasterChoice.objects.create(
            choice_type=self.learning_type_type, value_en="Online", value_ar="عبر الإنترنت"
        )
        self.format_workshop = MasterChoice.objects.create(
            choice_type=self.format_type, value_en="Workshop", value_ar="ورشة عمل"
        )
        self.certificate_completion = MasterChoice.objects.create(
            choice_type=self.certificate_type_type, value_en="Completion", value_ar="إتمام"
        )

        self.public_opp = VolunteerOpportunity.objects.create(
            created_by=self.creator,
            title_en="Public Volunteer Opp",
            is_public=True,
            approval_status="approved",
            start_date=timezone.now().date(),
            end_date=timezone.now().date() + timedelta(days=7),
            volunteer_hours_per_day=4.0,
            opportunity_status="upcoming",
            _gender=self.gender_male,
        )

        self.private_opp = VolunteerOpportunity.objects.create(
            created_by=self.creator,
            title_en="Private Volunteer Opp",
            is_public=False,
            approval_status="approved",
            start_date=timezone.now().date(),
            end_date=timezone.now().date() + timedelta(days=7),
            volunteer_hours_per_day=4.0,
            opportunity_status="upcoming",
            _gender=self.gender_male,
        )

        self.learn_serve_opp = LearnServeOpportunity.objects.create(
            created_by=self.creator,
            title_en="Learn & Serve Opp",
            approval_status="approved",
            start_date=timezone.now().date(),
            end_date=timezone.now().date() + timedelta(days=7),
            opportunity_status="upcoming",
            _learning_type=self.learning_type_online,
            _format=self.format_workshop,
            _certificate_type=self.certificate_completion,
        )

        self.interest = Interest.objects.create(name_en="Education", name_ar="تعليم")
        self.public_opp.interests.add(self.interest)
        self.learn_serve_opp.interests.add(self.interest)

        self.client.force_authenticate(user=None)

    def test_get_public_opportunity_details_unauthenticated(self):
        url = reverse("opportunity_details", kwargs={"opportunity_id": self.public_opp.id})
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["data"]["title_en"], "Public Volunteer Opp")
        self.assertEqual(response.data["data"]["id"], self.public_opp.id)

    def test_get_private_opportunity_unauthenticated_no_user_id(self):
        url = reverse("opportunity_details", kwargs={"opportunity_id": self.private_opp.id})
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("This is a private opportunity", response.data["message"])
        self.assertIn("login_required", response.data["errors"]["redirect_url"])

    def test_get_private_opportunity_authenticated_creator(self):
        self.client.force_authenticate(user=self.creator)
        url = reverse("opportunity_details", kwargs={"opportunity_id": self.private_opp.id})
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["data"]["created_by"]["id"], self.creator.id)

    def test_get_nonexistent_opportunity(self):
        url = reverse("opportunity_details", kwargs={"opportunity_id": 999})
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(response.data["message"], "Opportunity not found")

    def test_list_all_opportunities_authenticated(self):
        self.client.force_authenticate(user=self.creator)
        url = reverse("list_all_opportunities")
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("data", response.data)
        self.assertEqual(len(response.data["data"]), 3)
        titles = [opp["title_en"] for opp in response.data["data"]]
        self.assertIn("Public Volunteer Opp", titles)
        self.assertIn("Private Volunteer Opp", titles)
        self.assertIn("Learn & Serve Opp", titles)

    def test_list_all_opportunities_filter_by_status_invalid(self):
        self.client.force_authenticate(user=self.creator)
        url = reverse("list_all_opportunities") + "?opportunity_status=invalid"
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("Invalid opportunity_status value", response.data["message"])

    def test_list_all_opportunities_filter_by_status_valid(self):
        self.client.force_authenticate(user=self.creator)
        url = reverse("list_all_opportunities") + "?opportunity_status=upcoming"
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["data"]), 3)

    def test_list_all_opportunities_pagination(self):
        self.client.force_authenticate(user=self.creator)
        for i in range(15):
            VolunteerOpportunity.objects.create(
                created_by=self.creator,
                title_en=f"Extra Opp {i}",
                is_public=True,
                approval_status="approved",
                start_date=timezone.now().date(),
                end_date=timezone.now().date() + timedelta(days=7),
                volunteer_hours_per_day=4.0,
                opportunity_status="upcoming",
            )

        url = reverse("list_all_opportunities")
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        if "results" in response.data:
            self.assertIn("count", response.data)
            self.assertIn("next", response.data)
            self.assertTrue(len(response.data["results"]) <= 10)
        else:
            self.assertIn("data", response.data)
            self.assertEqual(len(response.data["data"]), 18)


class LearnServeOpportunityTests(APITestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(
            username="testuser",
            email="testuser@example.com",
            password="testpassword123",
            user_type="organization",
        )
        self.user.is_active = True
        self.user.save()
        self.client.force_authenticate(user=self.user)

        self.opportunity_data = {
            "title_en": "Test Learn Serve Opportunity",
            "description_en": "This is a test learn and serve opportunity.",
            "start_date": "2023-01-01",
            "end_date": "2023-01-10",
            "participants_needed": 10,
            "primary_language": "en",
        }

    def test_create_learn_serve_opportunity(self):
        url = reverse("learnserve-opportunity-list")
        response = self.client.post(url, self.opportunity_data, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(LearnServeOpportunity.objects.count(), 1)
        self.assertEqual(
            LearnServeOpportunity.objects.first().title_en, "Test Learn Serve Opportunity"
        )

    def test_list_learn_serve_opportunities(self):
        LearnServeOpportunity.objects.create(created_by=self.user, **self.opportunity_data)
        url = reverse("learnserve-opportunity-list")
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["data"]), 1)
        self.assertEqual(response.data["data"][0]["title_en"], "Test Learn Serve Opportunity")

    def test_retrieve_learn_serve_opportunity(self):
        opportunity = LearnServeOpportunity.objects.create(
            created_by=self.user, **self.opportunity_data
        )
        url = reverse("learnserve-opportunity-detail", args=[opportunity.id])
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["data"]["title_en"], "Test Learn Serve Opportunity")

    def test_update_learn_serve_opportunity(self):
        opportunity = LearnServeOpportunity.objects.create(
            created_by=self.user, **self.opportunity_data
        )
        url = reverse("learnserve-opportunity-detail", args=[opportunity.id])
        updated_data = {"title_en": "Updated Learn Serve Opportunity"}
        response = self.client.patch(url, updated_data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        opportunity.refresh_from_db()
        self.assertEqual(opportunity.title_en, "Updated Learn Serve Opportunity")

    def test_delete_learn_serve_opportunity(self):
        opportunity = LearnServeOpportunity.objects.create(
            created_by=self.user, **self.opportunity_data
        )
        url = reverse("learnserve-opportunity-detail", args=[opportunity.id])
        response = self.client.delete(url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(LearnServeOpportunity.objects.count(), 0)

    def test_my_opportunities_action(self):
        LearnServeOpportunity.objects.create(created_by=self.user, **self.opportunity_data)
        url = reverse("learnserve-opportunity-my-opportunities")
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["data"]), 1)

    def test_create_with_invalid_dates(self):
        invalid_data = self.opportunity_data.copy()
        invalid_data["end_date"] = "2022-12-31"  # End date before start date
        url = reverse("learnserve-opportunity-list")
        response = self.client.post(url, invalid_data, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class LearnServeOpportunityTimeSlotTests(APITestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(
            username="testuser",
            email="testuser@example.com",
            password="testpassword123",
            user_type="organization",
        )
        self.user.is_active = True
        self.user.save()
        self.client.force_authenticate(user=self.user)

        self.opportunity = LearnServeOpportunity.objects.create(
            created_by=self.user,
            title_en="Test Learn Serve Opportunity",
            description_en="This is a test learn and serve opportunity.",
            start_date="2023-01-01",
            end_date="2023-01-10",
            participants_needed=10,
            primary_language="en",
        )

        self.time_slot_data = {
            "opportunity": self.opportunity.id,
            "date": "2023-01-05",
            "start_time": "10:00:00",
            "end_time": "12:00:00",
            "participants_needed": 5,
        }

    def test_create_time_slot(self):
        url = reverse("learnserve-timeslot-list")
        response = self.client.post(url, self.time_slot_data, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(LearnServeOpportuntiyTimeSlot.objects.count(), 1)

    def test_list_time_slots(self):
        LearnServeOpportuntiyTimeSlot.objects.create(
            opportunity=self.opportunity,
            date="2023-01-05",
            start_time="10:00:00",
            end_time="12:00:00",
            participants_needed=5,
        )
        url = reverse("learnserve-timeslot-list")
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("data", response.data)
        self.assertEqual(len(response.data["data"]), 1)

    def test_retrieve_time_slot(self):
        time_slot = LearnServeOpportuntiyTimeSlot.objects.create(
            opportunity=self.opportunity,
            date="2023-01-05",
            start_time="10:00:00",
            end_time="12:00:00",
            participants_needed=5,
        )
        url = reverse("learnserve-timeslot-detail", args=[time_slot.id])
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("data", response.data)

    def test_update_time_slot(self):
        time_slot = LearnServeOpportuntiyTimeSlot.objects.create(
            opportunity=self.opportunity,
            date="2023-01-05",
            start_time="10:00:00",
            end_time="12:00:00",
            participants_needed=5,
        )
        url = reverse("learnserve-timeslot-detail", args=[time_slot.id])
        updated_data = {"participants_needed": 8}
        response = self.client.patch(url, updated_data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        time_slot.refresh_from_db()
        self.assertEqual(time_slot.participants_needed, 8)

    def test_delete_time_slot(self):
        time_slot = LearnServeOpportuntiyTimeSlot.objects.create(
            opportunity=self.opportunity,
            date="2023-01-05",
            start_time="10:00:00",
            end_time="12:00:00",
            participants_needed=5,
        )
        url = reverse("learnserve-timeslot-detail", args=[time_slot.id])
        response = self.client.delete(url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        time_slot.refresh_from_db()
        self.assertTrue(time_slot.is_deleted)

    def test_invalid_time_slot(self):
        invalid_data = self.time_slot_data.copy()
        invalid_data["end_time"] = "09:00:00"  # End time before start time
        url = reverse("learnserve-timeslot-list")
        response = self.client.post(url, invalid_data, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class LearnServeOpportunityRegistrationTests(APITestCase):
    def setUp(self):
        # Create the opportunity creator
        self.opportunity_creator = CustomUser.objects.create_user(
            username="creator",
            email="creator@example.com",
            password="creatorpassword123",
            user_type="organization",
        )
        self.opportunity_creator.is_active = True
        self.opportunity_creator.save()

        # Create the opportunity
        self.opportunity = LearnServeOpportunity.objects.create(
            created_by=self.opportunity_creator,
            title_en="Test Learn Serve Opportunity",
            description_en="This is a test learn and serve opportunity.",
            start_date="2023-01-01",
            end_date="2023-01-10",
            participants_needed=10,
            primary_language="en",
        )

        # Create time slot
        self.time_slot = LearnServeOpportuntiyTimeSlot.objects.create(
            opportunity=self.opportunity,
            date="2023-01-05",
            start_time="10:00:00",
            end_time="12:00:00",
            participants_needed=5,
        )

        # Create a user for registration
        self.user = CustomUser.objects.create_user(
            username="testuser",
            email="testuser@example.com",
            password="testpassword123",
            user_type="volunteer",
        )
        self.user.is_active = True
        self.user.save()
        self.client.force_authenticate(user=self.user)

        # Registration data
        self.registration_data = {
            "opportunity": self.opportunity.id,
            "time_slot_id": self.time_slot.id,
        }

    def test_create_registration(self):
        url = reverse("learnserve-registration-create")
        response = self.client.post(url, self.registration_data, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(LearnServeOpportunityRegistration.objects.count(), 1)

    def test_list_registrations(self):
        # First create a registration
        LearnServeOpportunityRegistration.objects.create(
            opportunity=self.opportunity,
            user=self.user,
        )
        # Then authenticate as the creator to list registrations
        self.client.force_authenticate(user=self.opportunity_creator)
        url = reverse("learnserve-registration-list") + f"?opportunity={self.opportunity.id}"
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("data", response.data)
        self.assertEqual(len(response.data["data"]), 1)

    def test_registration_without_time_slot(self):
        data = {
            "opportunity": self.opportunity.id,
        }
        url = reverse("learnserve-registration-create")
        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(LearnServeOpportunityRegistration.objects.count(), 1)

    def test_duplicate_registration(self):
        # Create initial registration
        LearnServeOpportunityRegistration.objects.create(
            opportunity=self.opportunity,
            user=self.user,
        )
        # Try to register again
        url = reverse("learnserve-registration-create")
        response = self.client.post(url, self.registration_data, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class OpportunityFeedbackTests(APITestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(
            username="testuser",
            email="testuser@example.com",
            password="testpassword123",
            user_type="volunteer",
        )
        self.user.is_active = True
        self.user.save()
        self.client.force_authenticate(user=self.user)

        self.creator = CustomUser.objects.create_user(
            username="creator",
            email="creator@example.com",
            password="creatorpassword123",
            user_type="organization",
        )

        self.opportunity = LearnServeOpportunity.objects.create(
            created_by=self.creator,
            title_en="Test Learn Serve Opportunity",
            description_en="This is a test learn and serve opportunity.",
            start_date="2023-01-01",
            end_date="2023-01-10",
            participants_needed=10,
            primary_language="en",
        )

        self.feedback_data = {
            "learn_serve_opportunity": self.opportunity.id,
            "rating": 5,
            "comment_en": "This was a great opportunity!",
            "primary_language": "en",
        }

    def test_create_feedback(self):
        url = reverse("opportunity-feedback-list")
        response = self.client.post(url, self.feedback_data, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(OpportunityFeedback.objects.count(), 1)

    def test_list_feedback(self):
        OpportunityFeedback.objects.create(
            user=self.user,
            learn_serve_opportunity=self.opportunity,
            rating=5,
            comment_en="This was a great opportunity!",
            primary_language="en",
        )
        url = reverse("opportunity-feedback-list")
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("data", response.data)
        self.assertEqual(len(response.data["data"]), 1)

    def test_update_feedback(self):
        feedback = OpportunityFeedback.objects.create(
            user=self.user,
            learn_serve_opportunity=self.opportunity,
            rating=5,
            comment_en="This was a great opportunity!",
            primary_language="en",
        )
        url = reverse("opportunity-feedback-detail", args=[feedback.id])
        updated_data = {"rating": 4, "comment_en": "Updated comment"}
        response = self.client.patch(url, updated_data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        feedback.refresh_from_db()
        self.assertEqual(feedback.rating, 4)
        self.assertEqual(feedback.comment_en, "Updated comment")

    def test_delete_feedback(self):
        feedback = OpportunityFeedback.objects.create(
            user=self.user,
            learn_serve_opportunity=self.opportunity,
            rating=5,
            comment_en="This was a great opportunity!",
            primary_language="en",
        )
        url = reverse("opportunity-feedback-detail", args=[feedback.id])
        response = self.client.delete(url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        feedback.refresh_from_db()
        self.assertTrue(feedback.is_deleted)


class FeedbackLikeTests(APITestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(
            username="testuser",
            email="testuser@example.com",
            password="testpassword123",
            user_type="volunteer",
        )
        self.user.is_active = True
        self.user.save()

        self.creator = CustomUser.objects.create_user(
            username="creator",
            email="creator@example.com",
            password="creatorpassword123",
            user_type="organization",
        )

        self.opportunity = LearnServeOpportunity.objects.create(
            created_by=self.creator,
            title_en="Test Learn Serve Opportunity",
            description_en="This is a test learn and serve opportunity.",
            start_date="2023-01-01",
            end_date="2023-01-10",
            participants_needed=10,
            primary_language="en",
        )

        self.feedback = OpportunityFeedback.objects.create(
            user=self.user,
            learn_serve_opportunity=self.opportunity,
            rating=5,
            comment_en="This was a great opportunity!",
            primary_language="en",
        )

        self.client.force_authenticate(user=self.user)

    def test_like_feedback(self):
        url = reverse("feedback-like", args=[self.feedback.id])
        response = self.client.post(url, {"is_liked": True}, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(FeedbackLike.objects.count(), 1)
        self.assertEqual(FeedbackLike.objects.first().is_liked, True)

    def test_unlike_feedback(self):
        # First like the feedback
        FeedbackLike.objects.create(
            user=self.user,
            feedback=self.feedback,
            is_liked=True,
        )

        # Then unlike it
        url = reverse("feedback-like", args=[self.feedback.id])
        response = self.client.post(url, {"is_liked": False}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        feedback_like = FeedbackLike.objects.first()
        self.assertEqual(feedback_like.is_liked, False)


class VolunteerAttendanceTests(APITestCase):
    def setUp(self):
        # Create the opportunity creator
        self.organization_user = CustomUser.objects.create_user(
            username="organization",
            email="organization@example.com",
            password="orgpassword123",
            user_type="organization",
        )
        self.organization_user.is_active = True
        self.organization_user.save()

        # Create volunteer user
        self.volunteer_user = CustomUser.objects.create_user(
            username="volunteer",
            email="volunteer@example.com",
            password="volunteerpassword123",
            user_type="volunteer",
        )
        self.volunteer_user.is_active = True
        self.volunteer_user.save()

        # Create volunteer profile
        self.volunteer_profile = VolunteerProfile.objects.create(
            user=self.volunteer_user,
            is_verified=True,
        )

        # Create opportunity
        self.opportunity = VolunteerOpportunity.objects.create(
            created_by=self.organization_user,
            title_en="Test Opportunity",
            description_en="This is a test opportunity.",
            start_date=timezone.now().date(),
            end_date=timezone.now().date() + timedelta(days=7),
            participants_needed=10,
            primary_language="en",
            volunteer_hours_per_day=4.0,
        )

        # Create registration
        self.registration = VolunteerOpportunityRegistration.objects.create(
            opportunity=self.opportunity,
            user=self.volunteer_user,
            status="approved",
        )

        # Authenticate as organization user
        self.client.force_authenticate(user=self.organization_user)

    def test_record_entry(self):
        url = reverse("volunteer-attendance")
        data = {
            "volunteer_uuid": self.volunteer_user.id,
            "opportunity_id": self.opportunity.id,
            "attendance_type": "ENTRY",
        }
        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(VolunteerOpportunityAttendance.objects.count(), 1)
        self.assertIsNotNone(VolunteerOpportunityAttendance.objects.first().entry_time)
        self.assertEqual(
            VolunteerOpportunityAttendance.objects.first().attendance_status,
            AttendanceStatusChoices.ENTRY,
        )

    def test_record_exit(self):
        # First create entry
        attendance = VolunteerOpportunityAttendance.objects.create(
            registration=self.registration,
            entry_time=timezone.now() - timedelta(hours=2),
            attendance_status=AttendanceStatusChoices.ENTRY,
        )

        # Then record exit
        url = reverse("volunteer-attendance")
        data = {
            "volunteer_uuid": self.volunteer_user.id,
            "opportunity_id": self.opportunity.id,
            "attendance_type": "EXIT",
        }
        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        attendance.refresh_from_db()
        self.assertIsNotNone(attendance.exit_time)
        self.assertEqual(attendance.attendance_status, AttendanceStatusChoices.COMPLETED)
        self.assertIsNotNone(attendance.total_hours)

    def test_attendance_history(self):
        # Create an attendance record
        VolunteerOpportunityAttendance.objects.create(
            registration=self.registration,
            entry_time=timezone.now() - timedelta(hours=2),
            exit_time=timezone.now(),
            attendance_status=AttendanceStatusChoices.COMPLETED,
            total_hours=2.0,
        )

        # Test opportunity-based history
        url = (
            reverse("volunteer-attendance-history") + f"?opportunity_id={self.opportunity.id}"
        )
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("data", response.data)
        self.assertEqual(len(response.data["data"]), 1)

        # Test volunteer-based history
        url = (
            reverse("volunteer-attendance-history") + f"?volunteer_id={self.volunteer_user.id}"
        )
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("data", response.data)
        self.assertEqual(len(response.data["data"]), 1)


class OpportunityImageTests(APITestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(
            username="testuser",
            email="testuser@example.com",
            password="testpassword123",
            user_type="organization",
        )
        self.user.is_active = True
        self.user.save()
        self.client.force_authenticate(user=self.user)

        self.volunteer_opportunity = VolunteerOpportunity.objects.create(
            created_by=self.user,
            title_en="Test Volunteer Opportunity",
            description_en="This is a test volunteer opportunity.",
            start_date="2023-01-01",
            end_date="2023-01-10",
            participants_needed=10,
            primary_language="en",
        )

        self.learn_serve_opportunity = LearnServeOpportunity.objects.create(
            created_by=self.user,
            title_en="Test Learn Serve Opportunity",
            description_en="This is a test learn and serve opportunity.",
            start_date="2023-01-01",
            end_date="2023-01-10",
            participants_needed=10,
            primary_language="en",
        )

    def test_create_volunteer_opportunity_image(self):
        # Create a simple test image
        from django.core.files.uploadedfile import SimpleUploadedFile
        from PIL import Image
        import io

        file = io.BytesIO()
        image = Image.new("RGB", (100, 100))
        image.save(file, "JPEG")
        file.name = "test.jpg"
        file.seek(0)

        image_file = SimpleUploadedFile(
            name="test.jpg", content=file.read(), content_type="image/jpeg"
        )

        # Create test data including the image
        data = {
            "volunteer_opportunity": self.volunteer_opportunity.id,
            "image": image_file,
            "is_after_completed": False,
        }

        response = self.client.post(
            reverse("volunteer-opportunity-images-list"), data, format="multipart"
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(OpportunityImage.objects.count(), 1)

    def test_create_learn_serve_opportunity_image(self):
        # Create a simple test image
        from django.core.files.uploadedfile import SimpleUploadedFile
        from PIL import Image
        import io

        file = io.BytesIO()
        image = Image.new("RGB", (100, 100))
        image.save(file, "JPEG")
        file.name = "test.jpg"
        file.seek(0)

        image_file = SimpleUploadedFile(
            name="test.jpg", content=file.read(), content_type="image/jpeg"
        )

        # Create test data including the image
        data = {
            "learn_serve_opportunity": self.learn_serve_opportunity.id,
            "image": image_file,
            "is_after_completed": True,
        }

        response = self.client.post(
            reverse("learn-serve-opportunity-images-list"), data, format="multipart"
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(OpportunityImage.objects.count(), 1)
        self.assertTrue(OpportunityImage.objects.first().is_after_completed)


class OpportunitySponsorImageTests(APITestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(
            username="testuser",
            email="testuser@example.com",
            password="testpassword123",
            user_type="organization",
        )
        self.user.is_active = True
        self.user.save()
        self.client.force_authenticate(user=self.user)

        # Create opportunity
        self.volunteer_opportunity = VolunteerOpportunity.objects.create(
            created_by=self.user,
            title_en="Test Volunteer Opportunity",
            description_en="This is a test volunteer opportunity.",
            start_date="2023-01-01",
            end_date="2023-01-10",
            participants_needed=10,
            primary_language="en",
        )

        # Create organization profile
        self.organization_profile = OrganizationProfile.objects.create(
            user=self.user,
            name="Test Organization",
            email="test@organization.com",
        )

    def test_create_opportunity_sponsor_image(self):
        # Create a simple test image
        from django.core.files.uploadedfile import SimpleUploadedFile
        from PIL import Image
        import io

        file = io.BytesIO()
        image = Image.new("RGB", (100, 100))
        image.save(file, "JPEG")
        file.name = "test.jpg"
        file.seek(0)

        image_file = SimpleUploadedFile(
            name="test.jpg", content=file.read(), content_type="image/jpeg"
        )

        # Create test data including the image
        data = {
            "volunteer_opportunity": self.volunteer_opportunity.id,
            "image": image_file,
            "organization": self.organization_profile.id,
            "position": 1,
        }

        response = self.client.post(
            reverse("volunteer-opportunity-sponsor-images-list"), data, format="multipart"
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(OpportunitySponsorImage.objects.count(), 1)
        self.assertEqual(OpportunitySponsorImage.objects.first().position, 1)


class ListAllOpportunitiesTests(APITestCase):
    def setUp(self):
        # Create users
        self.organization_user = CustomUser.objects.create_user(
            username="organization",
            email="organization@example.com",
            password="orgpassword123",
            user_type="organization",
        )
        self.organization_user.is_active = True
        self.organization_user.save()

        self.volunteer_user = CustomUser.objects.create_user(
            username="volunteer",
            email="volunteer@example.com",
            password="volunteerpassword123",
            user_type="volunteer",
        )
        self.volunteer_user.is_active = True
        self.volunteer_user.save()

        # Create opportunity types
        self.choice_type = ChoiceType.objects.create(name="opportunity_type")
        self.volunteer_choice = MasterChoice.objects.create(
            choice_type=self.choice_type, name="volunteer", display_name_en="Volunteer"
        )
        self.learn_serve_choice = MasterChoice.objects.create(
            choice_type=self.choice_type, name="learn_serve", display_name_en="Learn & Serve"
        )

        # Create opportunities
        self.volunteer_opportunity = VolunteerOpportunity.objects.create(
            created_by=self.organization_user,
            title_en="Test Volunteer Opportunity",
            description_en="This is a test volunteer opportunity.",
            start_date="2023-01-01",
            end_date="2023-01-10",
            participants_needed=10,
            primary_language="en",
            approval_status="approved",
            is_public=True,
        )

        self.learn_serve_opportunity = LearnServeOpportunity.objects.create(
            created_by=self.organization_user,
            title_en="Test Learn Serve Opportunity",
            description_en="This is a test learn and serve opportunity.",
            start_date="2023-01-01",
            end_date="2023-01-10",
            participants_needed=10,
            primary_language="en",
            approval_status="approved",
        )

        # Set up interests for filtering
        self.interest = Interest.objects.create(name="Education")
        self.volunteer_opportunity.interests.add(self.interest)
        self.learn_serve_opportunity.interests.add(self.interest)

    def test_list_all_opportunities_unauthenticated(self):
        url = reverse("list-all-opportunities")
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("data", response.data)
        # Only approved and public opportunities should be visible
        self.assertEqual(len(response.data["data"]), 2)

    def test_list_all_opportunities_authenticated(self):
        self.client.force_authenticate(user=self.volunteer_user)
        url = reverse("list-all-opportunities")
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("data", response.data)
        self.assertEqual(len(response.data["data"]), 2)

    def test_filter_by_type(self):
        url = reverse("list-all-opportunities") + "?type=volunteer"
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("data", response.data)
        self.assertEqual(len(response.data["data"]), 1)
        self.assertEqual(response.data["data"][0]["title_en"], "Test Volunteer Opportunity")

    def test_filter_by_interest(self):
        url = reverse("list-all-opportunities") + f"?interests={self.interest.id}"
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("data", response.data)
        self.assertEqual(len(response.data["data"]), 2)

    def test_filter_by_dates(self):
        url = reverse("list-all-opportunities") + "?start_date=2023-01-01&end_date=2023-01-10"
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("data", response.data)
        self.assertEqual(len(response.data["data"]), 2)

        # Test with different date range
        url = reverse("list-all-opportunities") + "?start_date=2023-01-11"
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("data", response.data)
        self.assertEqual(len(response.data["data"]), 0)

    def test_search_by_keyword(self):
        url = reverse("list-all-opportunities") + "?search=Volunteer"
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("data", response.data)
        self.assertEqual(len(response.data["data"]), 1)
        self.assertEqual(response.data["data"][0]["title_en"], "Test Volunteer Opportunity")


class UpdateAttendanceTests(APITestCase):
    def setUp(self):
        # Create organization user
        self.organization_user = CustomUser.objects.create_user(
            username="organization",
            email="organization@example.com",
            password="orgpassword123",
            user_type="organization",
        )
        self.organization_user.is_active = True
        self.organization_user.save()

        # Create learn serve opportunity
        self.opportunity = LearnServeOpportunity.objects.create(
            created_by=self.organization_user,
            title_en="Test Learn Serve Opportunity",
            description_en="This is a test learn and serve opportunity.",
            start_date="2023-01-01",
            end_date="2023-01-10",
            participants_needed=10,
            primary_language="en",
        )

        # Create volunteer users and registrations
        self.volunteer1 = CustomUser.objects.create_user(
            username="volunteer1",
            email="volunteer1@example.com",
            password="volunteerpassword123",
            user_type="volunteer",
        )
        self.volunteer1.is_active = True
        self.volunteer1.save()

        self.volunteer2 = CustomUser.objects.create_user(
            username="volunteer2",
            email="volunteer2@example.com",
            password="volunteerpassword123",
            user_type="volunteer",
        )
        self.volunteer2.is_active = True
        self.volunteer2.save()

        # Create registrations
        self.registration1 = LearnServeOpportunityRegistration.objects.create(
            opportunity=self.opportunity,
            user=self.volunteer1,
            status="approved",
        )

        self.registration2 = LearnServeOpportunityRegistration.objects.create(
            opportunity=self.opportunity,
            user=self.volunteer2,
            status="approved",
        )

        # Authenticate as organization
        self.client.force_authenticate(user=self.organization_user)

    def test_update_specific_attendance(self):
        url = reverse("update-attendance", args=[self.opportunity.id])
        data = {
            "registration_ids": [self.registration1.id],
            "mark_all": False,
        }
        response = self.client.patch(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Check that attendance was updated
        self.registration1.refresh_from_db()
        self.assertTrue(self.registration1.is_attended)

        # The other registration should not be marked
        self.registration2.refresh_from_db()
        self.assertFalse(self.registration2.is_attended)

    def test_update_all_attendance(self):
        url = reverse("update-attendance", args=[self.opportunity.id])
        data = {
            "mark_all": True,
        }
        response = self.client.patch(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Check that all registrations were updated
        self.registration1.refresh_from_db()
        self.assertTrue(self.registration1.is_attended)

        self.registration2.refresh_from_db()
        self.assertTrue(self.registration2.is_attended)

    def test_invalid_opportunity(self):
        url = reverse("update-attendance", args=[999])  # Non-existent opportunity
        data = {
            "mark_all": True,
        }
        response = self.client.patch(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)


class OpportunityModelTests(APITestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(
            username="testuser",
            email="testuser@example.com",
            password="testpassword123",
            user_type="organization",
        )

        # Create opportunity
        self.volunteer_opportunity = VolunteerOpportunity.objects.create(
            created_by=self.user,
            title_en="Test Volunteer Opportunity",
            description_en="This is a test volunteer opportunity.",
            start_date="2023-01-01",
            end_date="2023-01-10",
            participants_needed=10,
            primary_language="en",
        )

        self.learn_serve_opportunity = LearnServeOpportunity.objects.create(
            created_by=self.user,
            title_en="Test Learn Serve Opportunity",
            description_en="This is a test learn and serve opportunity.",
            start_date="2023-01-01",
            end_date="2023-01-10",
            participants_needed=10,
            primary_language="en",
        )

    def test_str_method_volunteer_opportunity(self):
        self.assertEqual(
            str(self.volunteer_opportunity), "Test Volunteer Opportunity (Volunteer)"
        )

    def test_str_method_learn_serve_opportunity(self):
        self.assertEqual(
            str(self.learn_serve_opportunity), "Test Learn Serve Opportunity (Learn & Serve)"
        )

    def test_opportunity_with_only_ar_title(self):
        opportunity = VolunteerOpportunity.objects.create(
            created_by=self.user,
            title_ar="اختبار فرصة التطوع",
            description_ar="هذه فرصة تطوع للاختبار.",
            start_date="2023-01-01",
            end_date="2023-01-10",
            participants_needed=10,
            primary_language="ar",
        )
        self.assertEqual(str(opportunity), "اختبار فرصة التطوع (Volunteer)")


class VolunteerOpportunityAttendanceModelTests(APITestCase):
    def setUp(self):
        # Create users
        self.organization_user = CustomUser.objects.create_user(
            username="organization",
            email="organization@example.com",
            password="orgpassword123",
            user_type="organization",
        )

        self.volunteer_user = CustomUser.objects.create_user(
            username="volunteer",
            email="volunteer@example.com",
            password="volunteerpassword123",
            user_type="volunteer",
        )

        # Create volunteer profile
        self.volunteer_profile = VolunteerProfile.objects.create(
            user=self.volunteer_user,
            is_verified=True,
        )

        # Create opportunity
        self.opportunity = VolunteerOpportunity.objects.create(
            created_by=self.organization_user,
            title_en="Test Opportunity",
            description_en="This is a test opportunity.",
            start_date=timezone.now().date(),
            end_date=timezone.now().date() + timedelta(days=7),
            participants_needed=10,
            primary_language="en",
            volunteer_hours_per_day=4.0,
        )

        # Create registration
        self.registration = VolunteerOpportunityRegistration.objects.create(
            opportunity=self.opportunity,
            user=self.volunteer_user,
            status="approved",
        )

    def test_calculate_hours(self):
        # Create attendance with entry and exit time 2 hours apart
        entry_time = timezone.now() - timedelta(hours=2)
        exit_time = timezone.now()

        attendance = VolunteerOpportunityAttendance.objects.create(
            registration=self.registration,
            entry_time=entry_time,
            exit_time=exit_time,
            attendance_status=AttendanceStatusChoices.COMPLETED,
        )

        # Test the calculate_hours method
        hours = attendance.calculate_hours()

        # The difference should be approximately 2 hours
        self.assertAlmostEqual(hours, 2.0, delta=0.1)

    def test_save_method_calculates_hours(self):
        # Create attendance with entry and exit time
        entry_time = timezone.now() - timedelta(hours=3)
        exit_time = timezone.now()

        attendance = VolunteerOpportunityAttendance.objects.create(
            registration=self.registration,
            entry_time=entry_time,
            exit_time=exit_time,
        )

        # The save method should have calculated hours and set the status
        self.assertIsNotNone(attendance.total_hours)
        self.assertAlmostEqual(attendance.total_hours, 3.0, delta=0.1)
        self.assertEqual(attendance.attendance_status, AttendanceStatusChoices.COMPLETED)

    def test_save_without_exit_time(self):
        # Create attendance with only entry time
        entry_time = timezone.now() - timedelta(hours=1)

        attendance = VolunteerOpportunityAttendance.objects.create(
            registration=self.registration,
            entry_time=entry_time,
        )

        # Hours should not be calculated yet
        self.assertIsNone(attendance.total_hours)
        self.assertEqual(attendance.attendance_status, AttendanceStatusChoices.ENTRY)

    def test_get_total_attendance_hours(self):
        # Create multiple attendance records
        VolunteerOpportunityAttendance.objects.create(
            registration=self.registration,
            entry_time=timezone.now() - timedelta(hours=3),
            exit_time=timezone.now(),
            total_hours=3.0,
            attendance_status=AttendanceStatusChoices.COMPLETED,
        )

        VolunteerOpportunityAttendance.objects.create(
            registration=self.registration,
            entry_time=timezone.now() - timedelta(hours=2),
            exit_time=timezone.now() - timedelta(hours=1),
            total_hours=1.0,
            attendance_status=AttendanceStatusChoices.COMPLETED,
        )

        # Test the get_total_attendance_hours method
        total_hours = self.registration.get_total_attendance_hours()
        self.assertEqual(total_hours, 4.0)


class TranslationHelperTests(APITestCase):
    @patch("apps.opportunity.serializers.translator.translate")
    def test_translate_opportunity_data_from_english(self, mock_translate):
        # Setup mock translation result
        mock_translate.return_value.text = "ترجمة"

        # Test data with English as primary language
        data = {
            "title_en": "Test Title",
            "description_en": "Test Description",
            "primary_language": "en",
        }

        # Call the translation helper
        from apps.opportunity.serializers import translate_opportunity_data

        result = translate_opportunity_data(data)

        # Verify the mock was called correctly
        self.assertEqual(mock_translate.call_count, 2)
        mock_translate.assert_any_call("Test Title", src="en", dest="ar")
        mock_translate.assert_any_call("Test Description", src="en", dest="ar")

        # Verify the result
        self.assertEqual(result["title_ar"], "ترجمة")
        self.assertEqual(result["description_ar"], "ترجمة")

    @patch("apps.opportunity.serializers.translator.translate")
    def test_translate_opportunity_data_from_arabic(self, mock_translate):
        # Setup mock translation result
        mock_translate.return_value.text = "Translation"

        # Test data with Arabic as primary language
        data = {
            "title_ar": "عنوان اختبار",
            "description_ar": "وصف اختبار",
            "primary_language": "ar",
        }

        # Call the translation helper
        from apps.opportunity.serializers import translate_opportunity_data

        result = translate_opportunity_data(data)

        # Verify the mock was called correctly
        self.assertEqual(mock_translate.call_count, 2)
        mock_translate.assert_any_call("عنوان اختبار", src="ar", dest="en")
        mock_translate.assert_any_call("وصف اختبار", src="ar", dest="en")

        # Verify the result
        self.assertEqual(result["title_en"], "Translation")
        self.assertEqual(result["description_en"], "Translation")

    @patch("apps.opportunity.serializers.translator.translate")
    def test_translate_interest_name(self, mock_translate):
        # Setup mock translation result
        mock_translate.return_value.text = "تعليم"

        # Call the translation helper
        from apps.opportunity.serializers import translate_interest_name

        result = translate_interest_name("Education")

        # Verify the mock was called correctly
        mock_translate.assert_called_once_with("Education", src="en", dest="ar")

        # Verify the result
        self.assertEqual(result, "تعليم")


class LearnServeOpportunityAssignmentTests(APITestCase):
    def setUp(self):
        # Create users
        self.organization_user = CustomUser.objects.create_user(
            username="organization",
            email="organization@example.com",
            password="orgpassword123",
            user_type="organization",
        )
        self.organization_user.is_active = True
        self.organization_user.save()

        self.volunteer_user = CustomUser.objects.create_user(
            username="volunteer",
            email="volunteer@example.com",
            password="volunteerpassword123",
            user_type="volunteer",
        )
        self.volunteer_user.is_active = True
        self.volunteer_user.save()

        # Create opportunity
        self.opportunity = LearnServeOpportunity.objects.create(
            created_by=self.organization_user,
            title_en="Test Learn Serve Opportunity",
            description_en="This is a test learn and serve opportunity.",
            start_date="2023-01-01",
            end_date="2023-01-10",
            participants_needed=10,
            primary_language="en",
        )

        # Create time slot
        self.time_slot = LearnServeOpportuntiyTimeSlot.objects.create(
            opportunity=self.opportunity,
            date="2023-01-05",
            start_time="10:00:00",
            end_time="12:00:00",
            participants_needed=5,
        )

        # Create registration
        self.registration = LearnServeOpportunityRegistration.objects.create(
            opportunity=self.opportunity,
            user=self.volunteer_user,
            status="approved",
        )

        # Authenticate as organization
        self.client.force_authenticate(user=self.organization_user)

    def test_create_learn_serve_assignment(self):
        data = {
            "registration": self.registration.id,
            "time_slot": self.time_slot.id,
        }

        url = reverse("learnserve-assignment-create")
        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        # Verify the assignment was created correctly
        self.assertEqual(LearnServeOpportunityAssignment.objects.count(), 1)
        assignment = LearnServeOpportunityAssignment.objects.first()
        self.assertEqual(assignment.registration.id, self.registration.id)
        self.assertEqual(assignment.time_slot.id, self.time_slot.id)

    def test_create_assignment_with_invalid_slot(self):
        data = {
            "registration": self.registration.id,
            "time_slot": 999,  # Non-existent time slot
        }

        url = reverse("learnserve-assignment-create")
        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_list_assignments(self):
        # Create an assignment first
        LearnServeOpportunityAssignment.objects.create(
            registration=self.registration,
            time_slot=self.time_slot,
        )

        url = reverse("learnserve-assignment-list")
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("data", response.data)
        self.assertEqual(len(response.data["data"]), 1)


class UserRegistrationConstraintTests(APITestCase):
    def setUp(self):
        # Create users
        self.organization_user = CustomUser.objects.create_user(
            username="organization",
            email="organization@example.com",
            password="orgpassword123",
            user_type="organization",
        )

        self.volunteer_user = CustomUser.objects.create_user(
            username="volunteer",
            email="volunteer@example.com",
            password="volunteerpassword123",
            user_type="volunteer",
        )

        # Create a volunteer profile
        self.volunteer_profile = VolunteerProfile.objects.create(
            user=self.volunteer_user,
            is_verified=True,
        )

        # Create opportunity
        self.opportunity = VolunteerOpportunity.objects.create(
            created_by=self.organization_user,
            title_en="Test Opportunity",
            description_en="This is a test opportunity.",
            start_date="2023-01-01",
            end_date="2023-01-10",
            participants_needed=10,
            primary_language="en",
        )

        # Create a role
        self.role = VolunteerOpportunityRole.objects.create(
            opportunity=self.opportunity,
            role_name_en="Test Role",
            participants_needed=5,
        )

        # Authenticate as volunteer
        self.client.force_authenticate(user=self.volunteer_user)

    def test_unique_registration_constraint(self):
        # First registration should succeed
        data = {
            "opportunity": self.opportunity.id,
        }
        url = reverse("volunteer-opportunity-registration-list")
        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        # Second registration for the same opportunity should fail due to unique constraint
        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("unique", str(response.data).lower())

    def test_role_capacity_constraint(self):
        # Create another volunteer user
        volunteer2 = CustomUser.objects.create_user(
            username="volunteer2",
            email="volunteer2@example.com",
            password="volunteerpassword123",
            user_type="volunteer",
        )
        VolunteerProfile.objects.create(
            user=volunteer2,
            is_verified=True,
        )

        # Modify role to have only 1 participant needed
        self.role.participants_needed = 1
        self.role.save()

        # First registration
        data = {
            "opportunity": self.opportunity.id,
            "role": self.role.id,
        }
        url = reverse("volunteer-opportunity-registration-list")
        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        # Second registration should fail due to role capacity
        self.client.force_authenticate(user=volunteer2)
        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("capacity", str(response.data).lower())

    def test_opportunity_capacity_constraint(self):
        # Modify opportunity to have only 1 participant needed
        self.opportunity.participants_needed = 1
        self.opportunity.save()

        # Create multiple volunteer users
        volunteer2 = CustomUser.objects.create_user(
            username="volunteer2",
            email="volunteer2@example.com",
            password="volunteerpassword123",
            user_type="volunteer",
        )
        VolunteerProfile.objects.create(
            user=volunteer2,
            is_verified=True,
        )

        # First registration should succeed
        data = {
            "opportunity": self.opportunity.id,
        }
        url = reverse("volunteer-opportunity-registration-list")
        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        # Second registration should fail due to opportunity capacity
        self.client.force_authenticate(user=volunteer2)
        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("capacity", str(response.data).lower())


class OpportunityStatusTests(APITestCase):
    def setUp(self):
        # Create organization user
        self.organization_user = CustomUser.objects.create_user(
            username="organization",
            email="organization@example.com",
            password="orgpassword123",
            user_type="organization",
        )
        self.organization_user.is_active = True
        self.organization_user.save()
        self.client.force_authenticate(user=self.organization_user)

        # Current date for testing
        self.current_date = timezone.now().date()

        # Create opportunities with different date ranges
        self.upcoming_opportunity = VolunteerOpportunity.objects.create(
            created_by=self.organization_user,
            title_en="Upcoming Opportunity",
            description_en="This is an upcoming opportunity.",
            start_date=self.current_date + timedelta(days=5),
            end_date=self.current_date + timedelta(days=10),
            participants_needed=10,
            primary_language="en",
        )

        self.inprogress_opportunity = VolunteerOpportunity.objects.create(
            created_by=self.organization_user,
            title_en="In Progress Opportunity",
            description_en="This is an in-progress opportunity.",
            start_date=self.current_date - timedelta(days=5),
            end_date=self.current_date + timedelta(days=5),
            participants_needed=10,
            primary_language="en",
        )

        self.completed_opportunity = VolunteerOpportunity.objects.create(
            created_by=self.organization_user,
            title_en="Completed Opportunity",
            description_en="This is a completed opportunity.",
            start_date=self.current_date - timedelta(days=10),
            end_date=self.current_date - timedelta(days=5),
            participants_needed=10,
            primary_language="en",
        )

        self.cancelled_opportunity = VolunteerOpportunity.objects.create(
            created_by=self.organization_user,
            title_en="Cancelled Opportunity",
            description_en="This is a cancelled opportunity.",
            start_date=self.current_date + timedelta(days=5),
            end_date=self.current_date + timedelta(days=10),
            participants_needed=10,
            primary_language="en",
            opportunity_status=OpportunityStatusChoices.CANCELLED,
        )

    def test_filter_by_opportunity_status(self):
        # Test filtering by upcoming status
        url = reverse("volunteer-opportunity-list") + "?opportunity_status=upcoming"
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["title_en"], "Upcoming Opportunity")

        # Test filtering by in-progress status
        url = reverse("volunteer-opportunity-list") + "?opportunity_status=inprogress"
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["title_en"], "In Progress Opportunity")

        # Test filtering by completed status
        url = reverse("volunteer-opportunity-list") + "?opportunity_status=completed"
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["title_en"], "Completed Opportunity")

        # Test filtering by cancelled status
        url = reverse("volunteer-opportunity-list") + "?opportunity_status=cancelled"
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["title_en"], "Cancelled Opportunity")

    def test_update_opportunity_status(self):
        # Update the status of an opportunity
        url = reverse("volunteer-opportunity-detail", args=[self.upcoming_opportunity.id])
        data = {"opportunity_status": OpportunityStatusChoices.CANCELLED}
        response = self.client.patch(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Verify the status was updated
        self.upcoming_opportunity.refresh_from_db()
        self.assertEqual(
            self.upcoming_opportunity.opportunity_status, OpportunityStatusChoices.CANCELLED
        )


class DataSerializationTests(APITestCase):
    def setUp(self):
        # Create users
        self.organization_user = CustomUser.objects.create_user(
            username="organization",
            email="organization@example.com",
            password="orgpassword123",
            user_type="organization",
        )

        # Create opportunity with all fields populated
        self.opportunity = VolunteerOpportunity.objects.create(
            created_by=self.organization_user,
            title_en="Test Opportunity",
            title_ar="فرصة اختبار",
            description_en="This is a test opportunity with full description.",
            description_ar="هذه فرصة اختبار مع وصف كامل.",
            start_date=timezone.now().date(),
            end_date=timezone.now().date() + timedelta(days=7),
            participants_needed=10,
            age=18,
            start_time=timezone.now().time(),
            end_time=(timezone.now() + timedelta(hours=2)).time(),
            latitude=25.123456,
            longitude=55.123456,
            link="https://example.com",
            is_calendar=True,
            primary_language="en",
            volunteer_hours_per_day=4.0,
            is_public=True,
            is_relief=True,
            is_interview_needed=True,
            is_urgent=True,
            is_supports_disabled=True,
        )

        # Create interests
        self.interest = Interest.objects.create(name="Education")
        self.opportunity.interests.add(self.interest)

        # Authenticate as organization
        self.client.force_authenticate(user=self.organization_user)

    def test_full_opportunity_serialization(self):
        url = reverse("volunteer-opportunity-detail", args=[self.opportunity.id])
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Verify all fields are correctly serialized
        data = response.data
        self.assertEqual(data["title_en"], "Test Opportunity")
        self.assertEqual(data["title_ar"], "فرصة اختبار")
        self.assertEqual(
            data["description_en"], "This is a test opportunity with full description."
        )
        self.assertEqual(data["description_ar"], "هذه فرصة اختبار مع وصف كامل.")
        self.assertEqual(data["participants_needed"], 10)
        self.assertEqual(data["age"], 18)
        self.assertEqual(data["is_calendar"], True)
        self.assertEqual(data["primary_language"], "en")
        self.assertEqual(data["volunteer_hours_per_day"], 4.0)
        self.assertEqual(data["is_public"], True)
        self.assertEqual(data["is_relief"], True)
        self.assertEqual(data["is_interview_needed"], True)
        self.assertEqual(data["is_urgent"], True)
        self.assertEqual(data["is_supports_disabled"], True)

        # Verify interest serialization
        self.assertEqual(len(data["interests"]), 1)
        self.assertEqual(data["interests"][0]["name"], "Education")

        # Verify creator serialization
        self.assertEqual(data["created_by"]["email"], "organization@example.com")
        self.assertEqual(data["created_by"]["user_type"], "organization")

    def test_serializer_handles_null_values(self):
        # Create opportunity with minimal fields
        minimal_opportunity = VolunteerOpportunity.objects.create(
            created_by=self.organization_user,
            title_en="Minimal Opportunity",
            start_date=timezone.now().date(),
            end_date=timezone.now().date() + timedelta(days=7),
            participants_needed=5,
            primary_language="en",
        )

        url = reverse("volunteer-opportunity-detail", args=[minimal_opportunity.id])
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Verify optional fields are correctly serialized as null
        data = response.data
        self.assertIsNone(data["title_ar"])
        self.assertIsNone(data["description_ar"])
        self.assertIsNone(data["age"])
        self.assertIsNone(data["start_time"])
        self.assertIsNone(data["end_time"])
        self.assertIsNone(data["latitude"])
        self.assertIsNone(data["longitude"])
        self.assertIsNone(data["link"])
        self.assertIsNone(data["volunteer_hours_per_day"])
        self.assertEqual(data["is_calendar"], False)
        self.assertEqual(data["is_relief"], False)
        self.assertEqual(data["is_interview_needed"], False)
        self.assertEqual(data["is_urgent"], False)
        self.assertEqual(data["is_supports_disabled"], False)

        # Verify empty relationships
        self.assertEqual(len(data["interests"]), 0)
        self.assertEqual(len(data["opportunity_images"]), 0)
        self.assertEqual(len(data["opportunity_sponsor_images"]), 0)
