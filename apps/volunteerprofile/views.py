from __future__ import annotations

from django.core.files.storage import default_storage
from django.db.models import F
from django.db.models import Sum
from django.db.models import Window
from django.db.models.functions import DenseRank
from rest_framework import generics
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny

from apps.base.paginator import CustomPagination
from apps.base.response import CustomResponse
from apps.volunteerprofile.models import VolunteerProfile
from apps.volunteerprofile.models import VolunteerStatistics
from apps.volunteerprofile.serializers import TopVolunteerSerializer
from apps.volunteerprofile.serializers import VolunteerProfileSerializer
from apps.volunteerprofile.serializers import VolunteerStatisticsSerializer
from apps.volunteerprofile.serializers import VolunteerStatsSummarySerializer


class VolunteerProfileView(generics.RetrieveUpdateAPIView):
    """
    API to Retrieve and Update Volunteer Profile.
    Supports:
      - GET: Retrieve profile details
      - PUT/PATCH: Update profile fields
    """

    serializer_class = VolunteerProfileSerializer

    # Define the constant messages once
    PROFILE_NOT_FOUND_MESSAGE_EN = "Volunteer profile not found."
    PROFILE_NOT_FOUND_MESSAGE_AR = "لم يتم العثور على ملف المتطوع."

    def get_object(self):
        """Retrieve the authenticated user's volunteer profile,
        handling missing profile errors."""
        try:
            profile = VolunteerProfile.objects.get(user=self.request.user)
            if profile.is_deleted:
                return None
            return profile
        except VolunteerProfile.DoesNotExist:
            return None

    def handle_profile_not_found(self):
        """Returns a CustomResponse for a missing volunteer profile."""
        return CustomResponse(
            message_en=self.PROFILE_NOT_FOUND_MESSAGE_EN,
            message_ar=self.PROFILE_NOT_FOUND_MESSAGE_AR,
            status_code=status.HTTP_404_NOT_FOUND,
        )

    def get(self, request, *args, **kwargs):
        instance = self.get_object()
        if not instance:
            return self.handle_profile_not_found()
        serializer = self.get_serializer(instance)
        return CustomResponse(
            data=serializer.data,
            message_en="Volunteer profile retrieved successfully.",
            message_ar="تم استرجاع ملف المتطوع بنجاح.",
        )

    def put(self, request, *args, **kwargs):
        instance = self.get_object()
        if not instance:
            return self.handle_profile_not_found()
        serializer = self.get_serializer(instance, data=request.data, partial=False)
        serializer.is_valid(raise_exception=True)  # Errors will be caught in handle_exception
        serializer.save()
        return CustomResponse(
            data=serializer.data,
            message_en="Volunteer profile updated successfully.",
            message_ar="تم تحديث ملف المتطوع بنجاح.",
        )

    def patch(self, request, *args, **kwargs):
        instance = self.get_object()
        if not instance:
            return self.handle_profile_not_found()
        serializer = self.get_serializer(instance, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)  # Errors will be caught in handle_exception
        serializer.save()
        return CustomResponse(
            data=serializer.data,
            message_en="Volunteer profile updated successfully.",
            message_ar="تم تحديث ملف المتطوع بنجاح.",
        )

    def handle_exception(self, exc):
        """Ensure all errors are returned in CustomResponse format."""
        if isinstance(exc, ValidationError):
            return CustomResponse(
                message_en="Validation error occurred.",
                message_ar="حدث خطأ في التحقق.",
                status_code=status.HTTP_400_BAD_REQUEST,
                errors=exc.detail,  # Pass detailed field errors
            )
        return super().handle_exception(exc)  # Use DRF's default for other errors


