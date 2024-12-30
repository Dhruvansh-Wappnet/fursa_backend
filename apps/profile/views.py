from __future__ import annotations

from calendar import monthrange
from datetime import datetime

from django.db.models import Sum
from django.shortcuts import get_object_or_404
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters
from rest_framework import filters as drf_filters
from rest_framework import serializers
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.viewsets import ModelViewSet

from .models import Achievement
from .models import Volunteer
from .models import VolunteerRegistration
from .serializers import VolunteerSerializer
from apps.base.paginator import CustomPageNumberPagination
from apps.collaboration.models import Role
from apps.event.models import Opportunity
from apps.profile.filters import AchievementFilter
from apps.profile.serializers import VolunteerRegistrationSerializer

# from .serializers import AchievementSerializer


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

        # Fetch the opportunity
        opportunity = serializer.validated_data.get("opportunity")

        # Fetch the volunteer from the request user
        volunteer = Volunteer.objects.get(user=self.request.user)

        # Check if the opportunity allows more registrations
        if opportunity.volunteers_needed <= opportunity.volunteer_registrations.count():
            raise serializers.ValidationError(
                "This opportunity has reached its volunteer limit."
            )

        # Validate if the volunteer is already registered
        if VolunteerRegistration.objects.filter(
            opportunity=opportunity, volunteer=volunteer
        ).exists():
            raise serializers.ValidationError(
                "Volunteer is already registered for this opportunity."
            )

        # Create the volunteer registration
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
                    "error": f"The following registration IDs were not found: {list(invalid_ids)}"
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        # Assign the role to each registration
        registrations.update(role=role)

        # Serialize the updated registrations
        serializer = self.get_serializer(registrations, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


# class AchievementViewSet(ModelViewSet):
#     queryset = Achievement.objects.all()
#     serializer_class = AchievementSerializer
#     pagination_class = CustomPageNumberPagination
#     filter_backends = [drf_filters.SearchFilter, DjangoFilterBackend]
#     search_fields = ["title", "achieved_date"]
#     filterset_class = AchievementFilter


class VolunteerViewSet(ModelViewSet):
    queryset = Volunteer.objects.all()
    serializer_class = VolunteerSerializer
    http_method_names = ["get", "put", "patch"]
    lookup_field = "id"


class VolunteerStatisticsAPIView(APIView):
    """
    API View to retrieve statistics for a specific volunteer.
    """

    def get(self, request, pk):
        # Fetch the volunteer
        volunteer = get_object_or_404(Volunteer, pk=pk)

        # Calculate stats
        total_hours = volunteer.total_volunteer_hours
        total_events_participated = (
            volunteer.total_opportunities_participated + volunteer.attended_workshops
        )
        total_applied_events = volunteer.applications.count()
        attended_events = volunteer.applications.filter(attendance_confirmed=True).count()

        attendance_rate = (
            (attended_events / total_applied_events) * 100 if total_applied_events > 0 else 0
        )

        # Prepare the response data
        data = {
            "volunteer_id": volunteer.id,
            "user_id": volunteer.user.id,
            "volunteer_name": volunteer.user.get_full_name(),
            "total_volunteer_hours": total_hours,
            "events_participated": total_events_participated,
            "attendance_rate": round(attendance_rate, 2),
        }

        return Response(data, status=status.HTTP_200_OK)


class VolunteerMonthlyStatsAPI(APIView):
    def get(self, request, volunteer_id):
        # Get the volunteer object
        volunteer = Volunteer.objects.prefetch_related("applications__event").get(
            id=volunteer_id
        )

        # Initialize the result dictionary
        stats = []

        # Loop through each month (1 to 12)
        for month in range(1, 13):
            # Get the start and end dates of the month
            year = datetime.now().year
            start_date = datetime(year, month, 1)
            end_date = datetime(year, month, monthrange(year, month)[1])

            # Filter applications for the given month
            applications = volunteer.applications.filter(
                applied_at__range=(start_date, end_date)
            ).select_related("event")

            # Calculate hours
            hours = (
                applications.filter(attendance_confirmed=True).aggregate(
                    total_hours=Sum("event__duration")
                )["total_hours"]
                or 0
            )

            # Calculate events completed
            events_completed = applications.filter(attendance_confirmed=True).count()

            # Calculate attendance
            attendance = events_completed

            # Calculate events missed
            events_missed = applications.filter(attendance_confirmed=False).count()

            # Append monthly data
            stats.append(
                {
                    "month": start_date.strftime("%B"),
                    "hours": hours,
                    "events_completed": events_completed,
                    "attendance": attendance,
                    "events_missed": events_missed,
                }
            )

        return Response({"monthly_stats": stats})
