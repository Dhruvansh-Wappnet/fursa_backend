# # views.py
# from __future__ import annotations
# from datetime import datetime
# from datetime import timedelta
# from django.core.exceptions import ObjectDoesNotExist
# from django_filters.rest_framework import DjangoFilterBackend
from __future__ import annotations

from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework import viewsets
from rest_framework.response import Response

from .models import Opportunity
from .models import Workshop
from .serializers import OpportunitySerializer
from .serializers import WorkshopSerializer

# from rest_framework import status
# from rest_framework.exceptions import ValidationError
# from rest_framework.filters import SearchFilter
# from rest_framework.response import Response
# from rest_framework.viewsets import ModelViewSet
# from .constants import EventStatus as es
# # from .models import Application
# from .models import Event
# from .models import Opportunity
# # from .models import VolunteerInstructions
# from .serializers import ApplicationSerializer
# from .serializers import EventSerializer
# from .serializers import OpportunitySerializer
# from .serializers import VolunteerInstructionsSerializer
# from apps.base.paginator import CustomPageNumberPagination
# from apps.event.filters import OpportunityFilter
# class EventViewSet(ModelViewSet):
#     queryset = Event.objects.all()
#     serializer_class = EventSerializer
#     pagination_class = CustomPageNumberPagination
#     # Define the query parameters for Swagger documentation on the list method
#     @swagger_auto_schema(
#         manual_parameters=[
#             openapi.Parameter(
#                 "start_date",
#                 openapi.IN_QUERY,
#                 description="Start date filter",
#                 type=openapi.TYPE_STRING,
#                 format=openapi.FORMAT_DATETIME,
#             ),
#             openapi.Parameter(
#                 "end_date",
#                 openapi.IN_QUERY,
#                 description="End date filter",
#                 type=openapi.TYPE_STRING,
#                 format=openapi.FORMAT_DATETIME,
#             ),
#         ]
#     )
#     def list(self, request, *args, **kwargs):
#         # Call the parent class's list method to get the queryset
#         return super().list(request, *args, **kwargs)
#     def get_queryset(self):
#         queryset = super().get_queryset()
#         # Handle date filters (start_date, end_date)
#         start_date = self.request.query_params.get("start_date", None)
#         end_date = self.request.query_params.get("end_date", None)
#         if start_date:
#             try:
#                 start_date = datetime.strptime(start_date, "%Y-%m-%d")
#                 queryset = queryset.filter(start_datetime__date__gte=start_date)
#             except ValueError:
#                 raise ValidationError("Invalid start_date format. Use YYYY-MM-DD.")
#         if end_date:
#             try:
#                 end_date = datetime.strptime(end_date, "%Y-%m-%d")
#                 queryset = queryset.filter(end_datetime__date__lte=end_date)
#             except ValueError:
#                 raise ValidationError("Invalid end_date format. Use YYYY-MM-DD.")
#         return queryset
#     def perform_create(self, serializer):
#         # Optionally, you can set the `created_by` field to the logged-in user
#         serializer.save(created_by=self.request.user)
# class OpportunityViewSet(ModelViewSet):
#     queryset = (
#         Opportunity.objects.all()
#         .select_related("event", "organizer")
#         .order_by("-created_at")
#     )
#     serializer_class = OpportunitySerializer
#     pagination_class = CustomPageNumberPagination
#     filterset_class = OpportunityFilter
#     filter_backends = [SearchFilter, DjangoFilterBackend]
#     search_fields = ["event__title", "organizer__name"]
#     pagination_class = CustomPageNumberPagination
#     @swagger_auto_schema(
#         manual_parameters=[
#             openapi.Parameter(
#                 "expertise",
#                 openapi.IN_QUERY,
#                 description=(
#                     "Filter opportunities matching volunteer skills "
#                     "(set 'true' to enable)."
#                 ),
#                 type=openapi.TYPE_BOOLEAN,
#             ),
#             openapi.Parameter(
#                 "matching_interest",
#                 openapi.IN_QUERY,
#                 description=(
#                     "Filter opportunities matching volunteer interests "
#                     "(set 'true' to enable)."
#                 ),
#                 type=openapi.TYPE_BOOLEAN,
#             ),
#             openapi.Parameter(
#                 "event_status",
#                 openapi.IN_QUERY,
#                 description="Filter opportunities by event status.",
#                 type=openapi.TYPE_STRING,
#                 enum=es.values,
#             ),
#             openapi.Parameter(
#                 "location",
#                 openapi.IN_QUERY,
#                 description="Filter opportunities by location.",
#                 type=openapi.TYPE_STRING,
#             ),
#             openapi.Parameter(
#                 "cause",
#                 openapi.IN_QUERY,
#                 description="Filter opportunities by cause (text field).",
#                 type=openapi.TYPE_STRING,
#             ),
#             openapi.Parameter(
#                 "tags",
#                 openapi.IN_QUERY,
#                 description="Filter opportunities by tag name.",
#                 type=openapi.TYPE_STRING,
#             ),
#             openapi.Parameter(
#                 "min_volunteering_time",
#                 openapi.IN_QUERY,
#                 description="Filter opportunities by minimum volunteering time (hours).",
#                 type=openapi.TYPE_INTEGER,
#             ),
#             openapi.Parameter(
#                 "max_volunteering_time",
#                 openapi.IN_QUERY,
#                 description="Filter opportunities by maximum volunteering time (hours).",
#                 type=openapi.TYPE_INTEGER,
#             ),
#         ],
#         operation_description=(
#             "List opportunities, with optional filters for 'view' and 'event_status'."
#         ),
#     )
#     def list(self, request, *args, **kwargs):
#         """
#         Volunteers can browse opportunities based on their
#         skills, interests, and event date range.
#         """
#         queryset = self.filter_queryset(self.get_queryset())
#         # Filter by location
#         location = request.query_params.get("location", None)
#         if location:
#             queryset = queryset.filter(event__location__icontains=location)
#         # Handle event status filtering
#         event_status = request.query_params.get("event_status", None)
#         if event_status:
#             if event_status not in es.values:
#                 raise ValidationError(
#                     f"Invalid event status. Choose from {', '.join(es.values)}."
#                 )
#             queryset = queryset.filter(event__event_status=event_status)
#         # Filter by volunteer skills and interests
#         try:
#             volunteer_profile = request.user.volunteer_profile
#         except ObjectDoesNotExist:
#             return Response(
#                 {"detail": "Volunteer profile not found"},
#                 status=status.HTTP_400_BAD_REQUEST,
#             )
#         expertise = request.query_params.get("expertise", None)
#         if expertise == "true":
#             volunteer_skills = volunteer_profile.skills.all()
#             if volunteer_skills:
#                 queryset = queryset.filter(skills_required__in=volunteer_skills)
#         matching_interest = request.query_params.get("matching_interest", None)
#         if matching_interest == "true":
#             volunteer_interests = volunteer_profile.interests.all()
#             if volunteer_interests:
#                 queryset = queryset.filter(interests_required__in=volunteer_interests)
#         # Filter by causes (text field in Opportunity)
#         cause = request.query_params.get("cause", None)
#         if cause:
#             queryset = queryset.filter(causes__icontains=cause)
#         # Filter by tags (tags related to Event)
#         tags = request.query_params.get("tags", None)
#         if tags:
#             queryset = queryset.filter(opportunity_tags__name__icontains=tags)
#         # Filter by volunteering time (min_volunteering_time, max_volunteering_time)
#         min_volunteering_time = request.query_params.get("min_volunteering_time", None)
#         max_volunteering_time = request.query_params.get("max_volunteering_time", None)
#         if min_volunteering_time:
#             try:
#                 min_volunteering_time = int(min_volunteering_time)  # hours
#                 min_duration = timedelta(hours=min_volunteering_time)
#                 queryset = queryset.filter(volunteering_time__gte=min_duration)
#             except ValueError:
#                 raise ValidationError(
#                     "Invalid min_volunteering_time format. Use an integer for hours."
#                 )
#         if max_volunteering_time:
#             try:
#                 max_volunteering_time = int(max_volunteering_time)  # hours
#                 max_duration = timedelta(hours=max_volunteering_time)
#                 queryset = queryset.filter(volunteering_time__lte=max_duration)
#             except ValueError:
#                 raise ValidationError(
#                     "Invalid max_volunteering_time format. Use an integer for hours."
#                 )
#         # Handle date filters (start_date, end_date)
#         start_date = request.query_params.get("start_date", None)
#         end_date = request.query_params.get("end_date", None)
#         if start_date:
#             try:
#                 start_date = datetime.strptime(start_date, "%Y-%m-%d")
#                 queryset = queryset.filter(event__start_datetime__date__gte=start_date)
#             except ValueError:
#                 raise ValidationError("Invalid start_date format. Use YYYY-MM-DD.")
#         if end_date:
#             try:
#                 end_date = datetime.strptime(end_date, "%Y-%m-%d")
#                 queryset = queryset.filter(event__end_datetime__date__lte=end_date)
#             except ValueError:
#                 raise ValidationError("Invalid end_date format. Use YYYY-MM-DD.")
#         # Apply pagination to the queryset
#         page = self.paginate_queryset(queryset)
#         if page is not None:
#             serializer = self.get_serializer(page, many=True)
#             return self.get_paginated_response(serializer.data)
#         # If no pagination, return the serialized data directly
#         serializer = self.get_serializer(queryset, many=True)
#         return Response(serializer.data)
# # class ApplicationViewSet(ModelViewSet):
# #     queryset = Application.objects.all()
# #     serializer_class = ApplicationSerializer
# #     def create(self, request, *args, **kwargs):
# #         """
# #         Allows a volunteer to apply for an opportunity.
# #         """
# #         # Ensure that the volunteer hasn't already applied for the same event
# #         volunteer = request.user.volunteer_profile
# #         event = request.data.get("event")
# #         if Application.objects.filter(volunteer=volunteer, event=event).exists():
# #             return Response(
# #                 {"detail": "You have already applied for this event."}, status=400
# #             )
# #         return super().create(request, *args, **kwargs)
# #     def update(self, request, *args, **kwargs):
# #         """
# #         Updates the application status, such as confirming or canceling attendance.
# #         """
# #         application = self.get_object()
# #         application.attendance_confirmed = request.data.get(
# #             "attendance_confirmed", application.attendance_confirmed
# #         )
# #         application.save()
# #         return super().update(request, *args, **kwargs)
# # class ApplicationViewSet(ModelViewSet):
# #     """
# #     A simple viewset for viewing and editing applications.
# #     """
# #     queryset = Application.objects.all()
# #     serializer_class = ApplicationSerializer
# #     def perform_create(self, serializer):
# #         """
# #         Custom save method for creating application and handling validation.
# #         """
# #         application = serializer.save()
# #         # Check if the event is full and update the event status
# #         application.event.update_status_if_full()
# # class VolunteerInstructionsViewSet(ModelViewSet):
# #     queryset = VolunteerInstructions.objects.all()
# #     serializer_class = VolunteerInstructionsSerializer
# views.py


