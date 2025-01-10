from __future__ import annotations

from datetime import datetime
from datetime import timedelta

from django.core.exceptions import ObjectDoesNotExist
from django_filters.rest_framework import DjangoFilterBackend
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework import status
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound
from rest_framework.exceptions import ValidationError
from rest_framework.filters import SearchFilter
from rest_framework.parsers import FormParser
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from .constants import EventStatus as es
from .constants import EventType as et
from .models import Opportunity
from .models import Workshop
from .models import WorkshopImage
from .models import WorkshopInstructor
from .serializers import OpportunitySerializer
from .serializers import WorkshopImageSerializer
from .serializers import WorkshopInstructorSerializer
from .serializers import WorkshopSerializer
from apps.base.paginator import CustomPageNumberPagination
from apps.event.filters import OpportunityFilter
from apps.event.filters import WorkshopFilter


class OpportunityViewSet(viewsets.ModelViewSet):
    """
    A viewset for viewing and editing Opportunity instances.
    Filters based on `is_published` query parameter.
    """

    queryset = Opportunity.objects.all().select_related("organizer").order_by("-created_at")
    serializer_class = OpportunitySerializer
    pagination_class = CustomPageNumberPagination
    filterset_class = OpportunityFilter
    filter_backends = [SearchFilter, DjangoFilterBackend]
    search_fields = ["title", "organizer__name"]
    pagination_class = CustomPageNumberPagination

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
            ),
            openapi.Parameter(
                "expertise",
                openapi.IN_QUERY,
                description=(
                    "Filter opportunities matching volunteer skills " "(set 'true' to enable)."
                ),
                type=openapi.TYPE_BOOLEAN,
            ),
            openapi.Parameter(
                "matching_interest",
                openapi.IN_QUERY,
                description=(
                    "Filter opportunities matching volunteer interests "
                    "(set 'true' to enable)."
                ),
                type=openapi.TYPE_BOOLEAN,
            ),
            openapi.Parameter(
                "event_status",
                openapi.IN_QUERY,
                description="Filter opportunities by event status.",
                type=openapi.TYPE_STRING,
                enum=es.values,
            ),
            openapi.Parameter(
                "location",
                openapi.IN_QUERY,
                description="Filter opportunities by location.",
                type=openapi.TYPE_STRING,
            ),
            openapi.Parameter(
                "cause",
                openapi.IN_QUERY,
                description="Filter opportunities by cause (text field).",
                type=openapi.TYPE_STRING,
            ),
            openapi.Parameter(
                "tags",
                openapi.IN_QUERY,
                description="Filter opportunities by tag name.",
                type=openapi.TYPE_STRING,
            ),
            openapi.Parameter(
                "min_volunteering_time",
                openapi.IN_QUERY,
                description="Filter opportunities by minimum volunteering time (hours).",
                type=openapi.TYPE_INTEGER,
            ),
            openapi.Parameter(
                "max_volunteering_time",
                openapi.IN_QUERY,
                description="Filter opportunities by maximum volunteering time (hours).",
                type=openapi.TYPE_INTEGER,
            ),
        ],
    )
    def list(self, request, *args, **kwargs):
        """
        Volunteers can browse opportunities based on their
        skills, interests, and event date range.
        """
        queryset = self.filter_queryset(self.get_queryset())
        # Filter by location
        location = request.query_params.get("location", None)

        is_published = request.query_params.get("is_published", None)

        if is_published is not None:
            # Convert 'is_published' to a boolean value (True or False)
            is_published = is_published.lower() == "true"
            queryset = queryset.filter(is_published=is_published)

        if location:
            queryset = queryset.filter(location__icontains=location)
        # Handle event status filtering
        event_status = request.query_params.get("event_status", None)
        if event_status:
            if event_status not in es.values:
                raise ValidationError(
                    f"Invalid event status. Choose from {', '.join(es.values)}."
                )
            queryset = queryset.filter(event_status=event_status)
        # Filter by volunteer skills and interests
        try:
            volunteer_profile = request.user.volunteer_profile
        except ObjectDoesNotExist:
            return Response(
                {"detail": "Volunteer profile not found"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Filter by expertise (skills)
        expertise = request.query_params.get("expertise", None)
        if expertise == "true":
            volunteer_skills = volunteer_profile.skill  # Assuming 'skill' is a TextField
            if volunteer_skills:
                # Filtering based on skills_required as a text field in Opportunity
                queryset = queryset.filter(skills_required__icontains=volunteer_skills)

        # Filter by matching interest
        matching_interest = request.query_params.get("matching_interest", None)
        if matching_interest == "true":
            volunteer_interests = (
                volunteer_profile.interest
            )  # Assuming 'interest' is a TextField
            if volunteer_interests:
                # Filtering based on causes_required as a text field in Opportunity
                queryset = queryset.filter(causes__icontains=volunteer_interests)
        # Filter by causes (text field in Opportunity)
        cause = request.query_params.get("cause", None)
        if cause:
            queryset = queryset.filter(causes__icontains=cause)
        # Filter by tags (tags related to Event)
        tags = request.query_params.get("tags", None)
        if tags:
            queryset = queryset.filter(tags__name__icontains=tags)
        # Filter by volunteering time (min_volunteering_time, max_volunteering_time)
        min_volunteering_time = request.query_params.get("min_volunteering_time", None)
        max_volunteering_time = request.query_params.get("max_volunteering_time", None)
        if min_volunteering_time:
            try:
                min_volunteering_time = int(min_volunteering_time)  # hours
                min_duration = timedelta(hours=min_volunteering_time)
                queryset = queryset.filter(volunteering_time__gte=min_duration)
            except ValueError:
                raise ValidationError(
                    "Invalid min_volunteering_time format. Use an integer for hours."
                )
        if max_volunteering_time:
            try:
                max_volunteering_time = int(max_volunteering_time)  # hours
                max_duration = timedelta(hours=max_volunteering_time)
                queryset = queryset.filter(volunteering_time__lte=max_duration)
            except ValueError:
                raise ValidationError(
                    "Invalid max_volunteering_time format. Use an integer for hours."
                )
        # Handle date filters (start_date, end_date)
        start_date = request.query_params.get("start_date", None)
        end_date = request.query_params.get("end_date", None)
        if start_date:
            try:
                start_date = datetime.strptime(start_date, "%Y-%m-%d")
                queryset = queryset.filter(start_datetime__date__gte=start_date)
            except ValueError:
                raise ValidationError("Invalid start_date format. Use YYYY-MM-DD.")
        if end_date:
            try:
                end_date = datetime.strptime(end_date, "%Y-%m-%d")
                queryset = queryset.filter(end_datetime__date__lte=end_date)
            except ValueError:
                raise ValidationError("Invalid end_date format. Use YYYY-MM-DD.")
        # Apply pagination to the queryset
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        # If no pagination, return the serialized data directly
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)


class WorkshopViewSet(viewsets.ModelViewSet):
    queryset = Workshop.objects.all()
    serializer_class = WorkshopSerializer
    filterset_class = WorkshopFilter
    filter_backends = [SearchFilter, DjangoFilterBackend]
    search_fields = [
        "title",
        "organizer__user__first_name",
        "organizer__user__last_name",
    ]
    pagination_class = CustomPageNumberPagination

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
            ),
            openapi.Parameter(
                "event_status",
                openapi.IN_QUERY,
                description="Filter opportunities by event status.",
                type=openapi.TYPE_STRING,
                enum=es.values,
            ),
            openapi.Parameter(
                "location",
                openapi.IN_QUERY,
                description="Filter opportunities by location.",
                type=openapi.TYPE_STRING,
            ),
            openapi.Parameter(
                "tags",
                openapi.IN_QUERY,
                description="Filter opportunities by tag name.",
                type=openapi.TYPE_STRING,
            ),
        ],
    )
    def list(self, request, *args, **kwargs):
        """
        Volunteers can browse opportunities based on their
        skills, interests, and event date range.
        """
        queryset = self.filter_queryset(self.get_queryset())
        # Filter by location
        location = request.query_params.get("location", None)

        is_published = request.query_params.get("is_published", None)

        if is_published is not None:
            # Convert 'is_published' to a boolean value (True or False)
            is_published = is_published.lower() == "true"
            queryset = queryset.filter(is_published=is_published)

        if location:
            queryset = queryset.filter(location__icontains=location)
        # Handle event status filtering
        event_status = request.query_params.get("event_status", None)
        if event_status:
            if event_status not in es.values:
                raise ValidationError(
                    f"Invalid event status. Choose from {', '.join(es.values)}."
                )
            queryset = queryset.filter(event_status=event_status)

        # Filter by tags (tags related to Event)
        tags = request.query_params.get("tags", None)
        if tags:
            queryset = queryset.filter(tags__name__icontains=tags)

        # Handle date filters (start_date, end_date)
        start_date = request.query_params.get("start_date", None)
        end_date = request.query_params.get("end_date", None)
        if start_date:
            try:
                start_date = datetime.strptime(start_date, "%Y-%m-%d")
                queryset = queryset.filter(start_datetime__date__gte=start_date)
            except ValueError:
                raise ValidationError("Invalid start_date format. Use YYYY-MM-DD.")
        if end_date:
            try:
                end_date = datetime.strptime(end_date, "%Y-%m-%d")
                queryset = queryset.filter(end_datetime__date__lte=end_date)
            except ValueError:
                raise ValidationError("Invalid end_date format. Use YYYY-MM-DD.")
        # Apply pagination to the queryset
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        # If no pagination, return the serialized data directly
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)

    def perform_create(self, serializer):
        serializer.save()