class VolunteerQRCodeView(generics.RetrieveAPIView):
    """
    API to get the volunteer's QR code display URL and downloadable URL.
    """

    def get(self, request, *args, **kwargs):
        user = request.user

        # Check if the user has a volunteer profile
        try:
            volunteer_profile = VolunteerProfile.objects.get(user=user)
            if volunteer_profile.is_deleted:
                return CustomResponse(
                    message_en="Volunteer profile not found.",
                    message_ar="لم يتم العثور على ملف المتطوع.",
                    status_code=404,
                )
        except VolunteerProfile.DoesNotExist:
            return CustomResponse(
                message_en="Volunteer profile not found.",
                message_ar="لم يتم العثور على ملف المتطوع.",
                status_code=404,
            )

        # Check if the QR code exists
        if not volunteer_profile.qr_code:
            return CustomResponse(
                message_en="QR code not generated.",
                message_ar="لم يتم إنشاء رمز الاستجابة السريعة.",
                status_code=400,
            )

        # Get the QR code file path
        qr_code_path = volunteer_profile.qr_code.name

        # Ensure full_name is constructed safely
        first_name = volunteer_profile.user.first_name or ""
        last_name = volunteer_profile.user.last_name or ""
        full_name = f"{first_name} {last_name}".strip()

        # Get manual_id safely
        manual_id = getattr(volunteer_profile.user, "manual_id", None)

        try:
            qr_code_url = default_storage.url(qr_code_path)

            return CustomResponse(
                message_en="QR code details fetched successfully.",
                message_ar="تم جلب تفاصيل رمز الاستجابة السريعة بنجاح.",
                data={
                    "qr_code_url": qr_code_url,
                    "name": full_name,
                    "manual_id": manual_id,
                },
                status_code=200,
            )

        except Exception as e:  # noqa
            return CustomResponse(
                message_en="Error generating signed URL.",
                message_ar="حدث خطأ أثناء إنشاء الرابط الموقع.",
                status_code=500,
            )


class VolunteerStatisticsView(generics.RetrieveAPIView):
    # Explicitly set permission to AllowAny
    permission_classes = [AllowAny]
    serializer_class = VolunteerStatsSummarySerializer

    def get_top_volunteers(self, year=None):
        queryset = VolunteerStatistics.objects.all()

        if year:
            queryset = queryset.filter(year=year)

        # Add ranking
        queryset = queryset.annotate(
            rank=Window(expression=DenseRank(), order_by=F("volunteer_hours").desc())
        ).order_by("-volunteer_hours")[
            :10
        ]  # Get top 10

        return queryset

    def get(self, request, *args, **kwargs):
        year = request.query_params.get("year")
        user_id = request.query_params.get("user_id")

        # If user is authenticated and no user_id is provided, use the authenticated user
        if request.user.is_authenticated and not user_id:
            user_id = request.user.id

        # Get statistics based on user_id if provided
        if user_id:
            stats_query = VolunteerStatistics.objects.filter(user_id=user_id)
        else:
            # If no user_id, return only top volunteers
            top_volunteers = self.get_top_volunteers(year)

            response_data = {
                "yearly_stats": [],
                "total_hours": 0,
                "total_opportunities": 0,
                "total_certificates": 0,
                "total_organized": 0,
                "top_volunteers": TopVolunteerSerializer(top_volunteers, many=True).data,
            }

            return CustomResponse(
                data=response_data,
                message_en="Top volunteer statistics retrieved successfully.",
                message_ar="تم استرجاع إحصائيات أفضل المتطوعين بنجاح.",
            )

        # Filter by year if provided
        if year:
            stats_query = stats_query.filter(year=year)

        stats = stats_query.order_by("-year")

        # Calculate totals
        totals = stats_query.aggregate(
            total_hours=Sum("volunteer_hours"),
            total_opportunities=Sum("opportunities_participated"),
            total_certificates=Sum("certificates_earned"),
            total_organized=Sum("opportunities_organized"),
        )

        # Get top volunteers
        top_volunteers = self.get_top_volunteers(year)

        response_data = {
            "yearly_stats": VolunteerStatisticsSerializer(stats, many=True).data,
            "total_hours": totals["total_hours"] or 0,
            "total_opportunities": totals["total_opportunities"] or 0,
            "total_certificates": totals["total_certificates"] or 0,
            "total_organized": totals["total_organized"] or 0,
            "top_volunteers": TopVolunteerSerializer(top_volunteers, many=True).data,
        }

        return CustomResponse(
            data=response_data,
            message_en="Volunteer statistics retrieved successfully.",
            message_ar="تم استرجاع إحصائيات المتطوع بنجاح.",
        )


