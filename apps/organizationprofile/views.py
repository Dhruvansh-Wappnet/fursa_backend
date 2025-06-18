from __future__ import annotations

from datetime import datetime
from datetime import timezone

from django.core.exceptions import ObjectDoesNotExist
from django.db.models import Q  # Add this import
from django.forms import ValidationError
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework import generics
from rest_framework import status
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import AllowAny
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView
from rest_framework.views import exception_handler

from apps.authentication.serializers import UserSerializer
from apps.base.models import MasterChoice
from apps.base.paginator import CustomPagination
from apps.base.response import CustomResponse
from apps.organizationprofile.constants import OrganizationStatusChoices
from apps.organizationprofile.models import OrganizationProfile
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


class AllProfilesListView(generics.ListAPIView):
    permission_classes = [AllowAny]
    pagination_class = CustomPagination

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.pagination_class.page_size = 10  # Set default page size

    @swagger_auto_schema(
        operation_description="List all profiles (volunteers, organizations, and volunteer teams) with optional filtering and pagination",
        manual_parameters=[
            openapi.Parameter(
                "name",
                openapi.IN_QUERY,
                description="Filter profiles by first name or last name",
                type=openapi.TYPE_STRING,
                required=False,
            ),
            openapi.Parameter(
                "nickname",
                openapi.IN_QUERY,
                description="Filter volunteer profiles by nickname",
                type=openapi.TYPE_STRING,
                required=False,
            ),
            openapi.Parameter(
                "user_type",
                openapi.IN_QUERY,
                description="Filter profiles by user type",
                type=openapi.TYPE_STRING,
                required=False,
            ),
            openapi.Parameter(
                "page",
                openapi.IN_QUERY,
                description="Generic page number to apply to all profile types (optional, defaults to 1)",
                type=openapi.TYPE_INTEGER,
                required=False,
            ),
            openapi.Parameter(
                "volunteer_page",
                openapi.IN_QUERY,
                description="Page number for volunteer pagination (optional, defaults to 1 or value of 'page' parameter)",
                type=openapi.TYPE_INTEGER,
                required=False,
            ),
            openapi.Parameter(
                "organization_page",
                openapi.IN_QUERY,
                description="Page number for organization pagination (optional, defaults to 1 or value of 'page' parameter)",
                type=openapi.TYPE_INTEGER,
                required=False,
            ),
            openapi.Parameter(
                "volunteer_team_page",
                openapi.IN_QUERY,
                description="Page number for volunteer team pagination (optional, defaults to 1 or value of 'page' parameter)",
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
            200: "Profiles retrieved successfully",
            400: "Bad Request - Invalid pagination parameters",
            403: "Authentication required",
            500: "Internal Server Error",
        },
    )
    def get(self, request, *args, **kwargs):
        try:
            # Get query parameters for filtering
            name_filter = request.query_params.get("name", None)
            nickname_filter = request.query_params.get("nickname", None)
            user_type_filter = request.query_params.get("user_type", None)

            # Get pagination parameters
            paginator = self.pagination_class()

            # Check if a generic page parameter was provided
            generic_page = request.query_params.get("page", None)

            # Use specific page parameters if provided, otherwise fallback to generic page parameter if available
            volunteer_page = request.query_params.get("volunteer_page", generic_page or "1")
            organization_page = request.query_params.get(
                "organization_page", generic_page or "1"
            )
            volunteer_team_page = request.query_params.get(
                "volunteer_team_page", generic_page or "1"
            )
            limit = request.query_params.get("limit", str(paginator.page_size))

            try:
                volunteer_page = int(volunteer_page)
                organization_page = int(organization_page)
                volunteer_team_page = int(volunteer_team_page)
                limit = int(limit)

                # Validate page numbers
                if volunteer_page < 1:
                    volunteer_page = 1
                if organization_page < 1:
                    organization_page = 1
                if volunteer_team_page < 1:
                    volunteer_team_page = 1

                # Validate limit
                if limit < 1:
                    limit = paginator.page_size
                if limit > paginator.max_page_size:
                    limit = paginator.max_page_size
            except (TypeError, ValueError):
                volunteer_page = 1
                organization_page = 1
                volunteer_team_page = 1
                limit = paginator.page_size

            # Base querysets with related data
            volunteer_qs = VolunteerProfile.objects.select_related(
                "user", "organization", "_gender"
            ).prefetch_related("user__interests")

            # Get volunteer team type
            volunteer_team_type = MasterChoice.objects.filter(
                choice_type__name="org_type", value_en="Volunteering Team"
            ).first()

            # Base organization query excluding volunteer teams
            org_qs = OrganizationProfile.objects.select_related(
                "user", "_organizer_type", "sector"
            ).prefetch_related("user__interests", "documents")

            if volunteer_team_type:
                # Exclude volunteer teams from organizations list
                org_qs = org_qs.exclude(_organizer_type=volunteer_team_type)

            # Apply filters to VolunteerProfile
            if name_filter:
                # Enhanced name search for volunteers
                name_parts = name_filter.split()
                name_query = Q()

                # Search for the full name as is
                name_query |= Q(user__first_name__icontains=name_filter) | Q(
                    user__last_name__icontains=name_filter
                )

                # If the name has spaces, also try searching for individual parts
                if len(name_parts) > 1:
                    for part in name_parts:
                        if part:  # Skip empty parts
                            name_query |= Q(user__first_name__icontains=part) | Q(
                                user__last_name__icontains=part
                            )

                # Also search for concatenated name (without spaces)
                if " " in name_filter:
                    concatenated_name = name_filter.replace(" ", "")
                    name_query |= Q(user__first_name__icontains=concatenated_name) | Q(
                        user__last_name__icontains=concatenated_name
                    )

                volunteer_qs = volunteer_qs.filter(name_query)

            if nickname_filter:
                volunteer_qs = volunteer_qs.filter(nickname__icontains=nickname_filter)
            if user_type_filter:
                volunteer_qs = volunteer_qs.filter(user__user_type=user_type_filter)

            # Apply filters to OrganizationProfile
            if name_filter:
                # Enhanced name search for organizations
                name_parts = name_filter.split()
                name_query = Q()

                # Search for the full name as is
                name_query |= Q(user__first_name__icontains=name_filter) | Q(
                    user__last_name__icontains=name_filter
                )

                # For organizations, also search in company_name
                name_query |= Q(company_name__icontains=name_filter)

                # If the name has spaces, also try searching for individual parts
                if len(name_parts) > 1:
                    for part in name_parts:
                        if part:  # Skip empty parts
                            name_query |= Q(user__first_name__icontains=part) | Q(
                                user__last_name__icontains=part
                            )
                            name_query |= Q(company_name__icontains=part)

                # Also search for concatenated name (without spaces)
                if " " in name_filter:
                    concatenated_name = name_filter.replace(" ", "")
                    name_query |= Q(user__first_name__icontains=concatenated_name) | Q(
                        user__last_name__icontains=concatenated_name
                    )
                    name_query |= Q(company_name__icontains=concatenated_name)

                org_qs = org_qs.filter(name_query)

            if user_type_filter:
                org_qs = org_qs.filter(user__user_type=user_type_filter)
            if nickname_filter:
                org_qs = OrganizationProfile.objects.none()

            # Get volunteer teams
            # Get full unfiltered queryset for volunteer teams
            full_org_qs = OrganizationProfile.objects.select_related(
                "user", "_organizer_type", "sector"
            ).prefetch_related("user__interests", "documents")

            volunteer_team_qs = (
                full_org_qs.filter(_organizer_type=volunteer_team_type)
                if volunteer_team_type
                else OrganizationProfile.objects.none()
            )

            # Apply the same filters as for organizations
            if name_filter:
                # Enhanced name search for volunteer teams
                name_parts = name_filter.split()
                name_query = Q()

                # Search for the full name as is
                name_query |= Q(user__first_name__icontains=name_filter) | Q(
                    user__last_name__icontains=name_filter
                )

                # For volunteer teams, also search in company_name
                name_query |= Q(company_name__icontains=name_filter)

                # If the name has spaces, also try searching for individual parts
                if len(name_parts) > 1:
                    for part in name_parts:
                        if part:  # Skip empty parts
                            name_query |= Q(user__first_name__icontains=part) | Q(
                                user__last_name__icontains=part
                            )
                            name_query |= Q(company_name__icontains=part)

                # Also search for concatenated name (without spaces)
                if " " in name_filter:
                    concatenated_name = name_filter.replace(" ", "")
                    name_query |= Q(user__first_name__icontains=concatenated_name) | Q(
                        user__last_name__icontains=concatenated_name
                    )
                    name_query |= Q(company_name__icontains=concatenated_name)

                volunteer_team_qs = volunteer_team_qs.filter(name_query)

            if user_type_filter:
                volunteer_team_qs = volunteer_team_qs.filter(user__user_type=user_type_filter)

            # Calculate start and end indices for each category
            volunteer_start_idx = (volunteer_page - 1) * limit
            volunteer_end_idx = volunteer_start_idx + limit

            org_start_idx = (organization_page - 1) * limit
            org_end_idx = org_start_idx + limit

            team_start_idx = (volunteer_team_page - 1) * limit
            team_end_idx = team_start_idx + limit

            # Process volunteers with pagination
            volunteer_data = []
            for volunteer in volunteer_qs[volunteer_start_idx:volunteer_end_idx]:
                volunteer_serializer = VolunteerProfileSerializer(
                    volunteer, context={"request": request}
                )
                user_serializer = UserSerializer(volunteer.user, context={"request": request})
                combined_data = dict(volunteer_serializer.data)
                combined_data.update({"user_details": user_serializer.data})
                volunteer_data.append(combined_data)

            # Process organizations with pagination
            org_data = []
            for org in org_qs[org_start_idx:org_end_idx]:
                org_serializer = OrganizerProfileSerializer(org, context={"request": request})
                user_serializer = UserSerializer(org.user, context={"request": request})
                combined_data = dict(org_serializer.data)
                combined_data.update({"user_details": user_serializer.data})
                org_data.append(combined_data)

            # Process volunteer teams with pagination
            team_data = []
            for team in volunteer_team_qs[team_start_idx:team_end_idx]:
                team_serializer = OrganizerProfileSerializer(
                    team, context={"request": request}
                )
                user_serializer = UserSerializer(team.user, context={"request": request})
                combined_data = dict(team_serializer.data)
                combined_data.update({"user_details": user_serializer.data})
                team_data.append(combined_data)

            # Calculate total counts for each category
            volunteer_count = volunteer_qs.count()
            org_count = org_qs.count()
            team_count = volunteer_team_qs.count()

            # Calculate total pages needed for each category
            volunteer_pages = (
                (volunteer_count + limit - 1) // limit if volunteer_count > 0 else 0
            )
            org_pages = (org_count + limit - 1) // limit if org_count > 0 else 0
            team_pages = (team_count + limit - 1) // limit if team_count > 0 else 0

            # Structure the response data
            response_data = {
                "volunteer": volunteer_data,
                "organization": org_data,
                "volunteer_team": team_data,
            }

            # Create pagination metadata
            meta = {
                "pagination": {
                    "volunteer": {
                        "page": volunteer_page,
                        "limit": limit,
                        "total": volunteer_count,
                        "total_pages": volunteer_pages,
                    },
                    "organization": {
                        "page": organization_page,
                        "limit": limit,
                        "total": org_count,
                        "total_pages": org_pages,
                    },
                    "volunteer_team": {
                        "page": volunteer_team_page,
                        "limit": limit,
                        "total": team_count,
                        "total_pages": team_pages,
                    },
                },
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

            return CustomResponse(
                data=response_data,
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

    def handle_exception(self, exc):
        response = super().handle_exception(exc)
        if isinstance(exc, PermissionDenied):
            return CustomResponse(
                message_en="Authentication required.",
                message_ar="مطلوب تسجيل الدخول.",
                errors={
                    "error": {
                        "en": "You must be logged in to access this resource.",
                        "ar": "يجب أن تكون مسجلاً للدخول للوصول إلى هذا المورد.",
                    }
                },
                status_code=status.HTTP_403_FORBIDDEN,
            )
        return CustomResponse(
            message_en="An error occurred.",
            message_ar="حدث خطأ.",
            errors={"error": {"en": str(exc), "ar": str(exc)}},
            status_code=response.status_code
            if response
            else status.HTTP_500_INTERNAL_SERVER_ERROR,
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
            .exclude(_organizer_type__value_en="Volunteering Team")
            .exclude(user=self.request.user)
            .exclude(user__is_banned=True)
            .select_related("user")
        )

        # Apply name filter if provided
        name_filter = request.query_params.get("name", None)
        if name_filter:
            organizations = organizations.filter(
                Q(user__first_name__icontains=name_filter)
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
