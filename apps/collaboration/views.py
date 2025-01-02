from __future__ import annotations

from django.db.models import Count
from django.db.models import Sum
from django.utils.timezone import now
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.viewsets import ModelViewSet

from .models import Organization
from .models import Role
from .models import Task
from .serializers import OrganizationSerializer
from .serializers import RoleSerializer
from .serializers import TaskSerializer
from apps.base.paginator import CustomPageNumberPagination
from apps.event.models import Opportunity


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


class OrganizationHoursAPIView(APIView):
    pagination_class = CustomPageNumberPagination

    @swagger_auto_schema(
        manual_parameters=[
            openapi.Parameter(
                "year",
                openapi.IN_QUERY,
                description="The year to filter by (optional, defaults to current year)",
                type=openapi.TYPE_INTEGER,
            ),
        ],
        operation_description=(
            "Get a list of organizations with the total volunteering hours they have "
            "organized for a specific or current year, "
            "ordered by hours in descending order."
        ),
    )
    def get(self, request, *args, **kwargs):
        # Get the year from the query parameters, default to the current year
        year = request.query_params.get("year", now().year)

        try:
            # Filter opportunities by year & aggregate the volunteering hours per organization
            opportunities = (
                Opportunity.objects.filter(start_datetime__year=year)
                .values("organizer")
                .annotate(
                    total_volunteering_time=Sum("volunteering_time"),
                    event_count=Count(
                        "id"
                    ),  # Count the number of opportunities for each organization
                )
                .order_by(
                    "-total_volunteering_time"
                )  # Order by total_volunteering_time in descending order
            )

            if not opportunities:
                return Response(
                    {"error": f"No opportunities found for the year {year}."},
                    status=status.HTTP_404_NOT_FOUND,
                )

            # Function to convert total seconds (timedelta) to hh:mm:ss format
            def seconds_to_hms(timedelta_obj):
                # Calculate total seconds manually from the timedelta object
                total_seconds = (
                    timedelta_obj.days * 24 * 3600
                    + timedelta_obj.seconds
                    + timedelta_obj.microseconds / 1e6
                )
                hours = total_seconds // 3600
                minutes = (total_seconds % 3600) // 60
                remaining_seconds = total_seconds % 60
                return f"{int(hours):02}:{int(minutes):02}:{int(remaining_seconds):02}"

            # Organize the results and fetch the corresponding organizations
            results = []
            for opportunity in opportunities:
                organization = Organization.objects.get(id=opportunity["organizer"])
                total_volunteering_time = seconds_to_hms(
                    opportunity["total_volunteering_time"]
                )

                results.append(
                    {
                        "organization": OrganizationSerializer(organization).data,
                        "total_volunteering_time": total_volunteering_time,
                        "event_count": opportunity["event_count"],  # Include the event count
                        "year": year,
                    }
                )

            # Pagination
            paginator = self.pagination_class()
            paginated_results = paginator.paginate_queryset(results, request)

            # Return the paginated response with the sorted results
            return paginator.get_paginated_response(paginated_results)

        except Exception as e:
            return Response(
                {"error": str(e)},
                status=status.HTTP_400_BAD_REQUEST,
            )
