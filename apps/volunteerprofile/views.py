from __future__ import annotations

from django.core.files.storage import default_storage
from django.db.models import F
from django.db.models import Q
from django.db.models import Sum
from django.db.models import Window
from django.db.models.functions import DenseRank
from rest_framework import generics
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.permissions import IsAuthenticated

from apps.base.paginator import CustomPagination
from apps.base.response import CustomResponse
from apps.opportunity.models import LearnServeOpportunity
from apps.opportunity.models import LearnServeOpportunityRegistration
from apps.opportunity.models import VolunteerOpportunity
from apps.opportunity.models import VolunteerOpportunityRegistration
from apps.opportunity.serializers import VolunteerOpportunityRegistrationSerializer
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


class AvailableVolunteersListView(generics.ListAPIView):
    """
    API to list all platform-approved volunteers who are:
    1. Not registered for the specified opportunity
    2. Don't have time conflicts with the opportunity
    3. Are verified
    Supports search by:
    - Email
    - Nickname
    - Full name (first name + last name)
    """

    # Update to use VolunteerOpportunityRegistrationSerializer
    serializer_class = VolunteerOpportunityRegistrationSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = CustomPagination

    def get_queryset(self):
        opportunity_id = self.request.query_params.get("opportunity_id")
        opportunity_type = self.request.query_params.get("type")
        search_query = self.request.query_params.get("search", "").strip()

        if not opportunity_id or not opportunity_type:
            raise ValidationError(
                {
                    "error": {
                        "en": "Both opportunity_id and type parameters are required",
                        "ar": "كل من معرف الفرصة ونوع الفرصة مطلوبان",
                    }
                }
            )

        try:
            # Get base queryset of verified volunteer profiles
            queryset = VolunteerProfile.objects.filter(
                is_verified=True, is_deleted=False
            ).select_related("user")

            # Handle volunteer opportunities
            if opportunity_type.lower() == "volunteer":
                opportunity = VolunteerOpportunity.objects.get(
                    id=opportunity_id, is_deleted=False
                )

                # Check if user is the creator
                if opportunity.created_by != self.request.user:
                    raise ValidationError(
                        {
                            "error": {
                                "en": "You are not authorized to view volunteers for this opportunity",
                                "ar": "غير مصرح لك بعرض المتطوعين لهذه الفرصة",
                            }
                        }
                    )

                # 1. Exclude already registered volunteers
                registered_users = VolunteerOpportunityRegistration.objects.filter(
                    opportunity=opportunity, is_deleted=False
                ).values_list("user_id", flat=True)
                queryset = queryset.exclude(user_id=self.request.user.id).exclude(
                    user_id__in=registered_users
                )

                # 2. Exclude volunteers with time conflicts from both types of opportunities
                # First, get conflicts from volunteer opportunities
                vol_conflicting_users = VolunteerOpportunityRegistration.objects.filter(
                    is_deleted=False,
                    # Check date overlap
                    opportunity__start_date__lt=opportunity.end_date,
                    opportunity__end_date__gt=opportunity.start_date,
                    # Also check for time overlap if times are specified
                    opportunity__start_time__lt=opportunity.end_time,
                    opportunity__end_time__gt=opportunity.start_time,
                ).values_list("user_id", flat=True)

                # Then, get conflicts from learn & serve opportunities with overlapping dates
                ls_conflicting_users = LearnServeOpportunityRegistration.objects.filter(
                    is_deleted=False,
                    # Get users with LearnServe registrations that have assigned time slots
                    learn_serve_assignments__time_slot__isnull=False,
                    # Check that the time slot's date falls within our opportunity's duration
                    learn_serve_assignments__time_slot__date__gte=opportunity.start_date,
                    learn_serve_assignments__time_slot__date__lte=opportunity.end_date,
                    # Time overlap check if our opportunity has specific times
                    learn_serve_assignments__time_slot__start_time__lt=opportunity.end_time,
                    learn_serve_assignments__time_slot__end_time__gt=opportunity.start_time,
                ).values_list("user_id", flat=True)

                # Combine all conflicting users and exclude them
                all_conflicting_users = list(vol_conflicting_users) + list(
                    ls_conflicting_users
                )
                queryset = queryset.exclude(user_id__in=all_conflicting_users)

                # Apply search if provided
                if search_query:
                    search_terms = search_query.split()
                    if len(search_terms) > 1:
                        # If multiple words, try to match as full name
                        first_name_term = search_terms[0]
                        last_name_term = search_terms[-1]
                        queryset = queryset.filter(
                            Q(user__email__icontains=search_query)
                            | Q(nickname__icontains=search_query)  # Full email match
                            |  # Full nickname match
                            # Full name match (first word as first name, last word as last name)
                            (
                                Q(user__first_name__icontains=first_name_term)
                                & Q(user__last_name__icontains=last_name_term)
                            )
                        )
                    else:
                        # Single word search
                        queryset = queryset.filter(
                            Q(user__email__icontains=search_query)
                            | Q(nickname__icontains=search_query)
                            | Q(user__first_name__icontains=search_query)
                            | Q(user__last_name__icontains=search_query)
                        )

                # Create temporary VolunteerOpportunityRegistration instances for the serializer
                registrations = []
                for volunteer_profile in queryset:
                    registration = VolunteerOpportunityRegistration(
                        user=volunteer_profile.user, opportunity=opportunity
                    )
                    registrations.append(registration)

                return registrations

            # Handle learn & serve opportunities
            elif opportunity_type.lower() == "learnserve":
                opportunity = LearnServeOpportunity.objects.get(
                    id=opportunity_id, is_deleted=False
                )

                # Check if user is the creator
                if opportunity.created_by != self.request.user:
                    raise ValidationError(
                        {
                            "error": {
                                "en": "You are not authorized to view volunteers for this opportunity",
                                "ar": "غير مصرح لك بعرض المتطوعين لهذه الفرصة",
                            }
                        }
                    )

                # 1. Exclude already registered volunteers
                registered_users = LearnServeOpportunityRegistration.objects.filter(
                    opportunity=opportunity, is_deleted=False
                ).values_list("user_id", flat=True)
                queryset = queryset.exclude(user_id__in=registered_users)

                # 2. Exclude volunteers with time conflicts from both types of opportunities
                # First, get conflicts from learn & serve opportunities
                # We only want to check against time slots, not the entire opportunity date range
                ls_conflicting_users = set()

                # Get all time slots for this LearnServe opportunity
                opportunity_time_slots = list(
                    opportunity.time_slots.filter(is_deleted=False).values_list(
                        "id", "date", "start_time", "end_time"
                    )
                )

                # If there are time slots, check conflicts against them
                if opportunity_time_slots:
                    for slot_id, slot_date, slot_start, slot_end in opportunity_time_slots:
                        # Check conflicts with other LearnServe opportunity time slots
                        # 1. Find users who have LearnServe assignments on the same date with overlapping times
                        ls_conflicts = (
                            LearnServeOpportunityRegistration.objects.filter(
                                is_deleted=False,
                                # Only include users with time slot assignments
                                learn_serve_assignments__isnull=False,
                                # Slot must be on the same date
                                learn_serve_assignments__time_slot__date=slot_date,
                                # Ensure times overlap
                                learn_serve_assignments__time_slot__start_time__lt=slot_end,
                                learn_serve_assignments__time_slot__end_time__gt=slot_start,
                            )
                            .exclude(opportunity=opportunity)
                            .values_list("user_id", flat=True)
                        )

                        # 2. Check conflicts with volunteer opportunities for this time slot
                        vol_conflicts = VolunteerOpportunityRegistration.objects.filter(
                            is_deleted=False,
                            # Volunteer opportunity happens on this date
                            opportunity__start_date__lte=slot_date,
                            opportunity__end_date__gte=slot_date,
                            # With overlapping times
                            opportunity__start_time__lt=slot_end,
                            opportunity__end_time__gt=slot_start,
                        ).values_list("user_id", flat=True)

                        # Add all conflicts to our set
                        ls_conflicting_users.update(ls_conflicts)
                        ls_conflicting_users.update(vol_conflicts)
                else:
                    # If no time slots defined yet, check against the whole opportunity date range
                    # Get conflicts from volunteer opportunities
                    vol_conflicting_users = VolunteerOpportunityRegistration.objects.filter(
                        is_deleted=False,
                        opportunity__start_date__lt=opportunity.end_date,
                        opportunity__end_date__gt=opportunity.start_date,
                    ).values_list("user_id", flat=True)

                    # Get conflicts from other LearnServe opportunities
                    other_ls_conflicts = (
                        LearnServeOpportunityRegistration.objects.filter(
                            is_deleted=False,
                            opportunity__start_date__lt=opportunity.end_date,
                            opportunity__end_date__gt=opportunity.start_date,
                        )
                        .exclude(opportunity=opportunity)
                        .values_list("user_id", flat=True)
                    )

                    ls_conflicting_users.update(vol_conflicting_users)
                    ls_conflicting_users.update(other_ls_conflicts)

                # Convert set back to list for the exclude query
                queryset = queryset.exclude(user_id__in=list(ls_conflicting_users))

                # Apply search if provided
                if search_query:
                    search_terms = search_query.split()
                    if len(search_terms) > 1:
                        # If multiple words, try to match as full name
                        first_name_term = search_terms[0]
                        last_name_term = search_terms[-1]
                        queryset = queryset.filter(
                            Q(user__email__icontains=search_query)
                            | Q(nickname__icontains=search_query)  # Full email match
                            |  # Full nickname match
                            # Full name match (first word as first name, last word as last name)
                            (
                                Q(user__first_name__icontains=first_name_term)
                                & Q(user__last_name__icontains=last_name_term)
                            )
                        )
                    else:
                        # Single word search
                        queryset = queryset.filter(
                            Q(user__email__icontains=search_query)
                            | Q(nickname__icontains=search_query)
                            | Q(user__first_name__icontains=search_query)
                            | Q(user__last_name__icontains=search_query)
                        )

                # Since we're using VolunteerOpportunityRegistrationSerializer for both types,
                # we need to handle the LearnServe case differently
                # We'll create VolunteerOpportunityRegistration objects for LearnServe as well
                # but without the opportunity field set to avoid DB constraints
                registrations = []
                for volunteer_profile in queryset:
                    # Create a registration with user but null opportunity
                    # This is only for serialization purposes and won't be saved
                    registration = VolunteerOpportunityRegistration(
                        user=volunteer_profile.user
                    )
                    registrations.append(registration)

                return registrations

            else:
                raise ValidationError(
                    {
                        "error": {
                            "en": 'Invalid opportunity type. Must be either "volunteer" or "learnServe"',
                            "ar": 'نوع الفرصة غير صالح. يجب أن يكون إما "volunteer" أو "learnServe"',
                        }
                    }
                )

        except (VolunteerOpportunity.DoesNotExist, LearnServeOpportunity.DoesNotExist):
            raise ValidationError(
                {
                    "error": {
                        "en": "Opportunity not found or has been deleted",
                        "ar": "لم يتم العثور على الفرصة أو تم حذفها",
                    }
                }
            )
        except Exception as e:
            raise ValidationError(
                {"error": {"en": f"An error occurred: {str(e)}", "ar": f"حدث خطأ: {str(e)}"}}
            )

    def list(self, request, *args, **kwargs):
        try:
            queryset = self.filter_queryset(self.get_queryset())
            page = self.paginate_queryset(queryset)

            if page is not None:
                serializer = self.get_serializer(page, many=True)
                return self.get_paginated_response(serializer.data)

            serializer = self.get_serializer(queryset, many=True)
            return CustomResponse(
                message_en="Available volunteers retrieved successfully",
                message_ar="تم استرجاع المتطوعين المتاحين بنجاح",
                data=serializer.data,
                status_code=status.HTTP_200_OK,
            )

        except ValidationError as e:
            return CustomResponse(
                message_en="Error retrieving available volunteers",
                message_ar="خطأ في استرجاع المتطوعين المتاحين",
                errors=e.detail,
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        except Exception as e:
            return CustomResponse(
                message_en="An unexpected error occurred",
                message_ar="حدث خطأ غير متوقع",
                errors={"error": {"en": str(e), "ar": str(e)}},
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
