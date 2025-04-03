from __future__ import annotations

from django.core.exceptions import ObjectDoesNotExist
from django.db.models import Q  # Add this import
from django.forms import ValidationError
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework import generics
from rest_framework import status
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView
from rest_framework.views import exception_handler

from apps.authentication.serializers import UserSerializer
from apps.base.models import MasterChoice
from apps.base.paginator import CustomPagination
from apps.base.response import CustomResponse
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
    PROFILE_NOT_FOUND_MESSAGE = "Organizer profile not found."

    def get_object(self):
        """Retrieve the authenticated user's organizer profile."""
        try:
            return self.request.user.organizer_profile
        except ObjectDoesNotExist:
            return None

    def handle_profile_not_found(self):
        """Returns a 404 response for missing organizer profile."""
        return CustomResponse(
            message=self.PROFILE_NOT_FOUND_MESSAGE, status_code=status.HTTP_404_NOT_FOUND
        )

    def get(self, request, *args, **kwargs):
        """Retrieve Organizer Profile"""
        instance = self.get_object()
        if not instance:
            return self.handle_profile_not_found()

        serializer = self.get_serializer(instance)
        return CustomResponse(
            data=serializer.data, message="Organizer profile retrieved successfully."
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
                data=serializer.data, message="Organizer profile updated successfully."
            )
        return CustomResponse(
            message="Validation error occurred.",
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
                data=serializer.data, message="Organizer profile updated successfully."
            )
        return CustomResponse(
            message="Validation error occurred.",
            errors=serializer.errors,
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    def handle_exception(self, exc):
        """Custom exception handling to return errors in CustomResponse format."""
        response = exception_handler(exc, self.get_exception_handler_context())
        if response is not None:
            return CustomResponse(
                message="An error occurred.",
                errors=response.data,
                status_code=response.status_code,
            )
        return super().handle_exception(exc)


class AllProfilesListView(generics.ListAPIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        try:
            # Get query parameters for filtering
            name_filter = request.query_params.get("name", None)
            nickname_filter = request.query_params.get("nickname", None)
            user_type_filter = request.query_params.get("user_type", None)

            # Base querysets with related data
            volunteer_qs = VolunteerProfile.objects.select_related(
                "user", "organization", "_gender"
            ).prefetch_related("user__interests")
            org_qs = OrganizationProfile.objects.select_related(
                "user", "_organizer_type", "sector"
            ).prefetch_related("user__interests", "documents")

            # Apply filters to VolunteerProfile
            if name_filter:
                volunteer_qs = volunteer_qs.filter(
                    Q(user__first_name__icontains=name_filter)
                    | Q(user__last_name__icontains=name_filter)
                )
            if nickname_filter:
                volunteer_qs = volunteer_qs.filter(nickname__icontains=nickname_filter)
            if user_type_filter:
                volunteer_qs = volunteer_qs.filter(user__user_type=user_type_filter)

            # Apply filters to OrganizationProfile
            if name_filter:
                org_qs = org_qs.filter(
                    Q(user__first_name__icontains=name_filter)
                    | Q(user__last_name__icontains=name_filter)
                )
            if user_type_filter:
                org_qs = org_qs.filter(user__user_type=user_type_filter)
            # Apply nickname filter last to ensure org_qs is empty if nickname is present
            if nickname_filter:
                org_qs = org_qs.none()

            # Serialize volunteer profiles
            volunteer_serializer = VolunteerProfileSerializer(
                volunteer_qs, many=True, context={"request": request}
            )
            volunteer_users = [vp.user for vp in volunteer_qs]
            volunteer_user_serializer = UserSerializer(
                volunteer_users, many=True, context={"request": request}
            )
            volunteer_data = []
            for vp_data, user_data in zip(
                volunteer_serializer.data, volunteer_user_serializer.data
            ):
                combined_data = dict(vp_data)
                combined_data.update({"user_details": user_data})
                volunteer_data.append(combined_data)

            # Serialize all organization profiles
            org_serializer = OrganizerProfileSerializer(
                org_qs, many=True, context={"request": request}
            )
            org_users = [org.user for org in org_qs]
            org_user_serializer = UserSerializer(
                org_users, many=True, context={"request": request}
            )
            org_data = []
            for org_data_item, user_data in zip(org_serializer.data, org_user_serializer.data):
                combined_data = dict(org_data_item)
                combined_data.update({"user_details": user_data})
                org_data.append(combined_data)

            # Get volunteer teams (filtered organizations with type 'volunteer_team')
            volunteer_team_type = MasterChoice.objects.filter(
                choice_type__name="org_type", value_en="volunteer_team"
            ).first()
            volunteer_team_qs = (
                org_qs.filter(_organizer_type=volunteer_team_type)
                if volunteer_team_type
                else org_qs.none()
            )
            team_serializer = OrganizerProfileSerializer(
                volunteer_team_qs, many=True, context={"request": request}
            )
            team_users = [team.user for team in volunteer_team_qs]
            team_user_serializer = UserSerializer(
                team_users, many=True, context={"request": request}
            )
            team_data = []
            for team_data_item, user_data in zip(
                team_serializer.data, team_user_serializer.data
            ):
                combined_data = dict(team_data_item)
                combined_data.update({"user_details": user_data})
                team_data.append(combined_data)

            # Structure the response data
            response_data = {
                "volunteer": volunteer_data,
                "organization": org_data,
                "volunteer_team": team_data,
            }

            return CustomResponse(
                data=response_data,
                message="Profiles retrieved successfully",
                status_code=status.HTTP_200_OK,
            )

        except Exception as e:
            return CustomResponse(
                message="An error occurred while fetching profiles",
                errors=str(e),
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    def handle_exception(self, exc):
        response = super().handle_exception(exc)
        if isinstance(exc, PermissionDenied):
            return CustomResponse(
                message="Authentication required",
                errors="You must be logged in to access this resource.",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        return CustomResponse(
            message="An error occurred",
            errors=str(exc),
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
        # Fetch all non-deleted organization profiles
        organizations = OrganizationProfile.objects.filter(is_deleted=False).select_related(
            "user"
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
