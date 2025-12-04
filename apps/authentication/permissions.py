from __future__ import annotations

from rest_framework.permissions import BasePermission

from apps.organizationprofile.constants import OrganizationStatusChoices


class IsOrganizerApproved(BasePermission):
    """
    Custom permission to only allow access to approved organizers.
    """

    def has_permission(self, request, view):
        user = request.user
        if user.is_authenticated and hasattr(user, "organizer_profile"):
            return (
                user.organizer_profile.organization_status
                == OrganizationStatusChoices.APPROVED
            )
        return False