class WorkshopInstructorViewSet(viewsets.ModelViewSet):
    queryset = WorkshopInstructor.objects.all()
    serializer_class = WorkshopInstructorSerializer
    parser_classes = (MultiPartParser, FormParser)

    def perform_create(self, serializer):
        serializer.save()


class EventListView(APIView):
    pagination_class = CustomPageNumberPagination

    @swagger_auto_schema(
        operation_description=(
            "Retrieve a list of events, "
            "optionally filtered by the `event_type` query parameter."
        ),
        manual_parameters=[
            openapi.Parameter(
                "event_type",
                openapi.IN_QUERY,
                description="Filter events by type (opportunity or workshop).",
                type=openapi.TYPE_STRING,
                enum=["opportunity", "workshop"],
            ),
        ],
    )
    def get(self, request):
        # Fetch event_type filter if present
        event_type = request.query_params.get("event_type", None)

        # Fetch all opportunities and workshops
        opportunities = Opportunity.objects.filter(is_published=True).distinct()
        workshops = Workshop.objects.filter(is_published=True).distinct()

        # Apply filter for event_type if present
        if event_type == et.OPPORTUNITY:
            workshops = []  # No workshops, only opportunities
        elif event_type == et.WORKSHOP:
            opportunities = []  # No opportunities, only workshops

        # Serialize data
        opportunity_data = OpportunitySerializer(opportunities, many=True).data
        workshop_data = WorkshopSerializer(workshops, many=True).data

        # Combine both types of events into a single list with type identifier
        combined_events = []

        for opportunity in opportunity_data:
            combined_events.append(
                {
                    "type": "opportunity",
                    "data": opportunity,
                    "start_datetime": opportunity["start_datetime"],
                    "end_datetime": opportunity["end_datetime"],
                    "created_at": opportunity[
                        "created_at"
                    ],  # Assuming you want to order by created_at
                }
            )

        for workshop in workshop_data:
            combined_events.append(
                {
                    "type": "workshop",
                    "data": workshop,
                    "start_datetime": workshop["start_datetime"],
                    "end_datetime": workshop["end_datetime"],
                    "created_at": workshop[
                        "created_at"
                    ],  # Assuming you want to order by created_at
                }
            )

        # Sort combined events by start_datetime in descending order
        combined_events.sort(
            key=lambda x: (x["start_datetime"], x["created_at"]), reverse=True
        )

        # Initialize paginator
        paginator = self.pagination_class()
        page = paginator.paginate_queryset(combined_events, request)

        if page is not None:
            return paginator.get_paginated_response(page)

        return Response([])


