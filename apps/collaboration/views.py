from __future__ import annotations

from datetime import datetime

from django.db.models import Count
from django.db.models import Sum
from django.shortcuts import get_object_or_404
from django.utils.dateparse import parse_date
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
from apps.event.serializers import OpportunitySerializer
from apps.profile.models import VolunteerRegistration
from apps.profile.serializers import VolunteerSerializer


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
            openapi.Parameter(
                "start_date",
                openapi.IN_QUERY,
                description="Start date for the range filter (format: YYYY-MM-DD)",
                type=openapi.TYPE_STRING,
            ),
            openapi.Parameter(
                "end_date",
                openapi.IN_QUERY,
                description="End date for the range filter (format: YYYY-MM-DD)",
                type=openapi.TYPE_STRING,
            ),
        ],
        operation_description=(
            "Get a list of organizations with the total volunteering hours they have "
            "organized for a specific or current year, "
            "ordered by hours in descending order. You can also filter by date range."
        ),
    )
    def get(self, request, *args, **kwargs):
        # Get the year, start_date, and end_date from the query parameters
        year = request.query_params.get("year", None)  # No default year
        start_date = request.query_params.get("start_date", None)
        end_date = request.query_params.get("end_date", None)

        if not year:
            year = now().year

        try:
            # Build the filter query for opportunities
            filter_query = Opportunity.objects.all()

            # Apply date range filter if both start_date and end_date are provided
            if start_date and end_date:
                try:
                    start_date_parsed = parse_date(start_date)
                    end_date_parsed = parse_date(end_date)

                    if not start_date_parsed or not end_date_parsed:
                        raise ValueError
                    filter_query = filter_query.filter(
                        start_datetime__range=(start_date_parsed, end_date_parsed)
                    )
                except ValueError:
                    return Response(
                        {
                            "error": "Invalid date format. "
                            "Use YYYY-MM-DD for start_date and end_date."
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )

            # If no date range is passed, and year is provided, apply year filter
            elif year:
                filter_query = filter_query.filter(start_datetime__year=year)

            # Aggregate the volunteering time per organization
            opportunities = (
                filter_query.values("organizer")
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
                    {"error": "No opportunities found for the given filters."},
                    status=status.HTTP_404_NOT_FOUND,
                )

            # Function to convert total seconds (timedelta) to hh:mm:ss format
            def seconds_to_hms(timedelta_obj):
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
                        "year": year if year else None,  # Include year if it was used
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


class OrganizationEventsAPIView(APIView):
    pagination_class = CustomPageNumberPagination

    @swagger_auto_schema(
        manual_parameters=[
            openapi.Parameter(
                "start_date",
                openapi.IN_QUERY,
                description="Start date (YYYY-MM-DD)",
                type=openapi.TYPE_STRING,
            ),
            openapi.Parameter(
                "end_date",
                openapi.IN_QUERY,
                description="End date (YYYY-MM-DD)",
                type=openapi.TYPE_STRING,
            ),
            openapi.Parameter(
                "search",
                openapi.IN_QUERY,
                description="Search by opportunity title",
                type=openapi.TYPE_STRING,
            ),
        ]
    )
    def get(self, request, organization_id):
        try:
            organization = Organization.objects.get(id=organization_id)
        except Organization.DoesNotExist:
            return Response(
                {"error": "Organization not found"},
                status=status.HTTP_404_NOT_FOUND,
            )

        # Date filter parameters
        start_date = request.query_params.get("start_date")
        end_date = request.query_params.get("end_date")

        # Get search filter if present
        search = request.query_params.get("search", None)

        # Base query for workshops and opportunities
        opportunities = Opportunity.objects.filter(organizer=organization).distinct()

        # Apply date filters if provided
        if start_date:
            try:
                start_datetime = datetime.strptime(start_date, "%Y-%m-%d")
                opportunities = opportunities.filter(start_datetime__date__gte=start_datetime)
            except ValueError:
                return Response(
                    {"error": "Invalid start_date format. Expected format: YYYY-MM-DD"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        if end_date:
            try:
                end_datetime = datetime.strptime(end_date, "%Y-%m-%d")
                opportunities = opportunities.filter(end_datetime__date__lte=end_datetime)
            except ValueError:
                return Response(
                    {"error": "Invalid end_date format. Expected format: YYYY-MM-DD"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        # Apply search filter if present
        if search:
            opportunities = opportunities.filter(title__icontains=search)

        # Initialize paginator
        paginator = self.pagination_class()

        # Paginate queryset
        paginated_opportunities = paginator.paginate_queryset(opportunities, request)

        # Serialize paginated queryset
        serialized_opportunities = OpportunitySerializer(
            paginated_opportunities, many=True
        ).data

        # Return paginated response
        return paginator.get_paginated_response(serialized_opportunities)


class OrganizationOpportunityVolunteersAPIView(APIView):
    pagination_class = CustomPageNumberPagination

    def get(self, request, organization_id):
        # Get the organization and check permissions
        organization = get_object_or_404(Organization, id=organization_id)
        if organization.creator != request.user:
            return Response(
                {
                    "detail": "You do not have permission to view "
                    "this organization's opportunities."
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        # Count total organized opportunities
        total_opportunities = Opportunity.objects.filter(organizer=organization).count()

        # Retrieve all volunteers for the organization's opportunities
        volunteer_registrations = VolunteerRegistration.objects.filter(
            opportunity__organizer=organization
        ).select_related("volunteer")

        volunteers = {registration.volunteer for registration in volunteer_registrations}

        # Serialize volunteer data
        serializer = VolunteerSerializer(volunteers, many=True)

        # Apply pagination
        paginator = CustomPageNumberPagination()
        paginated_volunteers = paginator.paginate_queryset(list(volunteers), request)  # noqa

        # Paginated response with opportunity count
        return paginator.get_paginated_response(
            {"total_opportunities": total_opportunities, "volunteers": serializer.data}
        )
