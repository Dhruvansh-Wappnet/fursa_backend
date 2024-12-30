from __future__ import annotations

from rest_framework import status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet

from .models import Organization
from .models import Role
from .models import Task
from .serializers import OrganizationSerializer
from .serializers import RoleSerializer
from .serializers import TaskSerializer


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


class RoleViewSet(ModelViewSet):
    """
    Viewset for handling CRUD operations for Role.
    """

    queryset = Role.objects.all()
    serializer_class = RoleSerializer


class TaskViewSet(ModelViewSet):
    """
    Viewset for handling CRUD operations for Task.
    """

    queryset = Task.objects.all()
    serializer_class = TaskSerializer

    @action(detail=False, methods=["patch"])
    def assign_roles_bulk(self, request):
        """
        Bulk assign roles to multiple tasks.
        """
        task_ids = request.data.get("task_ids")
        role_ids = request.data.get("role_ids")

        if not task_ids or not role_ids:
            return Response(
                {"error": "Both 'task_ids' and 'role_ids' are required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Fetch tasks and roles
        tasks = Task.objects.filter(id__in=task_ids)
        roles = Role.objects.filter(id__in=role_ids)

        if tasks.count() != len(task_ids):
            return Response(
                {"error": "Some tasks not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        if roles.count() != len(role_ids):
            return Response(
                {"error": "Some roles not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        # Assign roles to each task
        for task in tasks:
            task.roles.set(roles)

        # Serialize and return the tasks with updated roles
        serializer = TaskSerializer(tasks, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)
