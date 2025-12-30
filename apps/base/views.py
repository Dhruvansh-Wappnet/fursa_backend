from __future__ import annotations

import mimetypes

import requests
from django.conf import settings
from django.core.cache import cache
from django.db import connection
from django.http import HttpResponse
from django.http import JsonResponse
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework import generics
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.decorators import permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView

from .models import BannerImage
from .models import MasterChoice
from .models import UserRoleLicenseRequirement
from .response import CustomResponse
from .serializers import BannerImageSerializer
from .serializers import BannerImageWithStatsResponseSerializer
from .serializers import MasterChoiceSerializer
from .serializers import PlatformStatisticsSerializer
from .serializers import UserRoleLicenseRequirementSerializer
from apps.authentication.constants import UserType


class MasterChoiceListView(generics.ListAPIView):
    """
    API to get all choices for a given choice type name.
    """

    serializer_class = MasterChoiceSerializer
    permission_classes = [AllowAny]

    @swagger_auto_schema(
        operation_summary="Retrieve all choices for a given type",
        operation_description="Fetches all choices (English & Arabic) for the specified choice type.",
        manual_parameters=[
            openapi.Parameter(
                name="choice_type",
                in_=openapi.IN_PATH,
                description="The name of the choice type (e.g., 'category', 'status', 'role')",
                type=openapi.TYPE_STRING,
                required=True,
            ),
        ],
        responses={200: MasterChoiceSerializer(many=True)},
    )
    def get(self, request, *args, **kwargs):
        choice_type_name = self.kwargs["choice_type"]
        queryset = MasterChoice.objects.filter(choice_type__name=choice_type_name)

        if not queryset.exists():
            return CustomResponse(
                message_en="No choices found for the given choice type.",
                message_ar="لم يتم العثور على أي خيارات لنوع الاختيار المحدد.",
                data=[],
                status_code=status.HTTP_404_NOT_FOUND,
            )

        serializer = self.get_serializer(queryset, many=True)
        return CustomResponse(
            message_en="Choices retrieved successfully.",
            message_ar="تم استرجاع الخيارات بنجاح.",
            data=serializer.data,
            status_code=status.HTTP_200_OK,
        )


class BannerImageListView(APIView):
    """
    API to fetch all banner images along with platform statistics.
    """

    permission_classes = [AllowAny]

    @swagger_auto_schema(
        operation_summary="Retrieve banner images and platform statistics",
        operation_description="Fetches all banner images along with volunteer, volunteer team, and organization counts.",
        responses={200: BannerImageWithStatsResponseSerializer()},
    )
    def get(self, request, *args, **kwargs):
        # Get banner images
        queryset = BannerImage.objects.filter(is_deleted=False)
        banner_serializer = BannerImageSerializer(queryset, many=True)

        # Create the combined response with statistics
        response_data = {
            "banner_images": banner_serializer.data,
            "statistics": PlatformStatisticsSerializer({}).data,
        }

        return CustomResponse(
            message_en="Banner images and platform statistics retrieved successfully.",
            message_ar="تم استرجاع صور البانر وإحصائيات المنصة بنجاح.",
            data=response_data,
            status_code=status.HTTP_200_OK,
        )


@api_view(["GET"])
@permission_classes([AllowAny])
def health_check(request):
    """
    Health check endpoint for Docker container monitoring.
    Checks database connectivity and returns service status.
    """
    health_status = {
        "status": "healthy",
        "service": "fursa_backend",
        "database": "disconnected",
    }

    try:
        # Check database connectivity
        connection.ensure_connection()
        health_status["database"] = "connected"
        return JsonResponse(health_status, status=200)
    except Exception as e:
        health_status["status"] = "unhealthy"
        health_status["error"] = str(e)
        return JsonResponse(health_status, status=503)


