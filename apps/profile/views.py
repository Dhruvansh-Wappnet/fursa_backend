from __future__ import annotations

from datetime import datetime

from django.db.models import Count
from django.db.models import Q
from django.db.models import Sum
from django.db.models.functions import ExtractMonth
from django.db.models.functions import ExtractYear
from django.db.models.functions import TruncYear
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.utils.timezone import now
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework import serializers
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.viewsets import ModelViewSet

from .models import Volunteer
from .models import VolunteerRegistration
from .models import VolunteerYearlyHour
from .serializers import FeedbackSerializer
from .serializers import RegistrationCheckSerializer
from .serializers import VolunteerSerializer
from apps.base.paginator import CustomPageNumberPagination
from apps.collaboration.models import Role
from apps.event.constants import EventStatus as es
from apps.event.constants import EventType
from apps.event.models import Opportunity
from apps.event.models import Workshop
from apps.event.serializers import OpportunitySerializer
from apps.event.serializers import WorkshopSerializer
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
    pagination_class = CustomPageNumberPagination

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
            if opportunity.event_status != es.UPCOMING:
                raise serializers.ValidationError(
                    "This opportunity is not open for registration."
                )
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
            if workshop.event_status != es.UPCOMING:
                raise serializers.ValidationError(
                    "This workshop is not open for registration."
                )
            # Check if the volunteer is the creator of the workshop
            if workshop.organizer == volunteer:
                raise serializers.ValidationError("You cannot register for your own workshop.")

            if workshop.max_attendees <= workshop.volunteer_registrations.count():
                raise serializers.ValidationError(
                    "This workshop has reached its attendee limit."
                )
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


# def validate_date_format(date_str):
#     """
#     Validates if the provided date string matches the format YYYY-MM-DD.
#     Raises a ValidationError if the format is invalid.
#     """
#     try:
#         # Try to parse the date with the expected format
#         datetime.strptime(date_str, "%Y-%m-%d")
#     except ValueError:
#         raise ValidationError(
#             f"Invalid date format: {date_str}. Expected format is YYYY-MM-DD."
#         )


class VolunteerStatsViewSet(APIView):
    """
    API View for displaying volunteer statistics.
    """

    @swagger_auto_schema(
        manual_parameters=[
            openapi.Parameter(
                "start_date",
                openapi.IN_QUERY,
                description=(
                    "The start date of the range to filter by (optional, format: YYYY-MM-DD)"
                ),
                type=openapi.TYPE_STRING,
            ),
            openapi.Parameter(
                "end_date",
                openapi.IN_QUERY,
                description=(
                    "The end date of the range to filter by (optional, format: YYYY-MM-DD)"
                ),
                type=openapi.TYPE_STRING,
            ),
        ],
        responses={200: openapi.Response("Total volunteer hours by date range")},
    )
    def get(self, request):
        # Retrieve optional start_date and end_date from query parameters
        start_date = request.query_params.get("start_date")
        end_date = request.query_params.get("end_date")

        # Convert the start and end dates to datetime if provided
        if start_date:
            # validate_date_format(start_date)
            start_date = parse_date(start_date)
        if end_date:
            # validate_date_format(end_date)
            end_date = parse_date(end_date)

        registration_filter = Q()
        if start_date:
            registration_filter &= Q(volunteer_registrations__created_at__date__gte=start_date)
        if end_date:
            registration_filter &= Q(volunteer_registrations__created_at__date__lte=end_date)

        # Total number of volunteers registered in any event
        # (count of volunteers who have registrations)
        total_volunteers = (
            Volunteer.objects.annotate(
                total_registrations=Count(
                    "volunteer_registrations", filter=registration_filter
                )
            )
            .filter(total_registrations__gt=0)
            .count()
        )

        # Total number of opportunities with date filtering
        # if start_date and end_date are provided
        opportunity_filter = {}
        if start_date:
            opportunity_filter["start_datetime__date__gte"] = start_date
        if end_date:
            opportunity_filter["end_datetime__date__lte"] = end_date

        total_opportunities = Opportunity.objects.filter(**opportunity_filter).count()

        # Total number of workshops with date filtering
        # if start_date and end_date are provided
        workshop_filter = {}
        if start_date:
            workshop_filter["start_datetime__date__gte"] = start_date
        if end_date:
            workshop_filter["end_datetime__date__lte"] = end_date

        total_workshops = Workshop.objects.filter(**workshop_filter).count()

        # Total number of volunteering hours across all volunteers
        # total_volunteer_hours = (
        #     Volunteer.objects.aggregate(Sum("total_volunteer_hours"))[
        #         "total_volunteer_hours__sum"
        #     ]
        #     or 0
        # )

        # Total number of volunteering hours from yearly records
        # with date filtering if start_date and end_date are provided
        yearly_filter = {}
        if start_date:
            yearly_filter["year__date__gte"] = start_date
        if end_date:
            yearly_filter["year__date__lte"] = end_date

        total_yearly_volunteer_hours = (
            VolunteerYearlyHour.objects.filter(**yearly_filter).aggregate(Sum("hours_worked"))[
                "hours_worked__sum"
            ]
            or 0
        )

        # # Combining both total volunteer hours
        # combined_total_volunteer_hours = (
        #     total_volunteer_hours + total_yearly_volunteer_hours
        # )

        # Returning the aggregated statistics in the response
        return Response(
            {
                "total_volunteers": total_volunteers,
                "total_opportunities": total_opportunities,
                "total_workshops": total_workshops,
                "total_volunteer_hours": total_yearly_volunteer_hours,
            }
        )


