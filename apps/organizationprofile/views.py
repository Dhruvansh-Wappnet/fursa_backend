from __future__ import annotations

from datetime import datetime
from datetime import timezone

from django.core.exceptions import ObjectDoesNotExist
from django.db import models
from django.db.models import Max
from django.db.models import Q  # Add this import
from django.db.models import Value
from django.db.models.functions import Coalesce
from django.db.models.functions import Greatest
from django.forms import ValidationError
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework import generics
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView
from rest_framework.views import exception_handler

from apps.authentication.serializers import UserSerializer
from apps.base.models import MasterChoice
from apps.base.paginator import CustomPagination
from apps.base.response import CustomResponse
from apps.organizationprofile.constants import OrganizationStatusChoices
from apps.organizationprofile.models import OrganizationDocument
from apps.organizationprofile.models import OrganizationProfile
from apps.organizationprofile.serializers import OrganizationDocumentSerializer
from apps.organizationprofile.serializers import OrganizationDocumentsUpdateSerializer
from apps.organizationprofile.serializers import OrganizationProfileListSerializer
from apps.organizationprofile.serializers import OrganizerProfileSerializer
from apps.volunteerprofile.models import VolunteerProfile
from apps.volunteerprofile.serializers import VolunteerProfileSerializer


class OrganizerProfileView(generics.RetrieveUpdateAPIView):
    """
    API to Retrieve and Update Organizer Profile.
    - `GET`: Retrieve profile (Includes existing documents)
    - `PUT/PATCH`: Update profile + Upload new documents
    """

    serializer_class = OrganizerProfileSerializer
    PROFILE_NOT_FOUND_MESSAGE_EN = "Organizer profile not found."
    PROFILE_NOT_FOUND_MESSAGE_AR = "لم يتم العثور على ملف المنظم."

    def get_object(self):
        """Retrieve the authenticated user's organizer profile."""
        try:
            return self.request.user.organizer_profile
        except ObjectDoesNotExist:
            return None

    def handle_profile_not_found(self):
        """Returns a 404 response for missing organizer profile."""
        return CustomResponse(
            message_en=self.PROFILE_NOT_FOUND_MESSAGE_EN,
            message_ar=self.PROFILE_NOT_FOUND_MESSAGE_AR,
            status_code=status.HTTP_404_NOT_FOUND,
        )

    def get(self, request, *args, **kwargs):
        """Retrieve Organizer Profile"""
        instance = self.get_object()
        if not instance:
            return self.handle_profile_not_found()

        serializer = self.get_serializer(instance)
        return CustomResponse(
            data=serializer.data,
            message_en="Organizer profile retrieved successfully.",
            message_ar="تم استرجاع ملف المنظم بنجاح.",
        )

    def put(self, request, *args, **kwargs):
        """Update Organizer Profile (Full Update)"""
        instance = self.get_object()
        if not instance:
            return self.handle_profile_not_found()

        serializer = self.get_serializer(instance, data=request.data, partial=False)
        if serializer.is_valid():
            serializer.save()
            return CustomResponse(
                data=serializer.data,
                message_en="Organizer profile updated successfully.",
                message_ar="تم تحديث ملف المنظم بنجاح.",
            )
        return CustomResponse(
            message_en="Validation error occurred.",
            message_ar="حدث خطأ في التحقق.",
            errors=serializer.errors,
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    def patch(self, request, *args, **kwargs):
        """Update Organizer Profile (Partial Update)"""
        instance = self.get_object()
        if not instance:
            return self.handle_profile_not_found()

        serializer = self.get_serializer(instance, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return CustomResponse(
                data=serializer.data,
                message_en="Organizer profile updated successfully.",
                message_ar="تم تحديث ملف المنظم بنجاح.",
            )
        return CustomResponse(
            message_en="Validation error occurred.",
            message_ar="حدث خطأ في التحقق.",
            errors=serializer.errors,
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    def handle_exception(self, exc):
        """Custom exception handling to return errors in CustomResponse format."""
        response = exception_handler(exc, self.get_exception_handler_context())
        if response is not None:
            return CustomResponse(
                message_en="An error occurred.",
                message_ar="حدث خطأ.",
                errors=response.data,
                status_code=response.status_code,
            )
        return super().handle_exception(exc)


class OrganizationDocumentsView(APIView):
    """
    PUT /organization-profile/documents/

    Accepts multipart/form-data with:
      - existing_ids   (optional, repeated field or comma-separated)
                       IDs of current documents the user wants to KEEP.
      - new_documents  (optional, repeated file field)
                       New files to upload and attach.

    Logic:
      1. Delete every stored document whose ID is NOT in existing_ids.
      2. Upload and attach every file in new_documents.
      3. If both are empty/absent → all documents are removed.
    """

    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(
        operation_description=(
            "Update organization documents. "
            "Pass existing_ids to keep those documents and new_documents to add new files. "
            "Any stored document whose ID is not in existing_ids will be deleted."
        ),
        manual_parameters=[
            openapi.Parameter(
                "existing_ids",
                openapi.IN_FORM,
                description="IDs of documents to keep (repeat the field for multiple values)",
                type=openapi.TYPE_ARRAY,
                items=openapi.Items(type=openapi.TYPE_INTEGER),
                required=False,
                collection_format="multi",
            ),
            openapi.Parameter(
                "new_documents",
                openapi.IN_FORM,
                description="New document files to upload (repeat the field for multiple files)",
                type=openapi.TYPE_FILE,
                required=False,
            ),
        ],
        responses={
            200: OrganizationDocumentSerializer(many=True),
            400: "Bad Request",
            404: "Organizer profile not found",
        },
    )
    def put(self, request, *args, **kwargs):
        try:
            profile = request.user.organizer_profile
        except ObjectDoesNotExist:
            return CustomResponse(
                message_en="Organizer profile not found.",
                message_ar="لم يتم العثور على ملف المنظم.",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        serializer = OrganizationDocumentsUpdateSerializer(
            data=request.data,
            context={"request": request, "profile": profile},
        )
        if not serializer.is_valid():
            return CustomResponse(
                message_en="Validation error occurred.",
                message_ar="حدث خطأ في التحقق.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        documents_data = serializer.save()
        return CustomResponse(
            data=documents_data,
            message_en="Documents updated successfully.",
            message_ar="تم تحديث المستندات بنجاح.",
        )


class AllProfilesListView(generics.ListAPIView):
    permission_classes = [AllowAny]
    pagination_class = CustomPagination

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.pagination_class.page_size = 10

    @swagger_auto_schema(
        operation_description="List all profiles (volunteers, organizations, and volunteer teams) with optional filtering, search, and pagination",
        manual_parameters=[
            openapi.Parameter(
                "search",
                openapi.IN_QUERY,
                description="Global search on names or nickname",
                type=openapi.TYPE_STRING,
            ),
            openapi.Parameter(
                "name",
                openapi.IN_QUERY,
                description="Filter by name",
                type=openapi.TYPE_STRING,
            ),
            openapi.Parameter(
                "nickname",
                openapi.IN_QUERY,
                description="Filter volunteer profiles by nickname",
                type=openapi.TYPE_STRING,
            ),
            openapi.Parameter(
                "user_type",
                openapi.IN_QUERY,
                description="Filter profiles by user type (volunteer, organization, volunteer_team)",
                type=openapi.TYPE_STRING,
            ),
            openapi.Parameter("page", openapi.IN_QUERY, type=openapi.TYPE_INTEGER),
            openapi.Parameter("volunteer_page", openapi.IN_QUERY, type=openapi.TYPE_INTEGER),
            openapi.Parameter(
                "organization_page", openapi.IN_QUERY, type=openapi.TYPE_INTEGER
            ),
            openapi.Parameter(
                "volunteer_team_page", openapi.IN_QUERY, type=openapi.TYPE_INTEGER
            ),
            openapi.Parameter("limit", openapi.IN_QUERY, type=openapi.TYPE_INTEGER),
        ],
    )
    def get(self, request, *args, **kwargs):
        try:
            search_term = request.query_params.get("search")
            name_filter = request.query_params.get("name")
            nickname_filter = request.query_params.get("nickname")
            user_type_filter = request.query_params.get("user_type")

            paginator = self.pagination_class()
            generic_page = request.query_params.get("page")

            volunteer_page = int(
                request.query_params.get("volunteer_page", generic_page or "1")
            )
            organization_page = int(
                request.query_params.get("organization_page", generic_page or "1")
            )
            volunteer_team_page = int(
                request.query_params.get("volunteer_team_page", generic_page or "1")
            )
            limit = int(request.query_params.get("limit", paginator.page_size))
            limit = max(1, min(limit, paginator.max_page_size))

            volunteer_qs = (
                VolunteerProfile.objects.filter(user__is_deleted=False)
                .select_related("user", "organization", "_gender")
                .prefetch_related("user__interests")
            )

            volunteer_team_type = MasterChoice.objects.filter(
                choice_type__name="org_type", value_en="Volunteer Team"
            ).first()

            org_qs = (
                OrganizationProfile.objects.filter(user__is_deleted=False)
                .select_related("user", "_organizer_type", "sector")
                .prefetch_related("user__interests", "documents")
            )
            if volunteer_team_type:
                org_qs = org_qs.exclude(_organizer_type=volunteer_team_type)

            full_org_qs = (
                OrganizationProfile.objects.filter(user__is_deleted=False)
                .select_related("user", "_organizer_type", "sector")
                .prefetch_related("user__interests", "documents")
            )
            volunteer_team_qs = (
                full_org_qs.filter(_organizer_type=volunteer_team_type)
                if volunteer_team_type
                else OrganizationProfile.objects.none()
            )

            # For Volunteers - all activities they participate in OR create
            volunteer_qs = volunteer_qs.annotate(
                # Volunteer Opportunity activities (as participant)
                latest_opportunity_created=Max("user__volunteer_opportunities__updated_at"),
                latest_opportunity_registration=Max(
                    "user__volunteer_opportunity_registrations__updated_at"
                ),
                latest_opportunity_feedback=Max("user__opportunity_feedbacks__updated_at"),
                # Event activities (as participant)
                # latest_event_created=Max("user__organizer_profile__events__updated_at"),
                # latest_event_registration=Max("user__event_registrations__updated_at"),
                # latest_event_feedback=Max("user__event_feedbacks__updated_at"),
                # Learn & Serve Opportunity activities (as participant)
                latest_learn_serve_created=Max("user__learn_serve_opportunities__updated_at"),
                latest_learn_serve_registration=Max(
                    "user__learn_serve_opportunity_registrations__updated_at"
                ),
                # Combine all activities with null handling
                latest_activity=Greatest(
                    Coalesce(
                        "latest_opportunity_created",
                        Value(datetime.min.replace(tzinfo=timezone.utc)),
                    ),
                    Coalesce(
                        "latest_opportunity_registration",
                        Value(datetime.min.replace(tzinfo=timezone.utc)),
                    ),
                    Coalesce(
                        "latest_opportunity_feedback",
                        Value(datetime.min.replace(tzinfo=timezone.utc)),
                    ),
                    # Coalesce("latest_event_created", Value(datetime.min.replace(tzinfo=timezone.utc))),
                    # Coalesce("latest_event_registration", Value(datetime.min.replace(tzinfo=timezone.utc))),
                    # Coalesce("latest_event_feedback", Value(datetime.min.replace(tzinfo=timezone.utc))),
                    Coalesce(
                        "latest_learn_serve_created",
                        Value(datetime.min.replace(tzinfo=timezone.utc)),
                    ),
                    Coalesce(
                        "latest_learn_serve_registration",
                        Value(datetime.min.replace(tzinfo=timezone.utc)),
                    ),
                    output_field=models.DateTimeField(),
                ),
            ).order_by("-latest_activity")

            # Organizations: opportunities + events they CREATED
            org_qs = org_qs.annotate(
                latest_opportunity_created=Max("user__volunteer_opportunities__updated_at"),
                latest_learn_serve_created=Max("user__learn_serve_opportunities__updated_at"),
                latest_event_created=Max("user__organizer_profile__events__updated_at"),
                latest_activity=Greatest(
                    Coalesce(
                        "latest_opportunity_created",
                        Value(datetime.min.replace(tzinfo=timezone.utc)),
                    ),
                    Coalesce(
                        "latest_learn_serve_created",
                        Value(datetime.min.replace(tzinfo=timezone.utc)),
                    ),
                    Coalesce(
                        "latest_event_created",
                        Value(datetime.min.replace(tzinfo=timezone.utc)),
                    ),
                    output_field=models.DateTimeField(),
                ),
            ).order_by("-latest_activity")

            # Volunteer Teams: opportunities + events they CREATED
            volunteer_team_qs = volunteer_team_qs.annotate(
                latest_opportunity_created=Max("user__volunteer_opportunities__updated_at"),
                latest_learn_serve_created=Max("user__learn_serve_opportunities__updated_at"),
                latest_event_created=Max("user__organizer_profile__events__updated_at"),
                latest_activity=Greatest(
                    Coalesce(
                        "latest_opportunity_created",
                        Value(datetime.min.replace(tzinfo=timezone.utc)),
                    ),
                    Coalesce(
                        "latest_learn_serve_created",
                        Value(datetime.min.replace(tzinfo=timezone.utc)),
                    ),
                    Coalesce(
                        "latest_event_created",
                        Value(datetime.min.replace(tzinfo=timezone.utc)),
                    ),
                    output_field=models.DateTimeField(),
                ),
            ).order_by("-latest_activity")

            if search_term:
                parts = search_term.split()
                base_q = Q(user__first_name__icontains=search_term) | Q(
                    user__last_name__icontains=search_term
                )
                nickname_q = base_q | Q(nickname__icontains=search_term)

                if len(parts) > 1:
                    for p in parts:
                        base_q |= Q(user__first_name__icontains=p) | Q(
                            user__last_name__icontains=p
                        )
                        nickname_q |= Q(nickname__icontains=p)

                volunteer_qs = volunteer_qs.filter(nickname_q | base_q)
                org_qs = org_qs.filter(nickname_q | base_q)
                volunteer_team_qs = volunteer_team_qs.filter(nickname_q | base_q)

            if name_filter:
                name_parts = name_filter.split()
                name_query = Q(user__first_name__icontains=name_filter) | Q(
                    user__last_name__icontains=name_filter
                )

                for part in name_parts:
                    if part:
                        name_query |= Q(user__first_name__icontains=part) | Q(
                            user__last_name__icontains=part
                        )

                volunteer_qs = volunteer_qs.filter(name_query)
                org_qs = org_qs.filter(name_query)
                volunteer_team_qs = volunteer_team_qs.filter(name_query)

            if nickname_filter:
                volunteer_qs = volunteer_qs.filter(nickname__icontains=nickname_filter)
                org_qs = org_qs.filter(nickname__icontains=nickname_filter)
                volunteer_team_qs = volunteer_team_qs.filter(
                    nickname__icontains=nickname_filter
                )

            if user_type_filter:
                if user_type_filter == "volunteer":
                    org_qs = OrganizationProfile.objects.none()
                    volunteer_team_qs = OrganizationProfile.objects.none()
                elif user_type_filter == "organization":
                    volunteer_qs = VolunteerProfile.objects.none()
                    volunteer_team_qs = OrganizationProfile.objects.none()
                elif user_type_filter == "volunteer_team":
                    volunteer_qs = VolunteerProfile.objects.none()
                    org_qs = OrganizationProfile.objects.none()
                # else: no filtering if invalid or unknown value

            def paginate(qs, page):
                start = (page - 1) * limit
                end = start + limit
                return qs[start:end]

            def serialize_data(qs, serializer_class):
                return [
                    dict(
                        serializer_class(obj, context={"request": request}).data,
                        user_details=UserSerializer(
                            obj.user, context={"request": request}
                        ).data,
                    )
                    for obj in qs
                ]

            volunteer_data = serialize_data(
                paginate(volunteer_qs, volunteer_page), VolunteerProfileSerializer
            )
            org_data = serialize_data(
                paginate(org_qs, organization_page), OrganizerProfileSerializer
            )
            team_data = serialize_data(
                paginate(volunteer_team_qs, volunteer_team_page), OrganizerProfileSerializer
            )

            def total_pages(count):
                return (count + limit - 1) // limit if count else 0

            meta = {
                "pagination": {
                    "volunteer": {
                        "page": volunteer_page,
                        "limit": limit,
                        "total": volunteer_qs.count(),
                        "total_pages": total_pages(volunteer_qs.count()),
                    },
                    "organization": {
                        "page": organization_page,
                        "limit": limit,
                        "total": org_qs.count(),
                        "total_pages": total_pages(org_qs.count()),
                    },
                    "volunteer_team": {
                        "page": volunteer_team_page,
                        "limit": limit,
                        "total": volunteer_team_qs.count(),
                        "total_pages": total_pages(volunteer_team_qs.count()),
                    },
                },
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

            return CustomResponse(
                data={
                    "volunteer": volunteer_data,
                    "organization": org_data,
                    "volunteer_team": team_data,
                },
                message_en="Profiles retrieved successfully.",
                message_ar="تم استرجاع الملفات بنجاح.",
                status_code=status.HTTP_200_OK,
                meta=meta,
            )

        except Exception as e:
            return CustomResponse(
                message_en="An error occurred while fetching profiles.",
                message_ar="حدث خطأ أثناء جلب الملفات الشخصية.",
                errors={"error": {"en": str(e), "ar": str(e)}},
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


class ListOrganizationsView(APIView):
    permission_classes = [IsAuthenticated]
    pagination_class = CustomPagination

    @swagger_auto_schema(
        operation_description="List all non-deleted organization profiles with optional filtering and pagination",
        manual_parameters=[
            openapi.Parameter(
                "name",
                openapi.IN_QUERY,
                description="Filter organizations by name (first name or last name)",
                type=openapi.TYPE_STRING,
                required=False,
            ),
            openapi.Parameter(
                "page",
                openapi.IN_QUERY,
                description="Page number for pagination (optional, defaults to 1)",
                type=openapi.TYPE_INTEGER,
                required=False,
            ),
            openapi.Parameter(
                "limit",
                openapi.IN_QUERY,
                description=f"Number of items per page (optional, defaults to {CustomPagination.page_size}, max {CustomPagination.max_page_size})",
                type=openapi.TYPE_INTEGER,
                required=False,
            ),
        ],
        responses={
            200: OrganizationProfileListSerializer(many=True),
            400: "Bad Request - Invalid pagination parameters",
        },
    )
    def get(self, request):
        # Fetch all non-deleted organization profiles, excluding the current organization's profile

        organizations = (
            OrganizationProfile.objects.filter(
                is_deleted=False, organization_status=OrganizationStatusChoices.APPROVED
            )
            # also remove which users have organization type is Volubteer Team
            .exclude(_organizer_type__value_en="Volunteer Team")
            .exclude(user=self.request.user)
            .exclude(user__is_banned=True)
            .select_related("user")
        )

        # Apply name filter if provided
        name_filter = request.query_params.get("name", None)
        if name_filter:
            organizations = organizations.filter(
                Q(company_name__icontains=name_filter)
                | Q(nickname__icontains=name_filter)
                | Q(user__first_name__icontains=name_filter)
                | Q(user__last_name__icontains=name_filter)
            )

        # Get pagination parameters with defaults (making them optional)
        try:
            page = request.query_params.get("page", None)
            limit = request.query_params.get("limit", None)

            # Set defaults if parameters are not provided
            page = int(page) if page is not None else 1
            limit = int(limit) if limit is not None else self.pagination_class.page_size

            # Validate pagination parameters only if they were provided and converted
            if page < 1:
                raise ValidationError("Page number must be a positive integer.")
            if limit is not None:  # Only validate limit if it was provided
                if limit < 1 or limit > self.pagination_class.max_page_size:
                    raise ValidationError(
                        f"Limit must be between 1 and {self.pagination_class.max_page_size}."
                    )
        except ValueError:
            raise ValidationError("Page and limit must be valid integers.")

        # Apply pagination
        paginator = self.pagination_class()
        page_data = paginator.paginate_queryset(organizations, request)

        # Serialize the paginated data
        serializer = OrganizationProfileListSerializer(
            page_data, many=True, context={"request": request}
        )

        # Check if pagination was successful
        if hasattr(paginator, "page") and paginator.page is not None:
            # Return the paginated response if page is set
            return paginator.get_paginated_response(serializer.data)
        else:
            # Fallback: Return all data without pagination if pagination fails
            serializer = OrganizationProfileListSerializer(
                organizations, many=True, context={"request": request}
            )
            return paginator.get_paginated_response(serializer.data)
