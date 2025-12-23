from __future__ import annotations

from datetime import datetime
from mimetypes import guess_type

from django.core.files.storage import default_storage
from django.db.models import CharField
from django.db.models import Q
from django.db.models import Sum
from django.db.models import Value
from django.db.models.functions import Concat
from django.http import HttpResponse
from django.http import JsonResponse
from rest_framework import generics
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.base.models import MasterChoice
from apps.base.paginator import CustomPagination
from apps.base.response import CustomResponse
from apps.opportunity.models import LearnServeOpportunity
from apps.opportunity.models import LearnServeOpportunityRegistration
from apps.opportunity.models import ScanPermission
from apps.opportunity.models import VolunteerOpportunity
from apps.opportunity.models import VolunteerOpportunityRegistration
from apps.opportunity.serializers import VolunteerOpportunityRegistrationSerializer
from apps.organizationprofile.models import OrganizationProfile
from apps.organizationprofile.models import OrganizationStatistics
from apps.volunteerprofile.models import VolunteerProfile
from apps.volunteerprofile.models import VolunteerStatistics
from apps.volunteerprofile.serializers import TopCompanyGovernmentSerializer
from apps.volunteerprofile.serializers import TopVolunteerIndividualSerializer
from apps.volunteerprofile.serializers import TopVolunteerTeamSerializer
from apps.volunteerprofile.serializers import VolunteerDetailViewSerializer
from apps.volunteerprofile.serializers import VolunteerProfileSerializer
from apps.volunteerprofile.serializers import VolunteerProfileWithUserSerializer
from apps.volunteerprofile.serializers import VolunteerStatisticsSummaryListSerializer
from apps.volunteerprofile.serializers import VolunteerVerificationSerializer


class VolunteerVerificationAPIView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, uuid):
        print("Volunteer Verification API View")
        try:
            volunteer = VolunteerProfile.objects.get(uuid=uuid)
            result = {
                "success": True,
                "message": "Verification successful.",
                "volunteer": VolunteerVerificationSerializer(volunteer).data,
            }
            return Response(result, status=status.HTTP_200_OK)
        except VolunteerProfile.DoesNotExist:
            return Response(
                {
                    "success": False,
                    "message": "Verification failed. Volunteer not found.",
                    "volunteer": None,
                },
                status=status.HTTP_404_NOT_FOUND,
            )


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
        volunteer_id = volunteer_profile.id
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
                    "volunteer_id": volunteer_id,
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
                is_verified=True,
                is_deleted=False,
                user__is_banned=False,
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
                            "en": 'Invalid opportunity type. Must be either "volunteer" or "learnShare"',
                            "ar": 'نوع الفرصة غير صالح. يجب أن يكون إما "volunteer" أو "learnShare"',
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


class VolunteerStatisticsListView(generics.ListAPIView):
    permission_classes = [AllowAny]
    pagination_class = None  # No pagination needed for summary
    serializer_class = VolunteerStatisticsSummaryListSerializer

    def list(self, request, *args, **kwargs):
        # Get the current year
        current_year = datetime.now().year
        # Generate list of the next 7 years (current year and future 6 years)
        years = list(range(current_year, current_year + 7))

        # Get year-wise total volunteer hours
        yearly_totals = (
            VolunteerStatistics.objects.values("year")
            .annotate(total_hours=Sum("volunteer_hours"))
            .order_by("year")
        )

        # Create a dictionary for quick lookup of total_hours by year
        yearly_totals_dict = {y["year"]: y["total_hours"] or 0 for y in yearly_totals}

        # Format as list of dicts, ensuring all 7 years are included
        year_list = [
            {"year": year, "total_hours": yearly_totals_dict.get(year, 0)} for year in years
        ]

        # Grand total hours
        grand_total = sum(y["total_hours"] for y in year_list)

        # Volunteer Opportunities Completed: all opportunities where at least one volunteer
        # attended AND their attendance was explicitly marked as "attend" (is_attended=True)
        volunteer_opportunities_completed = (
            VolunteerOpportunity.objects.filter(
                opportunity_status="completed",
                registrations__attendances__is_attended=True,
                registrations__attendances__is_deleted=False,
                registrations__is_deleted=False,
                is_deleted=False,
            )
            .distinct()
            .count()
        )

        # Learn & Share Opportunities Completed: all "Learn & Share" opportunities
        # (Course and Internship only) where at least one participant attended AND
        # their attendance was explicitly marked as "attend" (is_attended=True)
        learn_serve_opportunities_completed = (
            LearnServeOpportunity.objects.filter(
                opportunity_status="completed",
                learn_serve_registrations__is_attended=True,
                learn_serve_registrations__is_deleted=False,
                is_deleted=False,
                _learning_type__value_en__in=["Course", "Internship"],
            )
            .distinct()
            .count()
        )

        # Relief Trips: all Relief Trips where is_relief=True
        relief_trips = VolunteerOpportunity.objects.filter(
            is_relief=True, is_deleted=False
        ).count()

        response_data = {
            "results": year_list,  # For compatibility, same as yearly_hours
            "yearly_hours": year_list,
            "grand_total_hours": grand_total,
            "volunteer_opportunities_completed": volunteer_opportunities_completed,
            "learn_serve_opportunities_completed": learn_serve_opportunities_completed,
            "relief_trips": relief_trips,
        }

        summary_serializer = VolunteerStatisticsSummaryListSerializer(response_data)
        return CustomResponse(
            data=summary_serializer.data,
            message_en="Yearly volunteer hours summary retrieved successfully.",
            message_ar="تم استرجاع ملخص ساعات التطوع السنوي بنجاح.",
            status_code=200,
        )