class TotalVolunteerHoursByDateRangeAPIView(APIView):
    @swagger_auto_schema(
        manual_parameters=[
            openapi.Parameter(
                "year",
                openapi.IN_QUERY,
                description="The year to filter by (optional, format: YYYY)",
                type=openapi.TYPE_STRING,
            ),
            openapi.Parameter(
                "month",
                openapi.IN_QUERY,
                description="The month to filter by (optional, format: MM)",
                type=openapi.TYPE_STRING,
            ),
            openapi.Parameter(
                "start_date",
                openapi.IN_QUERY,
                description=(
                    "The start date of the range to filter by (optional, format: YYYY-MM-DD)"
                ),
                type=openapi.TYPE_STRING,
            ),
            openapi.Parameter(
                "end_date",
                openapi.IN_QUERY,
                description=(
                    "The end date of the range to filter by (optional, format: YYYY-MM-DD)"
                ),
                type=openapi.TYPE_STRING,
            ),
        ],
        responses={200: openapi.Response("Total volunteer hours by date range")},
    )
    def get(self, request, *args, **kwargs):
        year = request.query_params.get("year")
        month = request.query_params.get("month")
        start_date = request.query_params.get("start_date")
        end_date = request.query_params.get("end_date")

        try:
            # Base queryset
            queryset = VolunteerYearlyHour.objects.all()

            # Filter by year
            if year:
                try:
                    year_start = datetime.strptime(year, "%Y").replace(month=1, day=1)
                    year_end = year_start.replace(month=12, day=31)
                    queryset = queryset.filter(year__range=(year_start, year_end))
                except ValueError:
                    return Response(
                        {"error": "Invalid year format. Use YYYY."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

            # Filter by month
            if month:
                try:
                    month = int(month)
                    if 1 <= month <= 12:
                        queryset = queryset.filter(year__month=month)
                    else:
                        raise ValueError
                except ValueError:
                    return Response(
                        {"error": "Invalid month format. Use MM (01-12)."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

            # Filter by date range
            if start_date or end_date:
                try:
                    # If both start_date and end_date are provided
                    if start_date and end_date:
                        start_date = datetime.strptime(start_date, "%Y-%m-%d").date()
                        end_date = datetime.strptime(end_date, "%Y-%m-%d").date()
                        queryset = queryset.filter(year__date__range=(start_date, end_date))

                    # If only start_date is provided
                    elif start_date:
                        start_date = datetime.strptime(start_date, "%Y-%m-%d").date()
                        print("start_date: ", start_date)
                        queryset = queryset.filter(year__date__gte=start_date)
                        print("queryset: ", queryset)

                    # If only end_date is provided
                    elif end_date:
                        end_date = datetime.strptime(end_date, "%Y-%m-%d").date()
                        queryset = queryset.filter(year__date__lte=end_date)

                except ValueError:
                    return Response(
                        {"error": "Invalid date format. Use YYYY-MM-DD."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

            # Annotate total hours
            total_hours_by_date = (
                queryset.annotate(
                    year_part=ExtractYear("year"), month_part=ExtractMonth("year")
                )
                .values("year_part", "month_part")
                .annotate(total_hours=Sum("hours_worked"))
                .order_by("-year_part", "-month_part")
            )

            if not total_hours_by_date:
                return Response(
                    {"error": "No volunteer hours found."},
                    status=status.HTTP_404_NOT_FOUND,
                )

            # Calculate total hours across all records
            total_hours_all = sum(entry["total_hours"] for entry in total_hours_by_date)

            # Prepare response data
            response_data = {
                "total_volunteer_hours_all": total_hours_all,
                "hours_by_date": [
                    {
                        "year": entry["year_part"],
                        "month": entry["month_part"],
                        "total_hours": entry["total_hours"],
                    }
                    for entry in total_hours_by_date
                ],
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
                description="The year to filter by (optional, defaults to the current year)",
                type=openapi.TYPE_INTEGER,
            ),
            openapi.Parameter(
                "month",
                openapi.IN_QUERY,
                description=(
                    "The month to filter by (optional, requires year to be specified)"
                ),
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
    )
    def get(self, request, *args, **kwargs):
        year = request.query_params.get("year", None)
        month = request.query_params.get("month", None)
        start_date = request.query_params.get("start_date", None)
        end_date = request.query_params.get("end_date", None)

        # If no year is provided, use the current year
        if not year:
            year = now().year
        else:
            # Ensure that the year is an integer
            try:
                year = int(year)
            except ValueError:
                return Response(
                    {"error": "Invalid year format. Use YYYY."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        try:
            volunteer_hours = VolunteerYearlyHour.objects.all()

            # Apply date range filter if start_date and end_date are provided
            if start_date and end_date:
                try:
                    start_date_parsed = parse_date(start_date)
                    end_date_parsed = parse_date(end_date)

                    if not start_date_parsed or not end_date_parsed:
                        raise ValueError
                    volunteer_hours = volunteer_hours.filter(
                        year__date__range=(start_date_parsed, end_date_parsed)
                    )
                except ValueError:
                    return Response(
                        {
                            "error": "Invalid date format. "
                            "Use YYYY-MM-DD for start_date and end_date."
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )

            # If no date range is provided, filter by year
            if not start_date and not end_date:
                volunteer_hours = volunteer_hours.annotate(year_only=TruncYear("year")).filter(
                    year_only__year=int(year)
                )

            # Filter by month if provided
            if month:
                volunteer_hours = volunteer_hours.filter(year__month=int(month))

            # Paginate the results
            paginator = self.pagination_class()
            paginated_result = paginator.paginate_queryset(
                volunteer_hours.order_by("-hours_worked"), request
            )

            # Serialize the data using the existing VolunteerSerializer
            volunteer_ids = [item.volunteer_id for item in paginated_result]
            volunteers = Volunteer.objects.filter(id__in=volunteer_ids)
            volunteer_serializer = VolunteerSerializer(volunteers, many=True)

            # Combine the volunteer details with
            # their total volunteer hours for the filtered range
            result = []
            for volunteer, hours in zip(volunteer_serializer.data, paginated_result):
                # Sum the total hours worked by this volunteer during the filtered time
                total_hours = (
                    volunteer_hours.filter(volunteer_id=volunteer["id"]).aggregate(
                        total_hours=Sum("hours_worked")
                    )["total_hours"]
                    or 0
                )

                volunteer["volunteer_hours_year"] = total_hours
                volunteer["date"] = hours.year.strftime("%Y-%m-%d")
                result.append(volunteer)

            # Return paginated response
            return paginator.get_paginated_response(result)

        except Exception as e:
            return Response(
                {"error": str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


class MarkAttendanceAPIView(APIView):
    """
    API view to mark attendance for a volunteer based on QR code scan data and event.
    """

    @swagger_auto_schema(
        operation_description="Mark the attendance of a volunteer for a specific event",
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "qr_data": openapi.Schema(
                    type=openapi.TYPE_STRING,
                    description="QR code data with volunteer UUID",
                    default="sample-qr-code-data:12345-UUID-sample",
                ),
                "event_type": openapi.Schema(
                    type=openapi.TYPE_STRING,
                    description="Type of the event ('opportunity' or 'workshop')",
                ),
                "event_id": openapi.Schema(
                    type=openapi.TYPE_INTEGER,
                    description="ID of the event the volunteer is attending",
                ),
            },
        ),
        responses={
            200: VolunteerRegistrationSerializer,
            400: openapi.Response("Invalid or missing data"),
            404: openapi.Response("Volunteer or Registration not found"),
            500: openapi.Response("Internal Server Error"),
        },
    )
    def post(self, request, *args, **kwargs):
        # Extract data from the request body
        qr_data = request.data.get("qr_data")  # QR code data containing volunteer UUID
        event_type = request.data.get(
            "event_type"
        )  # Type of event ('opportunity' or 'workshop')
        event_id = request.data.get("event_id")  # ID of the event the volunteer is attending

        if not qr_data or not event_type or not event_id:
            return Response(
                {"detail": "Missing required fields."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            # Extract volunteer UUID from QR code data
            volunteer_uuid = qr_data.split(":")[
                1
            ]  # Assuming the format is something like 'qr_code_data:uuid'

            # Try to get the volunteer, handle case if not found
            volunteer = Volunteer.objects.get(volunteer_uuid=volunteer_uuid)

            # Find the registration for the volunteer and the event
            registration = None
            if event_type == EventType.OPPORTUNITY:
                registration = VolunteerRegistration.objects.get(
                    volunteer=volunteer, opportunity_id=event_id
                )
            elif event_type == EventType.WORKSHOP:
                registration = VolunteerRegistration.objects.get(
                    volunteer=volunteer, workshop_id=event_id
                )
            else:
                return Response(
                    {"detail": "Invalid event type."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            # Check if the volunteer is already marked as attended
            if registration.attendance:
                return Response(
                    {"detail": "Attendance already marked."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            # Mark attendance
            registration.attendance = True
            registration.attendance_time = timezone.now()
            registration.save()

            # Serialize and return registration data
            serializer = VolunteerRegistrationSerializer(registration)
            return Response(serializer.data, status=status.HTTP_200_OK)

        except Volunteer.DoesNotExist:
            # Volunteer not found, return a 404 response
            return Response(
                {"detail": "Volunteer not found."}, status=status.HTTP_404_NOT_FOUND
            )

        except VolunteerRegistration.DoesNotExist:
            # Volunteer registration for the event not found, return a 404 response
            return Response(
                {"detail": "Registration not found for this event."},
                status=status.HTTP_404_NOT_FOUND,
            )

        except Exception as e:
            # Handle any other exceptions
            return Response({"detail": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class FeedbackAPIView(APIView):
    @swagger_auto_schema(
        operation_description="Add feedback for a volunteer",
        request_body=FeedbackSerializer,
        responses={
            201: openapi.Response("Feedback added successfully"),
            400: openapi.Response("Invalid or missing data"),
        },
    )
    def post(self, request, *args, **kwargs):
        # Check if the user has a volunteer_profile
        try:
            volunteer_id = request.user.volunteer_profile.id
        except AttributeError:
            raise serializers.ValidationError(
                "The logged-in user does not have a volunteer profile."
            )
        data = request.data.copy()
        data["volunteer_id"] = volunteer_id

        serializer = FeedbackSerializer(data=data, context={"request": request})
        if serializer.is_valid():
            serializer.save()
            return Response(
                {"message": "Feedback added successfully."},
                status=status.HTTP_201_CREATED,
            )
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class RegistrationCheckAPIView(APIView):
    @swagger_auto_schema(
        request_body=RegistrationCheckSerializer,
        responses={
            200: openapi.Response("Registration check result"),
            400: openapi.Response("Invalid or missing data"),
        },
    )
    def post(self, request, *args, **kwargs):
        serializer = RegistrationCheckSerializer(
            data=request.data, context={"request": request}
        )
        if serializer.is_valid():
            return Response({"registered": True}, status=status.HTTP_200_OK)
        return Response(
            {"registered": False, "errors": serializer.errors},
            status=status.HTTP_400_BAD_REQUEST,
        )


class GenerateQRCodeAPIView(APIView):
    """
    This API checks if a volunteer already has a QR code, and if not,
    generates a new QR code and saves it. It uses the authenticated user to find the volunteer.
    """

    def get(self, request, *args, **kwargs):
        try:
            # Get the authenticated user
            user = request.user

            # Find the volunteer profile associated with the user
            volunteer = Volunteer.objects.get(user=user)

            # Check if the QR code already exists
            if volunteer.qr_code:
                return Response(
                    {"message": "QR code already exists."}, status=status.HTTP_200_OK
                )

            # If QR code does not exist, generate and save it
            volunteer.generate_qr_code()
            volunteer.save()

            return Response(
                {"message": "QR code generated and saved."},
                status=status.HTTP_201_CREATED,
            )

        except Volunteer.DoesNotExist:
            return Response(
                {"error": "Volunteer profile not found for the user."},
                status=status.HTTP_404_NOT_FOUND,
            )


class VolunteerEventsAPIView(APIView):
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
                description="Search by opportunity/workshop title",
                type=openapi.TYPE_STRING,
            ),
        ]
    )
    def get(self, request):
        try:
            volunteer = Volunteer.objects.get(id=request.user.volunteer_profile.id)
        except Volunteer.DoesNotExist:
            raise NotFound("Volunteer not found.")

        # Date filter parameters
        start_date = request.query_params.get("start_date")
        end_date = request.query_params.get("end_date")

        # Get search filter if present
        search = request.query_params.get("search", None)

        # Base query for workshops and opportunities
        opportunities = Opportunity.objects.filter(
            Q(volunteer_registrations__volunteer=volunteer)
        ).distinct()

        workshops = Workshop.objects.filter(
            Q(volunteer_registrations__volunteer=volunteer) | Q(organizer=volunteer)
        ).distinct()

        # Apply date filters if provided
        if start_date:
            try:
                start_datetime = datetime.strptime(start_date, "%Y-%m-%d")
                opportunities = opportunities.filter(start_datetime__date__gte=start_datetime)
                workshops = workshops.filter(start_datetime__date__gte=start_datetime)
            except ValueError:
                return Response(
                    {"error": "Invalid start_date format. Expected format: YYYY-MM-DD"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        if end_date:
            try:
                end_datetime = datetime.strptime(end_date, "%Y-%m-%d")
                opportunities = opportunities.filter(end_datetime__date__lte=end_datetime)
                workshops = workshops.filter(end_datetime__date__lte=end_datetime)
            except ValueError:
                return Response(
                    {"error": "Invalid start_date format. Expected format: YYYY-MM-DD"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        # Apply search filter if present
        if search:
            opportunities = opportunities.filter(title__icontains=search)
            workshops = workshops.filter(title__icontains=search)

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
                }
            )

        for workshop in workshop_data:
            combined_events.append(
                {
                    "type": "workshop",
                    "data": workshop,
                    "start_datetime": workshop["start_datetime"],
                    "end_datetime": workshop["end_datetime"],
                }
            )

        # Sort combined events by start_datetime
        combined_events.sort(key=lambda x: x["start_datetime"])

        # Initialize paginator
        paginator = self.pagination_class()
        page = paginator.paginate_queryset(combined_events, request)

        if page is not None:
            # Split the paginated data back into opportunities and workshops
            paginated_opportunities = []
            paginated_workshops = []

            for event in page:
                if event["type"] == "opportunity":
                    paginated_opportunities.append(event["data"])
                else:
                    paginated_workshops.append(event["data"])

            return paginator.get_paginated_response(
                {
                    "opportunities": paginated_opportunities,
                    "workshops": paginated_workshops,
                }
            )

        return Response({"opportunities": [], "workshops": []})
