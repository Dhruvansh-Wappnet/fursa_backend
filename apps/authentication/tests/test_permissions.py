from __future__ import annotations

from unittest.mock import Mock
from unittest.mock import patch

from django.test import TestCase

from apps.authentication.models import CustomUser
from apps.authentication.permissions import IsOrganizerApproved
from apps.organizationprofile.constants import OrganizationStatusChoices
from apps.organizationprofile.models import OrganizationProfile


class IsOrganizerApprovedTests(TestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(
            username="testuser",
            email="testuser@example.com",
            password="testpassword123",
        )
        self.organizer_profile = OrganizationProfile.objects.create(
            user=self.user,
            organization_status=OrganizationStatusChoices.APPROVED,
        )
        self.user.organizer_profile = self.organizer_profile
        self.request = Mock(user=self.user)  # Mock the request object

    def test_permission_granted(self):
        permission = IsOrganizerApproved()
        self.assertTrue(permission.has_permission(self.request, None))

    def test_permission_denied(self):
        self.organizer_profile.organization_status = OrganizationStatusChoices.PENDING
        self.organizer_profile.save()
        permission = IsOrganizerApproved()
        self.assertFalse(permission.has_permission(self.request, None))


class IsOrganizerApprovedAdditionalTests(TestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(
            username="testuser",
            email="testuser@example.com",
            password="testpassword123",
        )
        self.request = Mock(user=self.user)

    def test_permission_denied_no_organizer_profile(self):
        permission = IsOrganizerApproved()
        self.assertFalse(permission.has_permission(self.request, None))


class MockedPermissionTests(TestCase):
    def test_permission_mock(self):
        with patch(
            "apps.authentication.permissions.IsOrganizerApproved.has_permission"
        ) as mock_has_permission:
            mock_has_permission.return_value = True
            permission = IsOrganizerApproved()
            result = permission.has_permission(Mock(user=Mock(is_authenticated=True)), None)
            self.assertTrue(result)
            mock_has_permission.assert_called_once()
