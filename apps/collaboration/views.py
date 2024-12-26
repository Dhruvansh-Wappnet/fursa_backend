from __future__ import annotations

from rest_framework.viewsets import ModelViewSet

from .models import Organization
from .models import Team
from .models import TeamMember
from .serializers import OrganizationSerializer
from .serializers import TeamMemberSerializer
from .serializers import TeamSerializer


class OrganizationViewSet(ModelViewSet):
    """
    A viewset for viewing and editing organization instances.
    """

    queryset = Organization.objects.all()
    serializer_class = OrganizationSerializer

    def get_queryset(self):
        """
        Optionally filter the organizations based on the logged-in user.
        """
        user = self.request.user
        # Example: Return only organizations created by the logged-in user
        return self.queryset.filter(creator=user)

    def perform_create(self, serializer):
        """
        Assign the logged-in user as the creator of the organization.
        """
        serializer.save(creator=self.request.user)


class TeamViewSet(ModelViewSet):
    """
    CRUD API for Team
    """

    queryset = Team.objects.all()
    serializer_class = TeamSerializer


class TeamMemberViewSet(ModelViewSet):
    """
    CRUD API for TeamMember
    """

    queryset = TeamMember.objects.all()
    serializer_class = TeamMemberSerializer
