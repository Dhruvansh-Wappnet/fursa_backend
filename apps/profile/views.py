from __future__ import annotations

from django.db.models import Sum
from django.utils.timezone import now
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework import serializers
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.viewsets import ModelViewSet

from .models import Volunteer
from .models import VolunteerRegistration
from .models import VolunteerYearlyHour
from .serializers import VolunteerSerializer
from apps.base.paginator import CustomPageNumberPagination
from apps.collaboration.models import Role
from apps.profile.serializers import VolunteerRegistrationSerializer


class VolunteerViewSet(ModelViewSet):
    queryset = Volunteer.objects.all()
    serializer_class = VolunteerSerializer
    http_method_names = ["get", "put", "patch"]
    lookup_field = "id"


class VolunteerRegistrationViewSet(ModelViewSet):
    """
    ViewSet to manage volunteer registrations for opportunities.
    """

    queryset = VolunteerRegistration.objects.all()
    serializer_class = VolunteerRegistrationSerializer

    def perform_create(self, serializer):
        """
        Override this method to perform custom validation and creation logic before saving.
        """
        opportunity = serializer.validated_data.get("opportunity")
        workshop = serializer.validated_data.get("workshop")

        # Check if both opportunity and workshop are provided
        if opportunity and workshop:
            raise serializers.ValidationError(
                "Registration cannot be linked to both an Opportunity and a Workshop."
            )

        # Ensure that at least one is provided
        if not opportunity and not workshop:
            raise serializers.ValidationError(
                "Registration must be linked to either an Opportunity or a Workshop."
            )

        # Fetch the volunteer from the request user
        volunteer = Volunteer.objects.get(user=self.request.user)

        if opportunity:
            if opportunity.volunteers_needed <= opportunity.volunteer_registrations.count():
                raise serializers.ValidationError(
                    "This opportunity has reached its volunteer limit."
                )

            if VolunteerRegistration.objects.filter(
                opportunity=opportunity, volunteer=volunteer
            ).exists():
                raise serializers.ValidationError(
                    "Volunteer is already registered for this opportunity."
                )

        if workshop:
            if VolunteerRegistration.objects.filter(
                workshop=workshop, volunteer=volunteer
            ).exists():
                raise serializers.ValidationError(
                    "Volunteer is already registered for this workshop."
                )

        serializer.save(volunteer=volunteer)

    @action(detail=False, methods=["patch"])
    def assign_roles_bulk(self, request):
        """
        Bulk assign roles to multiple volunteer registrations.
        """
        role_id = request.data.get("role")
        registration_ids = request.data.get("registration_ids")

        if not role_id or not registration_ids:
            return Response(
                {"error": "Both 'role' and 'registration_ids' are required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Fetch the role
        try:
            role = Role.objects.get(id=role_id)
        except Role.DoesNotExist:
            return Response(
                {"error": "Role not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        # Fetch the volunteer registrations
        registrations = VolunteerRegistration.objects.filter(id__in=registration_ids)

        # Check if the number of registrations fetched matches the number of IDs provided
        if registrations.count() != len(registration_ids):
            # Find the IDs that were not found
            valid_ids = registrations.values_list("id", flat=True)
            invalid_ids = set(registration_ids) - set(valid_ids)

            return Response(
                {
                    "error": "The following registration IDs were not found: "
                    f" {list(invalid_ids)}"
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        # Assign the role to each registration
        registrations.update(role=role)

        # Serialize the updated registrations
        serializer = self.get_serializer(registrations, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


# class VolunteerStatisticsAPIView(APIView):
#     """
#     API View to retrieve statistics for a specific volunteer.
#     """

#     def get(self, request, pk):
#         # Fetch the volunteer
#         volunteer = get_object_or_404(Volunteer, pk=pk)

#         # Calculate stats
#         total_hours = volunteer.total_volunteer_hours
#         total_events_participated = (
#             volunteer.total_opportunities_participated + volunteer.attended_workshops
#         )
#         total_applied_events = volunteer.applications.count()
#         attended_events = volunteer.applications.filter(
#             attendance_confirmed=True
#         ).count()

#         attendance_rate = (
#             (attended_events / total_applied_events) * 100
#             if total_applied_events > 0
#             else 0
#         )

#         # Prepare the response data
#         data = {
#             "volunteer_id": volunteer.id,
#             "user_id": volunteer.user.id,
#             "volunteer_name": volunteer.user.get_full_name(),
#             "total_volunteer_hours": total_hours,
#             "events_participated": total_events_participated,
#             "attendance_rate": round(attendance_rate, 2),
#         }

#         return Response(data, status=status.HTTP_200_OK)


class TotalVolunteerHoursByYearAPIView(APIView):
    @swagger_auto_schema(
        manual_parameters=[
            openapi.Parameter(
                "year",
                openapi.IN_QUERY,
                description="The year to filter by (optional)",
                type=openapi.TYPE_INTEGER,
            ),
        ],
        responses={200: openapi.Response("Total volunteer hours by year")},
    )
    def get(self, request, *args, **kwargs):
        year = request.query_params.get("year")

        try:
            # If the year parameter is provided, filter by that year
            if year:
                total_hours_by_year = (
                    VolunteerYearlyHour.objects.filter(year=year)
                    .values("year")
                    .annotate(total_hours=Sum("hours_worked"))
                    .order_by("-year")
                )
            else:
                # Aggregate the total hours for each year across all volunteers
                total_hours_by_year = (
                    VolunteerYearlyHour.objects.values("year")
                    .annotate(total_hours=Sum("hours_worked"))
                    .order_by("-year")
                )

            # If there are no hours recorded for the given year or all years
            if not total_hours_by_year:
                return Response(
                    {"error": "No volunteer hours found."},
                    status=status.HTTP_404_NOT_FOUND,
                )

            # Calculate the total hours for all years if no specific year is provided
            total_hours_all_years = sum(entry["total_hours"] for entry in total_hours_by_year)

            # Prepare the response data with total hours per year and total hours for all years
            response_data = {
                "total_volunteer_hours_all_years": total_hours_all_years,
                "hours_by_year": {
                    str(entry["year"]): entry["total_hours"] for entry in total_hours_by_year
                },
            }

            return Response(response_data, status=status.HTTP_200_OK)

        except Exception as e:
            return Response(
                {"error": str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


class VolunteerDetailsAPIView(APIView):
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
    )
    def get(self, request, *args, **kwargs):
        year = request.query_params.get(
            "year", now().year
        )  # Default to current year if no year is provided

        try:
            # Fetch all volunteer's yearly hours data for the given or current year
            volunteer_hours = VolunteerYearlyHour.objects.filter(year=year).order_by(
                "-hours_worked"
            )

            if not volunteer_hours:
                return Response(
                    {"error": f"No volunteer hours found for the year {year}."},
                    status=status.HTTP_404_NOT_FOUND,
                )

            # Paginate the results
            paginator = self.pagination_class()
            paginated_result = paginator.paginate_queryset(volunteer_hours, request)

            # Serialize the data using the existing VolunteerSerializer
            volunteer_ids = [item.volunteer_id for item in paginated_result]
            volunteers = Volunteer.objects.filter(id__in=volunteer_ids)
            volunteer_serializer = VolunteerSerializer(volunteers, many=True)

            # Combine the volunteer details with their volunteer hours for the requested year
            result = []
            for volunteer, hours in zip(volunteer_serializer.data, paginated_result):
                volunteer["volunteer_hours_year"] = hours.hours_worked
                volunteer["year"] = year
                result.append(volunteer)

            # Return paginated response
            return paginator.get_paginated_response(result)

        except VolunteerYearlyHour.DoesNotExist:
            return Response(
                {"error": "Volunteer hours data not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
