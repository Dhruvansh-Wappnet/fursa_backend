from __future__ import annotations

from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework import generics
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView

from .models import BannerImage
from .models import MasterChoice
from .response import CustomResponse
from .serializers import BannerImageSerializer
from .serializers import MasterChoiceSerializer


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
    API to fetch all banner images.
    """

    permission_classes = [AllowAny]

    def get(self, request, *args, **kwargs):
        queryset = BannerImage.objects.filter(is_deleted=False)
        serializer = BannerImageSerializer(queryset, many=True)
        return CustomResponse(
            message_en="Banner images retrieved successfully.",
            message_ar="تم استرجاع صور البانر بنجاح.",
            data=serializer.data,
            status_code=status.HTTP_200_OK,
        )