class WorkshopImageViewSet(viewsets.ModelViewSet):
    serializer_class = WorkshopImageSerializer
    pagination_class = CustomPageNumberPagination

    def get_queryset(self):
        """
        Optionally restricts the returned workshop images to a given workshop
        by filtering against a `workshop` query parameter in the URL.
        """
        workshop_id = self.kwargs.get("workshop_id")
        queryset = WorkshopImage.objects.filter(workshop_id=workshop_id)
        if not queryset.exists():
            raise NotFound("Workshop images not found for this workshop.")
        return queryset

    @action(detail=False, methods=["get"], url_path=r"workshop-images/(?P<workshop_id>\d+)")
    def workshop_images(self, request, workshop_id=None):
        """
        A custom action that retrieves all 'image' fields for a specific workshop,
        excluding None or empty fields. Includes pagination.
        """
        images = (
            WorkshopImage.objects.filter(workshop_id=workshop_id)
            .exclude(image=None)
            .exclude(image="")
        )

        if not images.exists():
            raise NotFound("No images found for this workshop.")

        # Apply pagination
        paginator = self.pagination_class()
        paginated_images = paginator.paginate_queryset(images, request)

        if paginated_images is not None:
            serialized_images = self.get_serializer(paginated_images, many=True)
            return paginator.get_paginated_response(serialized_images.data)

        # Serialize the result
        image_data = images.values("image")
        return Response({"images": image_data}, status=status.HTTP_200_OK)

    @action(detail=False, methods=["get"], url_path=r"workshop-files/(?P<workshop_id>\d+)")
    def workshop_files(self, request, workshop_id=None):
        """
        A custom action that retrieves all 'file' fields for a specific workshop,
        excluding None or empty fields. Includes pagination.
        """
        files = (
            WorkshopImage.objects.filter(workshop_id=workshop_id)
            .exclude(file=None)
            .exclude(file="")
        )

        if not files.exists():
            raise NotFound("No files found for this workshop.")

        # Apply pagination
        paginator = self.pagination_class()
        paginated_files = paginator.paginate_queryset(files, request)

        if paginated_files is not None:
            serialized_files = self.get_serializer(paginated_files, many=True)
            return paginator.get_paginated_response(serialized_files.data)

        # Serialize the result
        file_data = files.values("file")
        return Response({"files": file_data}, status=status.HTTP_200_OK)