class VolunteerStatisticsListView(generics.ListAPIView):
    # Explicitly set permission to AllowAny
    permission_classes = [AllowAny]
    pagination_class = CustomPagination
    serializer_class = VolunteerStatisticsSerializer

    def get_queryset(self):
        year = self.request.query_params.get("year")
        user_id = self.request.query_params.get("user_id")
        user_type = self.request.query_params.get("user_type")

        queryset = VolunteerStatistics.objects.select_related("user", "badge")

        # Filter by year if provided
        if year:
            queryset = queryset.filter(year=year)

        # Filter by user if provided
        if user_id:
            queryset = queryset.filter(user_id=user_id)
        # If user is authenticated and no user_id provided, filter by the authenticated user
        elif self.request.user.is_authenticated:
            queryset = queryset.filter(user=self.request.user)

        # Filter by user type if provided
        if user_type:
            queryset = queryset.filter(user__user_type=user_type)

        return queryset.order_by("-year", "-volunteer_hours")

    def list(self, request, *args, **kwargs):
        queryset = self.get_queryset()
        page = self.paginate_queryset(queryset)

        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = self.get_serializer(queryset, many=True)
        return CustomResponse(
            data=serializer.data,
            message_en="Statistics retrieved successfully.",
            message_ar="تم استرجاع الإحصائيات بنجاح.",
            status_code=200,
        )


class TopVolunteersView(generics.ListAPIView):
    # Remove IsAuthenticated permission to allow public access
    pagination_class = CustomPagination
    serializer_class = TopVolunteerSerializer

    def get_queryset(self):
        year = self.request.query_params.get("year")
        user_type = self.request.query_params.get("user_type")

        queryset = VolunteerStatistics.objects.select_related("user", "badge")

        # Filter by year if provided
        if year:
            queryset = queryset.filter(year=year)

        # Filter by user type if provided
        if user_type:
            queryset = queryset.filter(user__user_type=user_type)

        # Annotate with ranks and order by hours - avoid conflict with the model's rank field
        queryset = queryset.annotate(
            computed_rank=Window(expression=DenseRank(), order_by=F("volunteer_hours").desc())
        ).order_by("-volunteer_hours")

        return queryset

    def list(self, request, *args, **kwargs):
        queryset = self.get_queryset()
        serializer = self.get_serializer(queryset, many=True)

        return CustomResponse(
            data=serializer.data,
            message_en="Top volunteers retrieved successfully.",
            message_ar="تم استرجاع أفضل المتطوعين بنجاح.",
            status_code=200,
        )


class VolunteerStatisticsSummaryView(generics.RetrieveAPIView):
    # Remove IsAuthenticated permission to allow public access
    serializer_class = VolunteerStatisticsSerializer

    def get_object(self):
        user_id = self.request.query_params.get("user_id")

        # If user is authenticated and no user_id is provided, use the authenticated user
        if not user_id and self.request.user.is_authenticated:
            user_id = self.request.user.id

        if not user_id:
            raise ValidationError("User ID is required for unauthenticated requests")

        return VolunteerStatistics.objects.filter(user_id=user_id).first()

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        if not instance:
            return CustomResponse(
                data={},
                message_en="No statistics found for the specified year.",
                message_ar="لم يتم العثور على إحصائيات للسنة المحددة.",
                status_code=404,
            )

        # Get all-time statistics
        all_time_stats = VolunteerStatistics.objects.filter(user=request.user).aggregate(
            total_hours=Sum("volunteer_hours"),
            total_opportunities=Sum("opportunities_participated"),
            total_organized=Sum("opportunities_organized"),
            total_certificates=Sum("certificates_earned"),
        )

        response_data = {
            "current_year": self.get_serializer(instance).data,
            "all_time": {
                "total_hours": all_time_stats["total_hours"] or 0,
                "total_opportunities": all_time_stats["total_opportunities"] or 0,
                "total_organized": all_time_stats["total_organized"] or 0,
                "total_certificates": all_time_stats["total_certificates"] or 0,
            },
        }

        return CustomResponse(
            data=response_data,
            message_en="Statistics summary retrieved successfully.",
            message_ar="تم استرجاع ملخص الإحصائيات بنجاح.",
            status_code=200,
        )
