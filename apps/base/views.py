from __future__ import annotations

from django.db import connection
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
from .response import CustomResponse
from .serializers import BannerImageSerializer
from .serializers import BannerImageWithStatsResponseSerializer
from .serializers import MasterChoiceSerializer
from .serializers import PlatformStatisticsSerializer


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