class TopVolunteersView(generics.ListAPIView):
    permission_classes = [AllowAny]
    pagination_class = CustomPagination

    def get_badge_info(self, user):
        """
        Returns badge info for a given user.
        """
        badge = getattr(user, "badge", None)
        if badge:
            return {
                "id": badge.id,
                "name": badge.name,
            }
        return None

    def get(self, request, *args, **kwargs):
        current_year = datetime.now().year

        # 1. Top Individuals (volunteers)
        volunteer_qs = VolunteerStatistics.objects.filter(
            year=current_year, user__user_type="volunteer"
        ).select_related("user")
        # Top 10 by volunteering hours
        top_volunteers_by_hours = sorted(
            volunteer_qs, key=lambda v: (-(v.volunteer_hours or 0), v.created_at)
        )[:10]
        # Top 10 by organizing hours
        top_volunteers_by_organizing = sorted(
            volunteer_qs, key=lambda v: (-(v.opportunities_organized or 0), v.created_at)
        )[:10]
        individuals_data = [
            {
                "user_id": v.user.id,
                "name": v.user.get_full_name() or v.user.email,
                "nickname": v.user.volunteer_profile.nickname,
                "volunteer_hours": int(v.volunteer_hours or 0.0),
                "organizing_hours": int(v.opportunities_organized or 0),
                "total_hours": int(
                    (v.volunteer_hours or 0.0) + (v.opportunities_organized or 0)
                ),
                "user": v.user,  # Include user object for profile_pic
                "badge_info": self.get_badge_info(v.user),
                "created_at": v.created_at,
            }
            for v in set(top_volunteers_by_hours + top_volunteers_by_organizing)
        ]
        individuals_data = sorted(
            individuals_data, key=lambda x: (-x["total_hours"], x["created_at"])
        )[:10]

        # 2. Volunteer Teams (org_type = Volunteer Team)
        team_type = MasterChoice.objects.filter(
            choice_type__name="org_type", value_en="Volunteer Team"
        ).first()
        team_profiles = []
        if team_type:
            team_profiles = OrganizationProfile.objects.filter(
                _organizer_type=team_type, organization_status="approved"
            ).select_related("user")
        team_stats = OrganizationStatistics.objects.filter(
            year=current_year, user__in=[t.user for t in team_profiles]
        )
        team_data = [
            {
                "organization_id": t.user.id,
                "organization_name": t.company_name or t.user.get_full_name() or t.user.email,
                "executed_opportunities": int(
                    (s.vol_opportunity_organized or 0) + (s.learn_opportunity_organized or 0)
                ),
                "user": t.user,  # Include user object for profile_pic
                "badge_info": self.get_badge_info(t.user),
                "created_at": s.created_at,
            }
            for t in team_profiles
            for s in team_stats
            if s.user_id == t.user.id
        ]
        team_data = sorted(
            team_data, key=lambda x: (-x["executed_opportunities"], x["created_at"])
        )[:10]

        # 3. Companies and Government Entities (org_type = Private or Public)
        company_type = MasterChoice.objects.filter(
            choice_type__name="org_type", value_en="Private"
        ).first()
        government_type = MasterChoice.objects.filter(
            choice_type__name="org_type", value_en="Public"
        ).first()
        org_profiles = []
        if company_type or government_type:
            org_profiles = OrganizationProfile.objects.filter(
                organization_status="approved",
                _organizer_type__in=[t for t in [company_type, government_type] if t],
            ).select_related("user")

            print(f"Found {org_profiles.count()} organization profiles.")
        org_stats = OrganizationStatistics.objects.filter(
            year=current_year, user__in=[o.user for o in org_profiles]
        )
        org_data = [
            {
                "organization_id": o.user.id,
                "organization_name": o.company_name or o.user.get_full_name() or o.user.email,
                "sponsored_count": int(
                    (s.sponsored or 0)
                    + (s.vol_opportunity_organized or 0)
                    + (s.learn_opportunity_organized or 0)
                ),
                "user": o.user,  # Include user object for profile_pic
                "badge_info": self.get_badge_info(o.user),
                "created_at": s.created_at,
            }
            for o in org_profiles
            for s in org_stats
            if s.user_id == o.user.id
        ]
        org_data = sorted(org_data, key=lambda x: (-x["sponsored_count"], x["created_at"]))[
            :10
        ]

        # Handle pagination or return full data if no pagination parameters are provided
        paginated_individuals = self.paginate_queryset(individuals_data)
        paginated_teams = self.paginate_queryset(team_data)
        paginated_orgs = self.paginate_queryset(org_data)

        if (
            paginated_individuals is not None
            or paginated_teams is not None
            or paginated_orgs is not None
        ):
            response_data = {
                "top_individuals": TopVolunteerIndividualSerializer(
                    paginated_individuals, many=True
                ).data
                if paginated_individuals is not None
                else [],
                "top_volunteer_teams": TopVolunteerTeamSerializer(
                    paginated_teams, many=True
                ).data
                if paginated_teams is not None
                else [],
                "top_companies_and_government": TopCompanyGovernmentSerializer(
                    paginated_orgs, many=True
                ).data
                if paginated_orgs is not None
                else [],
            }
            return self.get_paginated_response(response_data)
        else:
            response_data = {
                "top_individuals": TopVolunteerIndividualSerializer(
                    individuals_data, many=True
                ).data,
                "top_volunteer_teams": TopVolunteerTeamSerializer(team_data, many=True).data,
                "top_companies_and_government": TopCompanyGovernmentSerializer(
                    org_data, many=True
                ).data,
            }
            return CustomResponse(
                data=response_data,
                message_en="Top statistics retrieved successfully.",
                message_ar="تم استرجاع أفضل الإحصائيات بنجاح.",
                status_code=200,
            )


