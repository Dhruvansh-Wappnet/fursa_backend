from __future__ import annotations

from rest_framework import generics
from rest_framework import status
from rest_framework.permissions import AllowAny

from .models import FAQ
from .serializers import FAQSerializer
from apps.base.paginator import CustomPagination
from apps.base.response import CustomResponse


class FAQListView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = FAQSerializer
    pagination_class = CustomPagination

    # Add ordering to prevent pagination warning
    def get_queryset(self):
        return FAQ.objects.filter(is_deleted=False).order_by("id")

    def list(self, request, *args, **kwargs):
        try:
            queryset = self.filter_queryset(self.get_queryset())
            page = self.paginate_queryset(queryset)
            if page is not None:
                serializer = self.get_serializer(page, many=True)
                return self.get_paginated_response(serializer.data)

            serializer = self.get_serializer(queryset, many=True)
            return CustomResponse(
                data=serializer.data,
                message_en="FAQs retrieved successfully",
                message_ar="تم استرجاع الأسئلة الشائعة بنجاح",
                status_code=status.HTTP_200_OK,
            )
        except Exception as e:
            return CustomResponse(
                data=None,
                message_en="An error occurred while fetching FAQs",
                message_ar="حدث خطأ أثناء جلب الأسئلة الشائعة",
                errors=str(e),
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
