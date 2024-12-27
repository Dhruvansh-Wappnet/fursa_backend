from __future__ import annotations

from calendar import monthrange
from datetime import datetime

from django.db.models import Sum
from django.shortcuts import get_object_or_404
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters
from rest_framework import filters as drf_filters
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.viewsets import ModelViewSet

from .models import Achievement
from .models import Interest
from .models import Skill
from .models import Volunteer
from .serializers import AchievementSerializer
from .serializers import InterestSerializer
from .serializers import SkillSerializer
from .serializers import VolunteerSerializer
from apps.base.paginator import CustomPageNumberPagination
from apps.profile.filters import AchievementFilter


class AchievementViewSet(ModelViewSet):
    queryset = Achievement.objects.all()
    serializer_class = AchievementSerializer
    pagination_class = CustomPageNumberPagination
    filter_backends = [drf_filters.SearchFilter, DjangoFilterBackend]
    search_fields = ["title", "achieved_date"]
    filterset_class = AchievementFilter


class SkillViewSet(ModelViewSet):
    queryset = Skill.objects.all()
    serializer_class = SkillSerializer
    pagination_class = CustomPageNumberPagination
    filter_backends = [filters.SearchFilter]
    search_fields = ["name"]


class InterestViewSet(ModelViewSet):
    queryset = Interest.objects.all()
    serializer_class = InterestSerializer
    pagination_class = CustomPageNumberPagination
    filter_backends = [filters.SearchFilter]
    search_fields = ["name"]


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