class OpportunityViewSet(viewsets.ModelViewSet):
    """
    A viewset for viewing and editing Opportunity instances.
    Filters based on `is_published` query parameter.
    """

    serializer_class = OpportunitySerializer

    @swagger_auto_schema(
        operation_description=(
            "Retrieve a list of opportunities, "
            "optionally filtered by the `is_published` query parameter."
        ),
        manual_parameters=[
            openapi.Parameter(
                "is_published",
                openapi.IN_QUERY,
                description="Filter opportunities by their publication status (True/False).",
                type=openapi.TYPE_BOOLEAN,
                enum=[True, False],
            )
        ],
    )
    def list(self, request, *args, **kwargs):
        """
        Override the list method to filter opportunities
        based on `is_published` query parameter.
        If the parameter is not provided, all opportunities are returned.
        """
        is_published = request.query_params.get("is_published", None)

        if is_published is not None:
            # Convert 'is_published' to a boolean value (True or False)
            is_published = is_published.lower() == "true"
            queryset = Opportunity.objects.filter(is_published=is_published)
        else:
            # If no 'is_published' filter is provided, return all opportunities
            queryset = Opportunity.objects.all()

        # Apply the serializer to the queryset and return the response
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)


class WorkshopViewSet(viewsets.ModelViewSet):
    queryset = Workshop.objects.all()
    serializer_class = WorkshopSerializer

    def perform_create(self, serializer):
        # The `create` method of the serializer will handle the creation of the workshop
        # along with its instructors
        serializer.save()