class UserCertificateView(APIView):
    """
    API View to retrieve certificates for any user based on user_id query parameter.
    """

    permission_classes = [AllowAny]

    def get(self, request):
        user_id = request.query_params.get("user_id")
        if not user_id:
            return CustomResponse(
                message_en="User ID is required.",
                message_ar="معرف المستخدم مطلوب.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        try:
            user = VolunteerProfile.objects.get(user_id=user_id, is_deleted=False).user
        except VolunteerProfile.DoesNotExist:
            return CustomResponse(
                message_en="User not found or profile is deleted.",
                message_ar="لم يتم العثور على المستخدم أو تم حذف الملف الشخصي.",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        certificates_qs = (
            LearnServeOpportunityRegistration.objects.filter(user=user, is_certified=True)
            .filter(Q(certificate_image__isnull=False) & ~Q(certificate_image=""))
            .select_related("opportunity")
        )

        certificates = [
            {
                "registration_id": c.id,
                "certificate_image": request.build_absolute_uri(c.certificate_image.url)
                if c.certificate_image
                else None,
                "opportunity__title_en": c.opportunity.title_en,
                "opportunity__title_ar": c.opportunity.title_ar,
            }
            for c in certificates_qs
        ]

        return CustomResponse(
            message_en="Certificates retrieved successfully.",
            message_ar="تم استرجاع الشهادات بنجاح.",
            data=certificates,
            status_code=status.HTTP_200_OK,
        )


class QRCodeDownloadView(APIView):
    # permission_classes = [AllowAny]

    def get(self, request, *args, **kwargs):
        volunteer_id = request.GET.get("volunteer_id")

        if not volunteer_id:
            return JsonResponse({"error": "Missing Volunteer ID"}, status=400)

        try:
            obj = VolunteerProfile.objects.get(id=volunteer_id)
        except VolunteerProfile.DoesNotExist:
            return JsonResponse({"error": "Volunteer profile not found"}, status=404)

        qr_path = obj.qr_code.name

        # if not default_storage.exists(image_path):
        #     print(f"File does not exist at: {image_path}")
        #     return JsonResponse({"error": "Image file not found"}, status=404)

        # Open the file from storage
        file = default_storage.open(qr_path, "rb")
        content_type, _ = guess_type(qr_path)
        if not content_type:
            content_type = "application/octet-stream"

        # Create response with Content-Disposition: attachment
        response = HttpResponse(file, content_type=content_type)
        filename = qr_path.split("/")[-1]  # Extract filename
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response


class VolunteerDetailView(generics.RetrieveAPIView):
    serializer_class = VolunteerDetailViewSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = CustomPagination

    def get_object(self):
        # Ensure user is a volunteer
        if not hasattr(self.request.user, "volunteer_profile"):
            raise ValidationError(
                {
                    "error": {
                        "en": "Only volunteers can access this endpoint",
                        "ar": "يمكن للمتطوعين فقط الوصول إلى هذه النقطة",
                    }
                }
            )
        return self.request.user.volunteer_profile

    def get(self, request, *args, **kwargs):
        try:
            instance = self.get_object()
            serializer = self.get_serializer(instance)
            # If download=true, get PDF URL and return in response
            if request.query_params.get("download") == "true":
                pdf_response = serializer.get_opportunities(instance)
                if "pdf_url" in pdf_response:
                    return CustomResponse(
                        message_en="PDF generated successfully.",
                        message_ar="تم إنشاء ملف PDF بنجاح.",
                        data=pdf_response,
                        status_code=status.HTTP_200_OK,
                    )
                elif "error" in pdf_response:
                    return CustomResponse(
                        message_en="Error generating PDF",
                        message_ar="خطأ في إنشاء ملف PDF",
                        errors={
                            "error": {"en": pdf_response["error"], "ar": pdf_response["error"]}
                        },
                        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    )

            # Otherwise, return normal JSON response
            return CustomResponse(
                message_en="Volunteer details retrieved successfully.",
                message_ar="تم استرجاع تفاصيل المتطوع بنجاح.",
                data=serializer.data,
                status_code=status.HTTP_200_OK,
            )
        except ValidationError as e:
            return CustomResponse(
                message_en="Error retrieving volunteer details",
                message_ar="خطأ في استرجاع تفاصيل المتطوع",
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

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["paginator"] = self.pagination_class()
        return context


class AllVolunteersListView(generics.ListAPIView):
    """
    API to list all volunteers (not deleted, not banned, verified) with pagination.
    Any authenticated user can access.
    """

    serializer_class = VolunteerProfileWithUserSerializer
    pagination_class = CustomPagination

    def get_queryset(self):
        queryset = (
            VolunteerProfile.objects.filter(
                is_deleted=False,
                is_verified=True,
                user__is_banned=False,
                user__user_type="volunteer",
            )
            .select_related("user")
            .order_by("-current_year_hours")
        )

        # Exclude the requesting user if they are a volunteer
        user = self.request.user
        if hasattr(user, "volunteer_profile"):
            queryset = queryset.exclude(user=user)

        # Exclude volunteers already in ScanPermission for the given opportunity or event
        opportunity_id = self.request.query_params.get("opportunity_id")
        event_id = self.request.query_params.get("event_id")
        scan_permission_filter = {}
        if opportunity_id:
            scan_permission_filter["opportunity_id"] = opportunity_id
        if event_id:
            scan_permission_filter["event_id"] = event_id
        if scan_permission_filter:
            scan_user_ids = ScanPermission.objects.filter(
                is_allowed=True, **scan_permission_filter
            ).values_list("user_id", flat=True)
            queryset = queryset.exclude(user_id__in=scan_user_ids)

        search = self.request.query_params.get("search", "").strip()
        if search:
            queryset = queryset.annotate(
                full_name=Concat(
                    "user__first_name", Value(" "), "user__last_name", output_field=CharField()
                )
            ).filter(Q(user__email__icontains=search) | Q(full_name__icontains=search))
        return queryset

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)
        serializer = (
            self.get_serializer(page, many=True)
            if page is not None
            else self.get_serializer(queryset, many=True)
        )
        data = serializer.data
        if page is not None:
            return self.get_paginated_response(data)
        return CustomResponse(
            data=data,
            message_en="Volunteers retrieved successfully.",
            message_ar="تم استرجاع المتطوعين بنجاح.",
            status_code=200,
        )