@api_view(["GET", "OPTIONS"])
@permission_classes([AllowAny])
def proxy_image(request):
    """
    Proxy an image from S3 (or any URL) and return it with CORS headers.

    Query params:
      - url: full image URL (signed or public)
      - key: S3 object key (will be joined with `AWS_S3_ENDPOINT_URL`)

    Returns a streaming response with appropriate Content-Type and CORS headers.
    """

    # Handle preflight
    if request.method == "OPTIONS":
        resp = HttpResponse(status=204)
        resp["Access-Control-Allow-Origin"] = "*"
        resp["Access-Control-Allow-Methods"] = "GET, OPTIONS"
        resp["Access-Control-Allow-Headers"] = "*"
        return resp

    url = request.GET.get("url")
    key = request.GET.get("key") or request.GET.get("path")

    if not url and not key:
        return JsonResponse({"error": "Provide `url` or `key` query parameter."}, status=400)

    if not url and key:
        endpoint = getattr(settings, "AWS_S3_ENDPOINT_URL", "") or getattr(
            settings, "MEDIA_URL", ""
        )
        endpoint = endpoint.rstrip("/")
        url = f"{endpoint}/{key.lstrip('/')}"

    cache_key = f"proxy_image:{url}"
    cached = cache.get(cache_key)
    if cached:
        content, content_type = cached
        resp = HttpResponse(content, content_type=content_type)
        resp["Access-Control-Allow-Origin"] = "*"
        resp["Access-Control-Allow-Methods"] = "GET, OPTIONS"
        resp["Access-Control-Allow-Headers"] = "*"
        return resp

    try:
        r = requests.get(url, stream=True, timeout=15)
    except requests.RequestException as e:
        return JsonResponse({"error": "Failed to fetch image", "detail": str(e)}, status=502)

    if r.status_code != 200:
        return JsonResponse(
            {"error": "Upstream returned non-200", "status_code": r.status_code}, status=502
        )

    content_type = r.headers.get("Content-Type")
    if not content_type:
        content_type, _ = mimetypes.guess_type(url)
        content_type = content_type or "application/octet-stream"

    # Read content into memory for caching. For very large files consider streaming without caching.
    try:
        content = r.content
    except Exception:
        return JsonResponse({"error": "Failed to read image content"}, status=502)

    # Cache the result for a short period
    try:
        cache.set(cache_key, (content, content_type), timeout=300)
    except Exception:
        # ignore cache errors
        pass

    resp = HttpResponse(content, content_type=content_type)
    resp["Access-Control-Allow-Origin"] = "*"
    resp["Access-Control-Allow-Methods"] = "GET, OPTIONS"
    resp["Access-Control-Allow-Headers"] = "*"
    return resp


class CheckLicenseRequirementView(APIView):
    """
    API to check if a license image is required for the authenticated user's role
    when creating an opportunity.

    This API handles three user role types:
    1. Volunteer - Direct check on 'volunteer' role
    2. Organization (Public/Private) - Checks 'organization' role
    3. Volunteer Team - Checks 'volunteer_team' role
    """

    @swagger_auto_schema(
        operation_summary="Check if license image is required for user role",
        operation_description=(
            "Determines whether the authenticated user needs to provide a license image "
            "when creating an opportunity based on their role. Handles volunteers, "
            "organizations (public/private), and volunteer teams."
        ),
        responses={
            200: UserRoleLicenseRequirementSerializer(),
            404: "License requirement configuration not found",
            401: "Authentication credentials were not provided",
        },
        security=[{"Bearer": []}],
    )
    def get(self, request, *args, **kwargs):
        # Get the authenticated user
        user = request.user

        if not user.is_authenticated:
            return CustomResponse(
                message_en="Authentication credentials were not provided.",
                message_ar="لم يتم توفير بيانات اعتماد المصادقة.",
                data=None,
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

        # Determine the user's role type

        user_role_type = None
        user_role_display = ""

        # Case 1: Volunteer user type
        if user.user_type == UserType.VOLUNTEERS:
            user_role_type = "volunteer"
            user_role_display = "Volunteer"

        # Case 2: Organization user type
        elif user.user_type == UserType.ORGANIZATIONS:
            # Check if user has an organization profile
            if hasattr(user, "organizer_profile"):
                organizer_profile = user.organizer_profile

                # Get the volunteer team type from MasterChoice
                volunteer_team_type = MasterChoice.objects.filter(
                    choice_type__name="org_type", value_en="Volunteer Team"
                ).first()

                # Case 2a: Volunteer Team
                if (
                    volunteer_team_type
                    and organizer_profile._organizer_type
                    and organizer_profile._organizer_type.id == volunteer_team_type.id
                ):
                    user_role_type = "volunteer_team"
                    user_role_display = "Volunteer Team"

                # Case 2b: Organization (Public/Private)
                else:
                    user_role_type = "organization"
                    user_role_display = "Organization"
            else:
                # No organization profile, treat as organization
                user_role_type = "organization"
                user_role_display = "Organization"

        # Case 3: Admin or other user types
        else:
            user_role_type = None
            user_role_display = user.get_user_type_display()

        # Get the license requirement configuration for this user role
        license_required = False

        if user_role_type:
            try:
                license_config = UserRoleLicenseRequirement.objects.filter(
                    user_role=user_role_type, is_deleted=False
                ).first()

                if license_config:
                    license_required = license_config.license_required
                else:
                    # If no configuration found, default to False
                    license_required = False

            except Exception as e:  # noqa
                return CustomResponse(
                    message_en="Error retrieving license requirement configuration.",
                    message_ar="خطأ في استرجاع تكوين متطلبات الترخيص.",
                    data=None,
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                )

        # Prepare response data
        response_data = {
            "license_required": license_required,
            "user_role_display": user_role_display,
        }

        serializer = UserRoleLicenseRequirementSerializer(response_data)

        return CustomResponse(
            message_en="License requirement retrieved successfully.",
            message_ar="تم استرجاع متطلبات الترخيص بنجاح.",
            data=serializer.data,
            status_code=status.HTTP_200_OK,
        )
