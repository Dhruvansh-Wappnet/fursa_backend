from __future__ import annotations

from django.db.models import Q
from rest_framework.viewsets import ModelViewSet

from .models import Organization
from .models import Task
from .models import Team
from .models import TeamMember
from .serializers import OrganizationSerializer
from .serializers import TaskSerializer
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


class TaskViewSet(ModelViewSet):
    queryset = Task.objects.all()
    serializer_class = TaskSerializer
    # filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    # filterset_fields = ["status", "priority", "assignee", "team"]
    # search_fields = ["title", "description"]
    # ordering_fields = ["created_at", "updated_at", "due_date"]
    # ordering = ["-created_at"]

    def get_queryset(self):
        """
        Filter tasks based on user's team membership
        """
        user = self.request.user
        return Task.objects.filter(
            Q(team__members__user=user) | Q(assignee=user) | Q(created_by=user)
        ).distinct()
