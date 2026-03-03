from __future__ import annotations

import os
import uuid
from datetime import date
from datetime import datetime
from datetime import timedelta
from io import BytesIO
from mimetypes import guess_type

import openpyxl
from datetime import datetime
from django.conf import settings
from django.core.exceptions import ObjectDoesNotExist
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db import models
from django.db import transaction
from django.db.models import Case
from django.db.models import CharField
from django.db.models import Count
from django.db.models import F
from django.db.models import IntegerField
from django.db.models import OuterRef
from django.db.models import Q
from django.db.models import Subquery
from django.db.models import Sum
from django.db.models import Value
from django.db.models import When
from django.db.models.functions import Concat
from django.http import HttpResponse
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.shortcuts import render
from django.utils import timezone
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import generics
from rest_framework import permissions
from rest_framework import status
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from .constants import DeletionStatusChoices
from .constants import NationalityChoices
from .constants import OpportunityStatusChoices
from .models import FeedbackLike
from .models import LearnServeOpportunity
from .models import LearnServeOpportunityAssignment
from .models import LearnServeOpportunityRegistration
from .models import LearnServeOpportuntiyTimeSlot
from .models import OpportunityFeedback
from .models import OpportunityImage
from .models import ScanPermission
from .models import VolunteerOpportunity
from .models import VolunteerOpportunityAssignment
from .models import VolunteerOpportunityAttendance
from .models import VolunteerOpportunityRegistration
from .models import VolunteerOpportunityRole
from .models import VolunteerOpportunityTeam
from .serializers import calculate_age
from .serializers import CustomUserSerializer
from .serializers import FeedbackLikeSerializer
from .serializers import fetch_location_from_google_api
from .serializers import LearnServeOpportunityListRegistrationSerializer
from .serializers import LearnServeOpportunityRegistrationSerializer
from .serializers import LearnServeOpportunitySerializer
from .serializers import LearnServeOpportunityTimeSlotSerializer
from .serializers import LearnServeUnregisterSerializer
from .serializers import OpportunityFeedbackSerializer
from .serializers import ScanPermissionBulkSerializer
from .serializers import UpdateAttendanceSerializer
from .serializers import VolunteerOpportunityAttendanceSerializer
from .serializers import VolunteerOpportunityRegistrationSerializer
from .serializers import VolunteerOpportunityRoleSerializer
from .serializers import VolunteerOpportunitySerializer
from .serializers import VolunteerOpportunityTeamSerializer
from apps.authentication.models import CustomUser as User
from apps.authentication.tasks import send_dynamic_email
from apps.authentication.utils import send_admin_notification_email
from apps.base.models import MasterChoice
from apps.base.paginator import CustomPagination
from apps.base.response import CustomResponse
from apps.base.utils import format_datetime_for_locale
from apps.event.models import Event
from apps.event.models import EventOpportunityAttendance
from apps.event.models import EventRegistration
from apps.event.serializers import EventSerializer
from apps.notification.utils import create_notification_for_users
from apps.notification.utils import send_admin_notification
from apps.organizationprofile.constants import OrganizationStatusChoices
from apps.volunteerprofile.models import VolunteerProfile
from apps.volunteerprofile.models import VolunteerStatistics
from apps.volunteerprofile.serializers import VolunteerProfileWithUserSerializer
from apps.volunteerprofile.tasks import sync_user_task


class LearnServeOpportunityViewSet(viewsets.ModelViewSet):
    """
    A viewset for viewing and editing LearnServeOpportunity instances.
    """

    serializer_class = LearnServeOpportunitySerializer
    queryset = LearnServeOpportunity.objects.all()
    permission_classes = [permissions.AllowAny]
    pagination_class = CustomPagination

    def get_queryset(self):
        """
        Optionally restricts the returned opportunities by query parameters and authentication:
        - If authenticated, filter by created_by=user and apply query params.
        - If not authenticated, return all opportunities with query params applied.
        """
        # Base filter: not deleted
        queryset = self.queryset.filter(is_deleted=False)

        # Approval status logic:
        # - Approved items are visible to everyone
        # - Pending/Rejected items are ONLY visible to their creator
        if self.request.user.is_authenticated:
            queryset = queryset.filter(
                Q(approval_status="approved") | Q(created_by=self.request.user)
            )
        else:
            queryset = queryset.filter(approval_status="approved")

        # Apply filters
        start_date = self.request.query_params.get("start_date")
        end_date = self.request.query_params.get("end_date")
        opportunity_type = self.request.query_params.get("type")
        learning_type = self.request.query_params.get("learning_type")  # noqa
        tags = self.request.query_params.getlist("tags")
        match_my_interests = self.request.query_params.get("match_my_interest")
        search = self.request.query_params.get("search")
        location = self.request.query_params.get("location")
        gender = self.request.query_params.get("gender")
        min_age = self.request.query_params.get("min_age")
        max_age = self.request.query_params.get("max_age")
        nationality = self.request.query_params.get("opportunity_nationality")
        format = self.request.query_params.get("format_type")  # noqa
        in_person = self.request.query_params.get("in_person")
        online = self.request.query_params.get("online")
        opportunity_status = self.request.query_params.get("status")

        if opportunity_type:
            opportunity = MasterChoice.objects.get(
                id=opportunity_type, choice_type__name="filter-type"
            ).value_en
            if opportunity == "Volunteer":
                return queryset.none()
            else:
                queryset = queryset.filter(_learning_type__value_en=opportunity)

        # Apply search filter
        if search:
            queryset = queryset.filter(
                Q(title_en__icontains=search) | Q(title_ar__icontains=search)
            )

        # Date filters
        if start_date:
            queryset = queryset.filter(start_date__gte=start_date)
        if end_date:
            queryset = queryset.filter(end_date__lte=end_date)

        # Learning type filter - filter based on _learning_type field
        # if learning_type:
        #     queryset = queryset.filter(_learning_type=learning_type)
        # # For backward compatibility, also support 'type' parameter
        # elif opportunity_type:
        #     queryset = queryset.filter(_learning_type=opportunity_type)

        # Format filter for in-person or online
        # If both in_person and online are provided, bypass the format filter (show all)
        if in_person and online:
            pass  # No format filtering when both are requested
        elif in_person:
            queryset = queryset.filter(_format__value_en="IN PERSON")
        elif online:
            queryset = queryset.filter(_format__value_en="ONLINE")

        # Tags/Interests filter
        if tags:
            tag_query = Q()
            for tag in tags:
                tag_query |= Q(_interests__value_en__icontains=tag) | Q(
                    _interests__value_ar__icontains=tag
                )
            queryset = queryset.filter(tag_query).distinct()

        # Location filter - search both English and Arabic locations
        if location:
            queryset = queryset.filter(
                Q(location_en__icontains=location) | Q(location_ar__icontains=location)
            )

        # Gender filter
        if gender and gender != "all":
            try:
                # Try to convert to integer as it's likely a foreign key ID
                gender_id = int(gender)
                queryset = queryset.filter(_gender_id=gender_id)
            except (ValueError, TypeError):
                # If not a valid integer, don't apply the filter
                pass

        # Age range filter
        if min_age:
            queryset = queryset.filter(from_age__gte=int(min_age))
        if max_age:
            queryset = queryset.filter(to_age__lte=int(max_age))

        # Nationality filter
        if nationality:
            if nationality == NationalityChoices.KUWAITIS:
                queryset = queryset.filter(is_kuwaitis=True)
            else:
                queryset = queryset.filter(is_kuwaitis=False)

        # Match my interests filter - Apply when user is authenticated with proper mapping for Learn & Share
        if match_my_interests and match_my_interests.lower() in ["true"]:
            if self.request.user.is_authenticated:
                try:
                    user_interests = self.request.user._interests.all()
                    if user_interests:
                        # Get dynamic mapped interests for Learn & Share from MasterChoice relations
                        related_tags = MasterChoice.objects.filter(
                            related_tags__in=user_interests,
                            choice_type__name="learnserve_opportunity_interest",
                        ).distinct()

                        # Filter the queryset if we have mapped interests
                        if related_tags.exists():
                            queryset = queryset.filter(_interests__in=related_tags).distinct()
                        else:
                            # If no interests are mapped for Learn & Share type, return empty queryset
                            queryset = queryset.none()
                    else:
                        # If the user has no interests, return an empty queryset
                        queryset = queryset.none()
                except Exception as e:  # noqa
                    import traceback

                    print(f"Error in LearnServe interest filtering: {str(e)}")
                    traceback.print_exc()

        if opportunity_status:
            if opportunity_status in [
                choice[0] for choice in OpportunityStatusChoices.choices
            ]:
                queryset = queryset.filter(opportunity_status=opportunity_status)
            else:
                return CustomResponse(
                    message_en=f"Invalid status value: {opportunity_status}. Valid options are: {', '.join([choice[0] for choice in OpportunityStatusChoices.choices])}",
                    message_ar=f"قيمة الحالة غير صالحة: {opportunity_status}. الخيارات الصالحة هي: {', '.join([choice[0] for choice in OpportunityStatusChoices.choices])}",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

        # Multi-tier ordering logic with registration capacity consideration:
        # We need to ensure that "Closed" (past due date) and "Full" are pushed down.
        # Priority 1: Upcoming + Not Full (has available slots) + Not Closed
        # Priority 2: In-Progress + Not Full + Not Closed
        # Priority 3: Full (Upcoming or In-Progress, but not closed)
        # Priority 4: Ended/Completed OR Past Due Date (Closed)

        # Subquery to count current registrations for each opportunity
        registration_count = (
            LearnServeOpportunityRegistration.objects.filter(
                opportunity=OuterRef("pk"), is_deleted=False
            )
            .values("opportunity")
            .annotate(count=Count("id"))
            .values("count")
        )

        current_date_time = timezone.now()

        queryset = queryset.annotate(
            current_registrations=Subquery(registration_count),
            # Determine if opportunity is full
            is_full=Case(
                When(
                    Q(participants_needed__gt=0)
                    & Q(current_registrations__gte=F("participants_needed")),
                    then=Value(True),
                ),
                default=Value(False),
                output_field=models.BooleanField(),
            ),
            # Determine if opportunity is closed based on due_date
            is_closed=Case(
                When(
                    Q(due_date__lt=current_date_time) | Q(opportunity_status=OpportunityStatusChoices.COMPLETED),
                    then=Value(True)
                ),
                default=Value(False),
                output_field=models.BooleanField(),
            ),
            # Complex priority calculation
            status_priority=Case(
                # Priority 1: Upcoming + Not Full + Not Closed
                When(
                    Q(opportunity_status=OpportunityStatusChoices.UPCOMING)
                    & Q(is_full=False)
                    & Q(is_closed=False),
                    then=Value(1),
                ),
                # Priority 2: In-Progress + Not Full + Not Closed
                When(
                    Q(opportunity_status=OpportunityStatusChoices.INPROGRESS)
                    & Q(is_full=False)
                    & Q(is_closed=False),
                    then=Value(2),
                ),
                # Priority 3: Full (But not closed)
                When(
                    Q(is_full=True)
                    & Q(is_closed=False),
                    then=Value(3),
                ),
                # Priority 4: Closed or Completed
                When(
                    Q(is_closed=True),
                    then=Value(4),
                ),
                # Default priority 5 for any other status
                default=Value(5),
                output_field=IntegerField(),
            ),
        ).order_by(
            "status_priority",  # First by status priority
            Case(
                # For ended/closed opportunities (priority 4), sort by end_date DESC
                When(status_priority=4, then=F("end_date")),
                default=Value(None),
            ).desc(nulls_last=True),
            "start_date",  # Then by start_date for other statuses
        )

        # check user nationality if it is not kuwaitis then dont show kuwaiti opportunities also check thaat user is not the creator of the opportunity
        # if self.request.user.is_authenticated and hasattr(self.request.user, "volunteer_profile"):
        #         if self.request.user.nationality != NationalityChoices.KUWAITIS:
        #             queryset = queryset.filter(is_kuwaitis=False).distinct()

        # if self.request.user.is_authenticated:
        #     if self.request.user.nationality == NationalityChoices.KUWAITIS:
        #         # Kuwaiti users see all
        #         pass
        #     else:
        #         # If non-Kuwaiti, they can see:
        #         # - opportunities with is_kuwaitis=False
        #         # - OR opportunities they created
        #         queryset = queryset.filter(
        #             Q(is_kuwaitis=False) | Q(created_by=self.request.user)
        #         ).distinct()
        # else:
        #     # Not authenticated — can only see non-Kuwaiti
        #     queryset = queryset.filter(is_kuwaitis=False).distinct()

        return queryset

    def perform_create(self, serializer):
        """
        Set the created_by field to the current user during creation.
        """
        latitude = self.request.data.get("latitude")
        longitude = self.request.data.get("longitude")
        if latitude and longitude:
            location_en, location_ar = fetch_location_from_google_api(latitude, longitude)
            serializer.save(
                created_by=self.request.user,
                location_en=location_en,
                location_ar=location_ar,
            )
        else:
            serializer.save(created_by=self.request.user)

    def perform_update(self, serializer):
        """
        Ensure only the creator or staff can update the opportunity.
        """
        latitude = self.request.data.get("latitude")
        longitude = self.request.data.get("longitude")
        if latitude and longitude:
            location_en, location_ar = fetch_location_from_google_api(latitude, longitude)
            serializer.save(location_en=location_en, location_ar=location_ar)
        else:
            serializer.save()

    def perform_destroy(self, instance):
        """
        Ensure only the creator or staff can delete the opportunity.
        """
        if instance.created_by != self.request.user and not self.request.user.is_staff:
            raise ValidationError(
                {
                    "permission": {
                        "en": "You do not have permission to delete this opportunity.",
                        "ar": "ليس لديك صلاحية لحذف هذه الفرصة.",
                    }
                }
            )
        instance.delete()
        if self.request.user.user_type == "volunteer":
            self.request.user.volunteer_profile.opportunities_organized -= 1
            self.request.user.volunteer_profile.save()

            # Use the opportunity start date if available to scope the stat row
            event_date = getattr(instance, "start_date", None) or timezone.now().date()
            stats, created = VolunteerStatistics.objects.get_or_create(
                user=self.request.user,
                year=event_date.year,
                month=event_date.month,
                defaults={"opportunities_organized": 0},
            )
            if not created:
                stats.opportunities_organized -= 1
                stats.save()

    def list(self, request, *args, **kwargs):
        """
        Custom list method to return all opportunities, with pagination.
        """
        try:
            queryset = self.filter_queryset(self.get_queryset())
            page = self.paginate_queryset(queryset)
            if page is not None:
                serializer = self.get_serializer(page, many=True)
                return self.get_paginated_response(serializer.data)

            serializer = self.get_serializer(queryset, many=True)
            return CustomResponse(
                data=serializer.data,
                message_en="Opportunities retrieved successfully",
                message_ar="تم استرداد الفرص بنجاح",
                status_code=status.HTTP_200_OK,
            )
        except ValidationError as e:
            return CustomResponse(
                data=None,
                message_en="Validation error occurred.",
                message_ar="حدث خطأ في التحقق.",
                status_code=status.HTTP_400_BAD_REQUEST,
                errors=e.detail,
            )
        except Exception as e:
            return CustomResponse(
                data=None,
                message_en="An unexpected error occurred.",
                message_ar="حدث خطأ غير متوقع.",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                errors={"error": {"en": str(e), "ar": str(e)}},
            )

    def retrieve(self, request, *args, **kwargs):
        """
        Custom retrieve method to match your desired response format.
        """
        try:
            instance = self.get_object()
            serializer = self.get_serializer(instance)
            return CustomResponse(
                data=serializer.data,
                message_en="Opportunity retrieved successfully",
                message_ar="تم استرداد الفرصة بنجاح",
                status_code=status.HTTP_200_OK,
            )
        except ValidationError as e:
            return CustomResponse(
                data=None,
                message_en="Validation error occurred.",
                message_ar="حدث خطأ في التحقق.",
                status_code=status.HTTP_400_BAD_REQUEST,
                errors=e.detail,
            )
        except Exception as e:
            return CustomResponse(
                data=None,
                message_en="Opportunity Not Found",
                message_ar="الفرصة غير موجودة",
                status_code=status.HTTP_404_NOT_FOUND,
                errors={"error": {"en": str(e), "ar": str(e)}},
            )
        except Exception as e:
            return CustomResponse(
                data=None,
                message_en="An unexpected error occurred.",
                message_ar="حدث خطأ غير متوقع.",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                errors={"error": {"en": str(e), "ar": str(e)}},
            )

    def create(self, request, *args, **kwargs):
        """
        Custom create method using CustomResponse.
        """
        serializer = self.get_serializer(data=request.data, context={"request": request})
        try:
            serializer.is_valid(raise_exception=True)
            self.perform_create(serializer)
            return CustomResponse(
                data=serializer.data,
                message_en="Opportunity created successfully",
                message_ar="تم إنشاء الفرصة بنجاح",
                status_code=status.HTTP_201_CREATED,
            )
        except ValidationError as e:
            return CustomResponse(
                data=None,
                message_en="Validation error occurred.",
                message_ar="حدث خطأ في التحقق.",
                status_code=status.HTTP_400_BAD_REQUEST,
                errors=e.detail,
            )
        except Exception as e:
            return CustomResponse(
                data=None,
                message_en="An unexpected error occurred.",
                message_ar="حدث خطأ غير متوقع.",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                errors={"error": {"en": str(e), "ar": str(e)}},
            )

    def update(self, request, *args, **kwargs):
        """
        Custom update method using CustomResponse.
        """
        partial = kwargs.pop("partial", False)
        try:
            instance = self.get_object()
            serializer = self.get_serializer(
                instance, data=request.data, partial=partial, context={"request": request}
            )
            serializer.is_valid(raise_exception=True)

            # Check for meaningful updates (exclude image-only updates)
            updated_fields = []
            ignored_fields = [
                "license_image",
                "opportunity_images",
                "opportunity_sponsor_images",
            ]

            for field_name, new_value in serializer.validated_data.items():
                # Skip ignored fields
                if field_name in ignored_fields:
                    continue

                # Get model field name using serializer source
                field = serializer.fields.get(field_name)
                source = field.source if field and field.source else field_name

                # Skip if source is nested or not on instance
                if "." in source or not hasattr(instance, source):
                    continue

                old_value = getattr(instance, source)

                # Handle ManyToMany/Manager
                if hasattr(old_value, "all"):
                    # Compare sets of IDs
                    old_ids = set(old_value.values_list("id", flat=True))
                    new_ids = set()
                    if isinstance(new_value, list):
                        for item in new_value:
                            if hasattr(item, "id"):
                                new_ids.add(item.id)
                            else:
                                new_ids.add(item)

                    if old_ids != new_ids:
                        updated_fields.append(field_name)
                # Standard comparison
                elif new_value != old_value:
                    updated_fields.append(field_name)

            self.perform_update(serializer)

            # Send notifications ONLY if meaningful fields actually changed
            if updated_fields:
                # Get all registered users for this opportunity
                registered_users = LearnServeOpportunityRegistration.objects.filter(
                    opportunity=instance
                ).select_related("user")

                # Send notifications and emails to each registered user
                for registration in registered_users:
                    user = registration.user

                    # Prepare email content
                    context = {
                        "user": user,
                        "opportunity": instance,
                        "updated_fields": updated_fields,
                    }
                    send_dynamic_email(
                        template_name="learn_serve_update_notification",
                        user=user,
                        context=context,
                    )
                    # IMPORTANT_OPPORTUNITY_UPDATE
                    # Create notification
                    notification_title_en = f"Important update for '{instance.title_en}' on {timezone.now().strftime('%B %d, %Y')}"
                    notification_title_ar = f"تحديث مهم لفرصة '{instance.title_ar}' في {timezone.now().strftime('%d/%m/%Y')}"
                    notification_message_en = f"The organizer has made important updates to '{instance.title_en}'. Please check the opportunity details to see the latest information that may affect your participation."
                    notification_message_ar = f"قام المنظم بإجراء تحديثات مهمة على '{instance.title_ar}'. يرجى التحقق من تفاصيل الفرصة للاطلاع على أحدث المعلومات التي قد تؤثر على مشاركتك."

                    # Create notification for the user
                    create_notification_for_users(
                        title_en=notification_title_en,
                        title_ar=notification_title_ar,
                        message_en=notification_message_en,
                        message_ar=notification_message_ar,
                        user_ids=[user.id],
                    )

            return CustomResponse(
                data=serializer.data,
                message_en="Opportunity updated successfully",
                message_ar="تم تحديث الفرصة بنجاح",
                status_code=status.HTTP_200_OK,
            )
        except ValidationError as e:
            return CustomResponse(
                data=None,
                message_en="Validation error occurred.",
                message_ar="حدث خطأ في التحقق.",
                status_code=status.HTTP_400_BAD_REQUEST,
                errors=e.detail,
            )
        except Exception as e:
            return CustomResponse(
                data=None,
                message_en="An unexpected error occurred.",
                message_ar="حدث خطأ غير متوقع.",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                errors={"error": {"en": str(e), "ar": str(e)}},
            )

    def destroy(self, request, *args, **kwargs):
        """
        Custom destroy method using CustomResponse.
        """
        try:
            instance = self.get_object()
            self.perform_destroy(instance)
            return CustomResponse(
                data=None,
                message_en="Opportunity deleted successfully",
                message_ar="تم حذف الفرصة بنجاح",
                status_code=status.HTTP_204_NO_CONTENT,
            )
        except ValidationError as e:
            return CustomResponse(
                data=None,
                message_en="Validation error occurred.",
                message_ar="حدث خطأ في التحقق.",
                status_code=status.HTTP_400_BAD_REQUEST,
                errors=e.detail,
            )
        except Exception as e:
            return CustomResponse(
                data=None,
                message_en="An unexpected error occurred.",
                message_ar="حدث خطأ غير متوقع.",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                errors={"error": {"en": str(e), "ar": str(e)}},
            )

    @action(detail=False, methods=["get"], permission_classes=[permissions.IsAuthenticated])
    def my_opportunities(self, request):
        """
        Custom action to get all opportunities created by the current user.
        """
        try:
            queryset = self.queryset.filter(created_by=request.user)
            page = self.paginate_queryset(queryset)
            if page is not None:
                serializer = self.get_serializer(page, many=True)
                return self.get_paginated_response(serializer.data)

            serializer = self.get_serializer(queryset, many=True)
            return CustomResponse(
                data=serializer.data,
                message_en="Your opportunities retrieved successfully",
                message_ar="تم استرداد فرصك بنجاح",
                status_code=status.HTTP_200_OK,
            )
        except ValidationError as e:
            return CustomResponse(
                data=None,
                message_en="Validation error occurred.",
                message_ar="حدث خطأ في التحقق.",
                status_code=status.HTTP_400_BAD_REQUEST,
                errors=e.detail,
            )
        except Exception as e:
            return CustomResponse(
                data=None,
                message_en="An unexpected error occurred.",
                message_ar="حدث خطأ غير متوقع.",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                errors={"error": {"en": str(e), "ar": str(e)}},
            )

    @action(detail=True, methods=["patch"], permission_classes=[permissions.IsAuthenticated])
    def update_images(self, request, pk=None):
        """
        Custom action to update only opportunity images after completion.
        This bypasses time conflict validation since it's only for image updates.
        """
        try:
            instance = self.get_object()

            # Verify the user is the creator
            if instance.created_by != request.user:
                return CustomResponse(
                    data=None,
                    message_en="Only the creator of this opportunity can update images.",
                    message_ar="فقط منشئ هذه الفرصة يمكنه تحديث الصور.",
                    status_code=status.HTTP_403_FORBIDDEN,
                )

            # Import here to avoid circular imports
            from .models import OpportunityImage

            # Handle new image uploads
            for key in request.FILES:
                if key.startswith("opportunity_images_") or key.startswith(
                    "new_opportunity_images_"
                ):
                    OpportunityImage.objects.create(
                        learn_serve_opportunity=instance,
                        image=request.FILES[key],
                        is_after_completed=True,  # Mark as after completion
                    )

            # Handle existing image updates if provided
            existing_image_ids = request.POST.getlist("existing_image_ids", [])
            if existing_image_ids:
                new_images = OpportunityImage.objects.filter(
                    id__in=existing_image_ids,
                )
                for image in new_images:
                    image.learn_serve_opportunity = instance
                    image.save()

            # Return updated serializer data
            serializer = self.get_serializer(instance)
            return CustomResponse(
                data=serializer.data,
                message_en="Opportunity images updated successfully",
                message_ar="تم تحديث صور الفرصة بنجاح",
                status_code=status.HTTP_200_OK,
            )

        except ValidationError as e:
            return CustomResponse(
                data=None,
                message_en="Validation error occurred.",
                message_ar="حدث خطأ في التحقق.",
                status_code=status.HTTP_400_BAD_REQUEST,
                errors=e.detail,
            )
        except Exception as e:
            return CustomResponse(
                data=None,
                message_en="An unexpected error occurred.",
                message_ar="حدث خطأ غير متوقع.",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                errors={"error": {"en": str(e), "ar": str(e)}},
            )


# List opportunities with filtering and pagination
class ListOpportunities(APIView):
    permission_classes = [AllowAny]
    pagination_class = CustomPagination

    def get(self, request):
        opportunities = VolunteerOpportunity.objects.filter(
            is_public=True, approval_status="approved", is_deleted=False
        ).order_by("due_date")

        opportunity_type = self.request.query_params.get("type")

        # Debug original queryset size
        if opportunity_type:
            opportunity = MasterChoice.objects.get(
                id=opportunity_type, choice_type__name="filter-type"
            ).value_en
            if opportunity != "Volunteer":
                opportunities = opportunities.none()
                return CustomResponse(
                    data=[],
                    message_en=f"No opportunities available for type: {opportunity}",
                    message_ar=f"لا توجد فرص متاحة لنوع: {opportunity}",
                    status_code=status.HTTP_200_OK,
                )

        # Apply filters
        search = request.query_params.get("search")
        start_date = request.query_params.get("start_date")
        end_date = request.query_params.get("end_date")
        if search:
            opportunities = opportunities.filter(
                Q(title_en__icontains=search) | Q(title_ar__icontains=search)
            )
        if start_date:
            opportunities = opportunities.filter(start_date__gte=start_date)
        if end_date:
            opportunities = opportunities.filter(end_date__lte=end_date)

        min_hours = request.query_params.get("min_hours")
        max_hours = request.query_params.get("max_hours")
        if min_hours:
            opportunities = opportunities.filter(volunteer_hours_per_day__gte=float(min_hours))
        if max_hours:
            opportunities = opportunities.filter(volunteer_hours_per_day__lte=float(max_hours))

        tags = request.query_params.getlist("tags")
        if tags:
            query = Q()
            for tag in tags:
                # Create OR condition for both English and Arabic values
                tag_query = Q(_interests__value_en__icontains=tag) | Q(
                    _interests__value_ar__icontains=tag
                )
                query |= tag_query
            opportunities = opportunities.filter(query).distinct()

        # Location filter - search both English and Arabic locations
        location = request.query_params.get("location")
        if location:
            opportunities = opportunities.filter(
                Q(location_en__icontains=location) | Q(location_ar__icontains=location)
            )

        # Gender filter (corrected to handle foreign key properly)
        gender = request.query_params.get("gender")
        if gender and gender != "all":
            try:
                # Try to convert to integer as it's likely a foreign key ID
                gender_id = int(gender)
                opportunities = opportunities.filter(_gender_id=gender_id)
            except (ValueError, TypeError):
                # If not a valid integer, don't apply the filter
                pass

        # Age range filter
        min_age = request.query_params.get("min_age")
        max_age = request.query_params.get("max_age")
        if min_age:
            opportunities = opportunities.filter(from_age__gte=int(min_age))
        if max_age:
            opportunities = opportunities.filter(to_age__lte=int(max_age))

        # Nationality filter (corrected field name)
        nationality = request.query_params.get("opportunity_nationality")
        if nationality:
            if nationality == "kuwaitis":
                opportunities = opportunities.filter(is_kuwaitis=True)
            elif nationality == "non-kuwaitis":
                opportunities = opportunities.filter(is_kuwaitis=False)

        # Relief filter
        is_relief = request.query_params.get("is_relief")
        if is_relief is not None:
            is_relief_bool = is_relief.lower() in ["true", "false"]
            opportunities = opportunities.filter(is_relief=is_relief_bool)

        # Urgent filter (corrected field name)
        urgent = request.query_params.get("is_urgent")
        if urgent is not None:
            urgent_bool = urgent.lower() in ["true", "false"]
            opportunities = opportunities.filter(is_urgent=urgent_bool)

        # Special needs filter (corrected field name)
        special_needs = request.query_params.get("is_supports_disabled")
        if special_needs is not None:
            special_needs_bool = special_needs.lower() in ["true", "false"]
            opportunities = opportunities.filter(is_supports_disabled=special_needs_bool)

        # Match my interests filter - Fixed with proper mapping for Volunteer opportunities
        match_my_interests = request.query_params.get("match_my_interest")

        # First check if the parameter exists and is true
        if match_my_interests and match_my_interests.lower() in ["true"]:
            if request.user.is_authenticated:
                try:
                    user_interests = request.user._interests.all()
                    if user_interests:
                        # Get dynamic mapped interests for Volunteer from MasterChoice relations
                        related_tags = MasterChoice.objects.filter(
                            related_tags__in=user_interests,
                            choice_type__name="volunteer_opportunity_interest",
                        ).distinct()

                        # Filter the queryset if we have mapped interests
                        if related_tags.exists():
                            opportunities = opportunities.filter(
                                _interests__in=related_tags
                            ).distinct()
                        else:
                            # If no interests are mapped for Volunteer type, return empty queryset
                            opportunities = opportunities.none()
                    else:
                        # If the user has no interests, return an empty queryset
                        opportunities = opportunities.none()
                except Exception as e:  # noqa
                    import traceback

                    print(f"Error in interest filtering: {str(e)}")
                    traceback.print_exc()

        # Status filter (existing but moved here for better organization)
        opportunity_status = request.query_params.get("status")
        if opportunity_status:
            if opportunity_status in [
                choice[0] for choice in OpportunityStatusChoices.choices
            ]:
                opportunities = opportunities.filter(opportunity_status=opportunity_status)
            else:
                return CustomResponse(
                    message_en=f"Invalid status value: {opportunity_status}. Valid options are: {', '.join([choice[0] for choice in OpportunityStatusChoices.choices])}",
                    message_ar=f"قيمة الحالة غير صالحة: {opportunity_status}. الخيارات الصالحة هي: {', '.join([choice[0] for choice in OpportunityStatusChoices.choices])}",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

        # if request.user.is_authenticated:
        #     if request.user.nationality == NationalityChoices.KUWAITIS:
        #         # Kuwaiti users see all
        #         pass
        #     else:
        #         # If non-Kuwaiti, they can see:
        #         # - opportunities with is_kuwaitis=False
        #         # - OR opportunities they created
        #         opportunities = opportunities.filter(
        #             Q(is_kuwaitis=False) | Q(created_by=request.user)
        #         ).distinct()
        # else:
        #     # Not authenticated — can only see non-Kuwaiti
        #     opportunities = opportunities.filter(is_kuwaitis=False).distinct()

        # Multi-tier ordering logic with registration capacity consideration:
        # We need to ensure that "Closed" (past due date) and "Full" are pushed down.
        # Priority 0: Urgent + Upcoming + Not Full (has available slots)
        # Priority 1: Upcoming + Not Full (has available slots)
        # Priority 2: In-Progress + Not Full
        # Priority 3: Full (Upcoming or In-Progress)
        # Priority 4: Ended/Completed OR Past Due Date (Closed)

        # Subquery to count current registrations for each opportunity
        registration_count = (
            VolunteerOpportunityRegistration.objects.filter(
                opportunity=OuterRef("pk"), is_deleted=False
            )
            .values("opportunity")
            .annotate(count=Count("id"))
            .values("count")
        )
        
        current_date_time = timezone.now()

        opportunities = opportunities.annotate(
            current_registrations=Subquery(registration_count),
            # Determine if opportunity is full
            is_full=Case(
                When(
                    Q(participants_needed__gt=0)
                    & Q(current_registrations__gte=F("participants_needed")),
                    then=Value(True),
                ),
                default=Value(False),
                output_field=models.BooleanField(),
            ),
            # Determine if opportunity is closed based on due_date
            is_closed=Case(
                When(
                    Q(due_date__lt=current_date_time) | Q(opportunity_status=OpportunityStatusChoices.COMPLETED),
                    then=Value(True)
                ),
                default=Value(False),
                output_field=models.BooleanField(),
            ),
            # Complex priority calculation
            status_priority=Case(
                # Priority 0: Urgent + Upcoming + Not Full + Not Closed
                When(
                    Q(is_urgent=True)
                    & Q(opportunity_status=OpportunityStatusChoices.UPCOMING)
                & Q(is_full=False)
                    & Q(is_closed=False),
                    then=Value(0),
                ),
                # Priority 1: Upcoming + Not Full + Not Closed
                When(
                    Q(opportunity_status=OpportunityStatusChoices.UPCOMING)
                    & Q(is_full=False)
                    & Q(is_closed=False),
                    then=Value(1),
                ),
                # Priority 2: In-Progress + Not Full + Not Closed
                When(
                    Q(opportunity_status=OpportunityStatusChoices.INPROGRESS)
                    & Q(is_full=False)
                    & Q(is_closed=False),
                    then=Value(2),
                ),
                # Priority 3: Full (But not closed)
                When(
                    Q(is_full=True)
                    & Q(is_closed=False),
                    then=Value(3),
                ),
                # Priority 4: Closed or Completed
                When(
                    Q(is_closed=True),
                    then=Value(4),
                ),
                # Default priority 5 for any other status
                default=Value(5),
                output_field=IntegerField(),
            ),
        ).order_by(
            "status_priority",  # First by status priority
            Case(
                # For ended/closed opportunities (priority 4), sort by end_date DESC
                When(status_priority=4, then=F("end_date")),
                default=Value(None),
            ).desc(nulls_last=True),
            "start_date",  # Then by start_date for other statuses
        )

        paginator = self.pagination_class()
        try:
            page = paginator.paginate_queryset(opportunities, request, view=self)
            serializer = VolunteerOpportunitySerializer(
                page, many=True, context={"request": request}
            )
            return paginator.get_paginated_response(serializer.data)
        except Exception as e:  # noqa
            return CustomResponse(
                data=serializer.data,
                message_en=f"Data retrieved successfully (pagination skipped due to: {str(e)})",
                message_ar=f"تم استرداد البيانات بنجاح (تم تخطي الترقيم بسبب: {str(e)})",
                status_code=status.HTTP_200_OK,
            )

class GetOpportunityDetails(APIView):
    permission_classes = [AllowAny]

    def get(self, request, opportunity_id):
        try:
            opportunity = VolunteerOpportunity.objects.get(id=opportunity_id)

            # Check visibility:
            # - Approved: Visible to everyone
            # - Pending/Rejected: Only visible to creator
            if opportunity.approval_status != "approved":
                if not request.user.is_authenticated or opportunity.created_by != request.user:
                    raise VolunteerOpportunity.DoesNotExist

            serializer = VolunteerOpportunitySerializer(
                opportunity, context={"request": request}
            )
            return CustomResponse(
                data=serializer.data,
                message_en="Opportunity details retrieved successfully",
                message_ar="تم استرداد تفاصيل الفرصة بنجاح",
                status_code=status.HTTP_200_OK,
            )

        except VolunteerOpportunity.DoesNotExist:
            return CustomResponse(
                message_en="Opportunity not found",
                message_ar="لم يتم العثور على الفرصة",
                status_code=status.HTTP_404_NOT_FOUND,
            )


class OpportunityViewSet(viewsets.ModelViewSet):
    serializer_class = VolunteerOpportunitySerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return VolunteerOpportunity.objects.filter(created_by=self.request.user)

    def perform_create(self, serializer):
        latitude = self.request.data.get("latitude")
        longitude = self.request.data.get("longitude")
        if latitude and longitude:
            location_en, location_ar = fetch_location_from_google_api(latitude, longitude)
            serializer.save(
                created_by=self.request.user,
                location_en=location_en,
                location_ar=location_ar,
            )
        else:
            serializer.save(created_by=self.request.user)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data, context={"request": request})
        try:
            serializer.is_valid(raise_exception=True)
            self.perform_create(serializer)
            return CustomResponse(
                data=serializer.data,
                message_en="Opportunity created successfully",
                message_ar="تم إنشاء الفرصة بنجاح",
                status_code=status.HTTP_201_CREATED,
            )
        except ValidationError as e:
            return CustomResponse(
                data=None,
                message_en="Validation error occurred.",
                message_ar="حدث خطأ في التحقق.",
                status_code=status.HTTP_400_BAD_REQUEST,
                errors=e.detail,
            )
        except Exception as e:
            return CustomResponse(
                data=None,
                message_en="An unexpected error occurred.",
                message_ar="حدث خطأ غير متوقع.",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                errors={"error": {"en": str(e), "ar": str(e)}},
            )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        latitude = self.request.data.get("latitude")
        longitude = self.request.data.get("longitude")

        serializer = self.get_serializer(
            instance, data=request.data, partial=partial, context={"request": request}
        )
        try:
            serializer.is_valid(raise_exception=True)
        except Exception:
            return CustomResponse(
                data=None,
                message_en="Failed to update opportunity.",
                message_ar="فشل في تحديث الفرصة.",
                status_code=status.HTTP_400_BAD_REQUEST,
                errors=serializer.errors,
            )

        # Check for meaningful updates (exclude image-only updates)
        updated_fields = []
        ignored_fields = ["license_image", "opportunity_images", "opportunity_sponsor_images"]

        for field_name, new_value in serializer.validated_data.items():
            # Skip ignored fields
            if field_name in ignored_fields:
                continue

            # Get model field name using serializer source
            field = serializer.fields.get(field_name)
            source = field.source if field and field.source else field_name

            # Skip if source is nested or not on instance
            if "." in source or not hasattr(instance, source):
                continue

            old_value = getattr(instance, source)

            # Handle ManyToMany/Manager
            if hasattr(old_value, "all"):
                # Compare sets of IDs
                old_ids = set(old_value.values_list("id", flat=True))
                new_ids = set()
                if isinstance(new_value, list):
                    for item in new_value:
                        if hasattr(item, "id"):
                            new_ids.add(item.id)
                        else:
                            new_ids.add(item)

                if old_ids != new_ids:
                    updated_fields.append(field_name)
            # Standard comparison
            elif new_value != old_value:
                updated_fields.append(field_name)
        try:
            if latitude and longitude:
                location_en, location_ar = fetch_location_from_google_api(latitude, longitude)
                serializer.save(location_en=location_en, location_ar=location_ar)
            else:
                serializer.save()

            # Send notifications ONLY if meaningful fields actually changed
            if updated_fields:
                # Get all registered users for this opportunity
                registered_users = VolunteerOpportunityRegistration.objects.filter(
                    opportunity=instance, is_deleted=False
                ).select_related("user")

                # Send notifications and emails to each registered user
                for registration in registered_users:
                    user = registration.user

                    # Prepare email content
                    context = {
                        "user": user,
                        "opportunity": instance,
                        "updated_fields": updated_fields,
                    }
                    send_dynamic_email(
                        template_name="opportunity_update_notification",
                        user=user,
                        context=context,
                    )
                    # IMPORTANT_OPPORTUNITY_UPDATE
                    # Create notification
                    notification_title_en = f"Important update for '{instance.title_en}' on {timezone.now().strftime('%B %d, %Y')}"
                    notification_title_ar = f"تحديث مهم لفرصة '{instance.title_ar}' في {timezone.now().strftime('%d/%m/%Y')}"
                    notification_message_en = f"The organizer has made important updates to '{instance.title_en}'. Please check the opportunity details to see the latest information that may affect your participation."
                    notification_message_ar = f"قام المنظم بإجراء تحديثات مهمة على '{instance.title_ar}'. يرجى التحقق من تفاصيل الفرصة للاطلاع على أحدث المعلومات التي قد تؤثر على مشاركتك."

                    # Create notification for the user
                    create_notification_for_users(
                        title_en=notification_title_en,
                        title_ar=notification_title_ar,
                        message_en=notification_message_en,
                        message_ar=notification_message_ar,
                        user_ids=[user.id],
                    )

        except Exception as e:
            return CustomResponse(
                data=None,
                message_en="Failed to update opportunity.",
                message_ar="فشل في تحديث الفرصة.",
                status_code=status.HTTP_400_BAD_REQUEST,
                errors=str(e),
            )
        return CustomResponse(
            data=serializer.data,
            message_en="Opportunity updated successfully",
            message_ar="تم تحديث الفرصة بنجاح",
            status_code=status.HTTP_200_OK,
        )

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        try:
            self.perform_destroy(instance)
            if request.user.user_type == "volunteer":
                request.user.volunteer_profile.opportunities_organized -= 1
                request.user.volunteer_profile.save()

                event_date = getattr(instance, "start_date", None) or timezone.now().date()
                stats, created = VolunteerStatistics.objects.get_or_create(
                    user=request.user,
                    year=event_date.year,
                    month=event_date.month,
                    defaults={"opportunities_organized": 0},
                )
                if not created:
                    stats.opportunities_organized -= 1
                    stats.save()
        except Exception as e:
            return CustomResponse(
                data=None,
                message_en="Failed to delete opportunity.",
                message_ar="فشل في حذف الفرصة.",
                status_code=status.HTTP_400_BAD_REQUEST,
                errors=str(e),
            )
        return CustomResponse(
            message_en="Opportunity deleted successfully",
            message_ar="تم حذف الفرصة بنجاح",
            status_code=status.HTTP_204_NO_CONTENT,
        )

    @action(detail=True, methods=["patch"], permission_classes=[permissions.IsAuthenticated])
    def update_images(self, request, pk=None):
        """
        Custom action to update only opportunity images after completion.
        This bypasses time conflict validation since it's only for image updates.
        """
        try:
            instance = self.get_object()

            # Verify the user is the creator
            if instance.created_by != request.user:
                return CustomResponse(
                    data=None,
                    message_en="Only the creator of this opportunity can update images.",
                    message_ar="فقط منشئ هذه الفرصة يمكنه تحديث الصور.",
                    status_code=status.HTTP_403_FORBIDDEN,
                )

            # Import here to avoid circular imports
            from .models import OpportunityImage

            # Handle new image uploads
            for key in request.FILES:
                if key.startswith("opportunity_images_") or key.startswith(
                    "new_opportunity_images_"
                ):
                    OpportunityImage.objects.create(
                        volunteer_opportunity=instance,
                        image=request.FILES[key],
                        is_after_completed=True,  # Mark as after completion
                    )

            # Handle existing image updates if provided
            existing_image_ids = request.POST.getlist("existing_image_ids", [])
            if existing_image_ids:
                new_images = OpportunityImage.objects.filter(
                    id__in=existing_image_ids,
                )
                for image in new_images:
                    image.volunteer_opportunity = instance
                    image.save()

            # Return updated serializer data
            serializer = self.get_serializer(instance)
            return CustomResponse(
                data=serializer.data,
                message_en="Opportunity images updated successfully",
                message_ar="تم تحديث صور الفرصة بنجاح",
                status_code=status.HTTP_200_OK,
            )

        except ValidationError as e:
            return CustomResponse(
                data=None,
                message_en="Validation error occurred.",
                message_ar="حدث خطأ في التحقق.",
                status_code=status.HTTP_400_BAD_REQUEST,
                errors=e.detail,
            )
        except Exception as e:
            return CustomResponse(
                data=None,
                message_en="An unexpected error occurred.",
                message_ar="حدث خطأ غير متوقع.",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                errors={"error": {"en": str(e), "ar": str(e)}},
            )


class VolunteerOpportunityRoleViewSet(viewsets.ModelViewSet):
    serializer_class = VolunteerOpportunityRoleSerializer
    permission_classes = [permissions.IsAuthenticated]
    queryset = VolunteerOpportunityRole.objects.filter(is_deleted=False)
    pagination_class = CustomPagination

    def get_queryset(self):
        queryset = self.queryset
        opportunity_id = self.request.query_params.get("opportunity_id")
        if opportunity_id:
            queryset = queryset.filter(opportunity__id=opportunity_id)
        return queryset

    def perform_create(self, serializer):
        opportunity = serializer.validated_data["opportunity"]
        if opportunity.created_by != self.request.user and not self.request.user.is_staff:
            message_en = "You can only create roles for opportunities you created."
            message_ar = "يمكنك فقط إنشاء أدوار للفرص التي أنشأتها."
            self.permission_denied(self.request, message_en=message_en, message_ar=message_ar)
        serializer.save()

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data, context={"request": request})
        try:
            serializer.is_valid(raise_exception=True)
            self.perform_create(serializer)
            return CustomResponse(
                data=serializer.data,
                message_en="Role created successfully",
                message_ar="تم إنشاء الدور بنجاح",
                status_code=status.HTTP_201_CREATED,
            )
        except ValidationError as e:
            return CustomResponse(
                data=None,
                message_en="Validation error occurred.",
                message_ar="حدث خطأ في التحقق.",
                status_code=status.HTTP_400_BAD_REQUEST,
                errors=e.detail,
            )
        except Exception as e:
            return CustomResponse(
                data=None,
                message_en="An unexpected error occurred.",
                message_ar="حدث خطأ غير متوقع.",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                errors={"error": {"en": str(e), "ar": str(e)}},
            )

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        return CustomResponse(
            data=serializer.data,
            message_en="Role retrieved successfully",
            message_ar="تم استرداد الدور بنجاح",
            status_code=status.HTTP_200_OK,
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()

        if instance.opportunity.created_by != request.user and not request.user.is_staff:
            message_en = "You can only edit roles for opportunities you created."
            message_ar = "يمكنك فقط تعديل الأدوار للفرص التي أنشأتها."
            self.permission_denied(request, message_en=message_en, message_ar=message_ar)

        serializer = self.get_serializer(
            instance, data=request.data, partial=partial, context={"request": request}
        )

        try:
            serializer.is_valid(raise_exception=True)
            self.perform_update(serializer)

            opportunity = instance.opportunity
            registered_volunteers = opportunity.registrations.all()

            for volunteer_registration in registered_volunteers:
                volunteer = volunteer_registration.user
                context = {
                    "user": volunteer,
                    "opportunity": opportunity,
                }
                send_dynamic_email(
                    template_name="role_update_notification",
                    user=volunteer,
                    context=context,
                )

                # Create notification
                # NOTIFICATION_KEY: ROLE_UPDATED_FOR
                create_notification_for_users(
                    title_en=f"Role updated for '{opportunity.title_en}'",
                    title_ar=f"تم تحديث الدور في '{opportunity.title_ar}'",
                    message_en=(
                        f"The role you are registered for in '{opportunity.title_en}' "
                        f"has been updated. Please check your account for the latest details."
                    ),
                    message_ar=(
                        f"تم تحديث الدور الذي سجلت فيه في '{opportunity.title_ar}'. "
                        f"يرجى التحقق من حسابك لمعرفة التفاصيل المحدثة."
                    ),
                    user_ids=[volunteer.id],
                )

            return CustomResponse(
                data=serializer.data,
                message_en="Role updated successfully",
                message_ar="تم تحديث الدور بنجاح",
                status_code=status.HTTP_200_OK,
            )

        except ValidationError as e:
            return CustomResponse(
                data=None,
                message_en="Validation error occurred.",
                message_ar="حدث خطأ في التحقق.",
                status_code=status.HTTP_400_BAD_REQUEST,
                errors=e.detail,
            )
        except Exception as e:
            return CustomResponse(
                data=None,
                message_en="An unexpected error occurred.",
                message_ar="حدث خطأ غير متوقع.",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                errors={"error": {"en": str(e), "ar": str(e)}},
            )

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        if instance.opportunity.created_by.id != request.user.id and not request.user.is_staff:
            message_en = "You can only delete roles for opportunities you created."
            message_ar = "يمكنك فقط حذف الأدوار للفرص التي أنشأتها."
            self.permission_denied(request, message_en=message_en, message_ar=message_ar)

        # need to restrict the deletion of role and display proper error if any volunteer is registered in that role.
        if VolunteerOpportunityAssignment.objects.filter(
            role=instance, is_deleted=False
        ).exists():
            return CustomResponse(
                data=None,
                message_en="Cannot delete role. Volunteers are registered in this role.",
                message_ar="لا يمكن حذف الدور. المتطوعون مسجلون في هذا الدور.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        try:
            # Hard delete instead of soft delete
            instance.delete()
            return CustomResponse(
                message_en="Role deleted successfully",
                message_ar="تم حذف الدور بنجاح",
                status_code=status.HTTP_204_NO_CONTENT,
            )
        except Exception as e:
            return CustomResponse(
                data=None,
                message_en="Failed to delete role.",
                message_ar="فشل في حذف الدور.",
                status_code=status.HTTP_400_BAD_REQUEST,
                errors={"error": {"en": str(e), "ar": str(e)}},
            )

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        # Apply pagination
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        # Fallback for when pagination is not applied
        serializer = self.get_serializer(queryset, many=True)
        return CustomResponse(
            data=serializer.data,
            message_en="Roles retrieved successfully",
            message_ar="تم استرداد الأدوار بنجاح",
            status_code=status.HTTP_200_OK,
        )


class VolunteerOpportunityRegistrationViewSet(viewsets.ModelViewSet):
    serializer_class = VolunteerOpportunityRegistrationSerializer
    permission_classes = [permissions.IsAuthenticated]
    queryset = VolunteerOpportunityRegistration.objects.filter(is_deleted=False)
    pagination_class = CustomPagination

    def get_queryset(self):
        queryset = self.queryset.select_related(
            "user", "assignments__role", "assignments__team"
        )
        opportunity_id = self.request.query_params.get("opportunity_id")
        if opportunity_id:
            queryset = queryset.filter(opportunity_id=opportunity_id)

        # Use role_id and team_id filters - support for multiple values
        role_ids = self.request.query_params.getlist("role_id")
        team_ids = self.request.query_params.getlist("team_id")

        if role_ids:
            queryset = queryset.filter(assignments__role_id__in=role_ids)
        if team_ids:
            queryset = queryset.filter(assignments__team_id__in=team_ids)

        # Search filters for email and name
        search = self.request.query_params.get("search")

        if search:
            queryset = queryset.filter(
                Q(user__email__icontains=search)
                | Q(user__first_name__icontains=search)
                | Q(user__last_name__icontains=search)
            )

        return queryset.distinct()

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(
            data={"opportunity": request.data.get("opportunity_id")},
            context={"request": request},
        )
        try:
            serializer.is_valid(raise_exception=True)
            opportunity_id = request.data.get("opportunity_id")
            role_id = request.data.get("role_id", None)
            team_id = request.data.get("team_id", None)
            organization_id = request.data.get("organization_id", None)

            if organization_id:
                request.user.organization_id = organization_id
                request.user.save()

            if not opportunity_id:
                raise ValidationError(
                    {
                        "opportunity_id": {
                            "en": "Opportunity ID is required to register.",
                            "ar": "مطلوب معرف الفرصة للتسجيل.",
                        }
                    }
                )

            try:
                opportunity = VolunteerOpportunity.objects.get(id=opportunity_id)
            except VolunteerOpportunity.DoesNotExist:
                raise ValidationError(
                    {
                        "opportunity_id": {
                            "en": "Opportunity does not exist.",
                            "ar": "الفرصة ذات المعرف  غير موجودة.",
                        }
                    }
                )

            # Validate role if provided
            role = None
            if role_id:
                try:
                    role = VolunteerOpportunityRole.objects.get(id=role_id)
                    if role.opportunity != opportunity:
                        raise ValidationError(
                            {
                                "role_id": {
                                    "en": "Role does not belong to opportunity .",
                                    "ar": "الدور ذو المعرف  لا ينتمي إلى الفرصة ذات المعرف.",
                                }
                            }
                        )
                    assigned_users_for_role = VolunteerOpportunityAssignment.objects.filter(
                        registration__opportunity=opportunity, role=role, is_deleted=False
                    ).count()
                    if assigned_users_for_role >= role.participants_needed:
                        raise ValidationError(
                            {
                                "role_id": {
                                    "en": f"The role '{role.role_name_en}' has no remaining slots available.",
                                    "ar": f"الدور '{role.role_name_ar}' ليس لديه أي فتحات متبقية متاحة.",
                                }
                            }
                        )
                except VolunteerOpportunityRole.DoesNotExist:
                    raise ValidationError(
                        {
                            "role_id": {
                                "en": f"Role '{role.role_name_en}' does not exist.",
                                "ar": f"الدور '{role.role_name_ar}' غير موجود.",
                            }
                        }
                    )

            # Underscore to avoid shadowing the built-in 'object'
            _object = None
            # Validate team if provided
            if team_id:
                try:
                    _object = VolunteerOpportunityTeam.objects.get(id=team_id)
                    if _object.opportunity != opportunity:
                        raise ValidationError(
                            {
                                "team_id": {
                                    "en": "Team does not belong to opportunity ",
                                    "ar": "الفريق ذو المعرف  لا ينتمي إلى الفرصة ذات المعرف.",
                                }
                            }
                        )
                except VolunteerOpportunityTeam.DoesNotExist:
                    raise ValidationError(
                        {
                            "team_id": {
                                "en": "Team does not exist.",
                                "ar": "الفريق ذو المعرف  غير موجود.",
                            }
                        }
                    )

            # Calculate user's age from birth_year
            user_age = calculate_age(request.user.birth_year)
            if user_age is None:
                raise ValidationError(
                    {
                        "birth_year": {
                            "en": "Please provide your birth year to check age eligibility.",
                            "ar": "يرجى تقديم سنة ميلادك للتحقق من أهلية العمر.",
                        }
                    }
                )

            # Get the required age from the opportunity
            required_age_from = opportunity.from_age
            required_age_to = opportunity.to_age

            # Default from_age to 7 if not specified
            if required_age_from is None:
                required_age_from = 7

            # if required_age_from is None:
            #     raise ValidationError(
            #         {
            #             "opportunity": {
            #                 "en": "Minimum required age for this opportunity is not specified.",
            #                 "ar": "الحد الأدنى للعمر المطلوب لهذه الفرصة غير محدد.",
            #             }
            #         }
            #     )

            if required_age_to is None:
                # If to_age is not specified, check if user_age is above or equal to from_age
                if user_age < required_age_from:
                    raise ValidationError(
                        {
                            "age": {
                                "en": "Sorry, you cannot register. This opportunity is restricted to a different age group.",
                                "ar": "عذرًا، لا يمكنك التسجيل. هذه الفرصة مخصصة لفئة عمرية مختلفة.",
                            }
                        }
                    )
            else:
                # If to_age is specified, check if user_age is within the range
                if user_age < required_age_from or user_age > required_age_to:
                    # required_age = f"{required_age_from} - {required_age_to}"
                    raise ValidationError(
                        {
                            "age": {
                                "en": "Sorry, you cannot register. This opportunity is restricted to a different age group.",
                                "ar": "عذرًا، لا يمكنك التسجيل. هذه الفرصة مخصصة لفئة عمرية مختلفة.",
                            }
                        }
                    )

            # Age requirement met, proceed with registration
            registration = serializer.save()
            registration_time = timezone.now()

            # Send email to the registered user using Celery
            # Format opportunity times for proper Arabic AM/PM display
            start_time_ar = (
                format_datetime_for_locale(
                    timezone.datetime.combine(timezone.now().date(), opportunity.start_time),
                    locale="ar",
                    format_type="time_only",
                )
                if opportunity.start_time
                else None
            )

            end_time_ar = (
                format_datetime_for_locale(
                    timezone.datetime.combine(timezone.now().date(), opportunity.end_time),
                    locale="ar",
                    format_type="time_only",
                )
                if opportunity.end_time
                else None
            )

            start_time_en = (
                format_datetime_for_locale(
                    timezone.datetime.combine(timezone.now().date(), opportunity.start_time),
                    locale="en",
                    format_type="time_only",
                )
                if opportunity.start_time
                else None
            )

            end_time_en = (
                format_datetime_for_locale(
                    timezone.datetime.combine(timezone.now().date(), opportunity.end_time),
                    locale="en",
                    format_type="time_only",
                )
                if opportunity.end_time
                else None
            )

            context = {
                "user": request.user,
                "opportunity": opportunity,
                "link": opportunity.link,
                "start_time_ar": start_time_ar,
                "end_time_ar": end_time_ar,
                "start_time_en": start_time_en,
                "end_time_en": end_time_en,
            }
            send_dynamic_email(
                template_name="volunteer_registration_confirmation",
                user=request.user,
                context=context,
            )

            # Create notification for the user
            # NOTIFICATION_KEY: YOUVE_SUCCESSFULLY_REGISTERED_FOR_ON
            create_notification_for_users(
                title_en=f"You've successfully registered for '{opportunity.title_en}' on {timezone.now().strftime('%B %d, %Y')}",
                title_ar=f"لقد سجلت بنجاح في '{opportunity.title_ar}' في {timezone.now().strftime('%d/%m/%Y')}",
                message_en=f"Your registration for this Volunteer opportunity is confirmed. The opportunity is scheduled for {opportunity.start_date.strftime('%A, %B %d, %Y') if opportunity.start_date else 'the scheduled date'}. We look forward to your participation!",
                message_ar=f"تم تأكيد تسجيلك في فرصة التعلم والخدمة هذه. تم تحديد موعد الحدث في {opportunity.start_date.strftime('%d/%m/%Y') if opportunity.start_date else 'التاريخ المحدد'}. نتطلع إلى مشاركتك!",
                user_ids=[request.user.id],
            )

            # Create notification for the opportunity creator
            # NOTIFICATION_KEY: NEW_REGISTRATION_FOR_YOUR_OPPORTUNITY
            registration_time_en = format_datetime_for_locale(
                registration_time, locale="en", format_type="full"
            )
            registration_time_ar = format_datetime_for_locale(
                registration_time, locale="ar", format_type="full"
            )

            create_notification_for_users(
                title_en=f"New registration for your '{opportunity.title_en}' opportunity",
                title_ar=f"تسجيل جديد في فرصة '{opportunity.title_ar}' الخاصة بك",
                message_en=f"{request.user.get_full_name()} has registered for your volunteer opportunity on {registration_time_en}.",
                message_ar=f"قام {request.user.get_full_name()} بالتسجيل في فرصة التطوع الخاصة بك في {registration_time_ar}.",
                user_ids=[opportunity.created_by.id],
            )

            # Send email notification to the opportunity creator
            context = {
                "opportunity": opportunity,
                "volunteer": request.user,
                "registration_time_en": registration_time_en,
                "registration_time_ar": registration_time_ar,
            }
            send_dynamic_email(
                template_name="volunteer_registration_creator_notification",
                user=opportunity.created_by,
                context=context,
            )

            # Create assignment if role_id or team_id is provided
            assignment = None
            if role or _object:
                assignment = VolunteerOpportunityAssignment.objects.create(
                    registration=registration, role=role, team=_object
                )

            total_required = opportunity.participants_needed
            total_assigned = VolunteerOpportunityRegistration.objects.filter(
                opportunity=opportunity, is_deleted=False
            ).count()
            remaining_slots = max(0, total_required - total_assigned)
            response_serializer = self.get_serializer(registration)

            return CustomResponse(
                data={
                    "registration": response_serializer.data,
                    "assignment_id": assignment.id if assignment else None,
                    "remaining_slots": remaining_slots,
                    "user_age": user_age,
                    "required_age_from": required_age_from,
                    "required_age_to": required_age_to,
                    "meets_age_requirement": True,
                },
                message_en="Successfully registered for the opportunity.",
                message_ar="تم التسجيل بنجاح في الفرصة.",
                status_code=status.HTTP_201_CREATED,
            )
        except ValidationError as e:
            return CustomResponse(
                data=None,
                message_en="Validation error occurred.",
                message_ar="حدث خطأ في التحقق.",
                status_code=status.HTTP_400_BAD_REQUEST,
                errors=e.detail,
            )
        except Exception as e:
            return CustomResponse(
                data=None,
                message_en="An unexpected error occurred.",
                message_ar="حدث خطأ غير متوقع.",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                errors={"error": {"en": str(e), "ar": str(e)}},
            )

    @action(detail=False, methods=["patch"], url_path="")
    def update_assignment(self, request, *args, **kwargs):
        try:
            registration_id = request.data.get("registration")
            role_id = request.data.get("role", None)
            team_id = request.data.get("team", None)

            if not registration_id:
                raise ValidationError(
                    {
                        "registration": {
                            "en": "Registration ID is required to update an assignment.",
                            "ar": "مطلوب معرف التسجيل لتحديث التعيين.",
                        }
                    }
                )

            try:
                registration = VolunteerOpportunityRegistration.objects.get(
                    id=registration_id, is_deleted=False, opportunity__is_deleted=False
                )
                opportunity = registration.opportunity
                if opportunity.created_by != request.user:
                    raise ValidationError(
                        {
                            "permission": {
                                "en": "You can only update assignments for opportunities you created.",
                                "ar": "يمكنك فقط تحديث التعيينات للفرص التي أنشأتها.",
                            }
                        }
                    )
            except VolunteerOpportunityRegistration.DoesNotExist:
                raise ValidationError(
                    {
                        "registration_id": {
                            "en": "Registration does not exist or has been deleted.",
                            "ar": "التسجيل غير موجود أو تم حذفه.",
                        }
                    }
                )

            # Validate role if provided
            role = None
            if role_id:
                try:
                    role = VolunteerOpportunityRole.objects.get(id=role_id)
                    if role.opportunity != opportunity:
                        raise ValidationError(
                            {
                                "role_id": {
                                    "en": "Role does not belong to opportunity.",
                                    "ar": "الدور لا ينتمي إلى الفرصة.",
                                }
                            }
                        )
                    assigned_users_for_role = VolunteerOpportunityAssignment.objects.filter(
                        registration__opportunity=opportunity, role=role, is_deleted=False
                    ).count()
                    if assigned_users_for_role >= role.participants_needed:
                        raise ValidationError(
                            {
                                "role_id": {
                                    "en": "The role has no remaining slots available.",
                                    "ar": "الدور ليس لديه أي فتحات متبقية متاحة.",
                                }
                            }
                        )
                except VolunteerOpportunityRole.DoesNotExist:
                    raise ValidationError(
                        {
                            "role_id": {
                                "en": "Role does not exist.",
                                "ar": "الدور غير موجود.",
                            }
                        }
                    )

            # Validate team if provided
            team = None
            if team_id:
                try:
                    team = VolunteerOpportunityTeam.objects.get(id=team_id)
                    if team.opportunity != opportunity:
                        raise ValidationError(
                            {
                                "team_id": {
                                    "en": "Team does not belong to opportunity.",
                                    "ar": "الفريق لا ينتمي إلى الفرصة.",
                                }
                            }
                        )
                except VolunteerOpportunityTeam.DoesNotExist:
                    raise ValidationError(
                        {
                            "team_id": {
                                "en": "Team does not exist.",
                                "ar": "الفريق غير موجود.",
                            }
                        }
                    )
            # Update or create assignment
            assignment, created = VolunteerOpportunityAssignment.objects.get_or_create(
                registration=registration,
                is_deleted=False,
                defaults={"role": role, "team": team},
            )
            if not created:
                if role_id is not None:
                    assignment.role = role
                if team_id is not None:
                    assignment.team = team
                assignment.save()

            response_serializer = self.get_serializer(registration)
            return CustomResponse(
                data={
                    "registration": response_serializer.data,
                    "assignment_id": assignment.id,
                },
                message_en="Assignment updated successfully"
                if not created
                else "Assignment created successfully",
                message_ar="تم تحديث التعيين بنجاح"
                if not created
                else "تم إنشاء التعيين بنجاح",
                status_code=status.HTTP_200_OK if not created else status.HTTP_201_CREATED,
            )
        except ValidationError as e:
            return CustomResponse(
                data=None,
                message_en="Validation error occurred.",
                message_ar="حدث خطأ في التحقق.",
                status_code=status.HTTP_400_BAD_REQUEST,
                errors=e.detail,
            )
        except Exception as e:
            return CustomResponse(
                data=None,
                message_en="An unexpected error occurred.",
                message_ar="حدث خطأ غير متوقع.",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                errors={"error": {"en": str(e), "ar": str(e)}},
            )

    @action(detail=False, methods=["post"], url_path="direct-register")
    def direct_register(self, request, *args, **kwargs):
        """
        API endpoint for opportunity owners to directly register volunteers
        POST: Register multiple volunteers directly to an opportunity
        """
        try:
            opportunity_id = request.data.get("opportunity_id")
            user_ids = request.data.get("user_ids", [])

            if not opportunity_id:
                raise ValidationError(
                    {
                        "opportunity_id": {
                            "en": "Opportunity ID is required to register volunteers.",
                            "ar": "مطلوب معرف الفرصة لتسجيل المتطوعين.",
                        }
                    }
                )

            if not user_ids or not isinstance(user_ids, list) or len(user_ids) == 0:
                raise ValidationError(
                    {
                        "user_ids": {
                            "en": "At least one User ID is required for direct registration.",
                            "ar": "مطلوب معرف مستخدم واحد على الأقل للتسجيل المباشر.",
                        }
                    }
                )

            # Get the opportunity
            try:
                opportunity = VolunteerOpportunity.objects.get(id=opportunity_id)
            except VolunteerOpportunity.DoesNotExist:
                raise ValidationError(
                    {
                        "opportunity_id": {
                            "en": "Opportunity does not exist.",
                            "ar": "الفرصة غير موجودة.",
                        }
                    }
                )

            # Verify that the user is the owner of the opportunity
            if opportunity.created_by != request.user:
                raise ValidationError(
                    {
                        "permission": {
                            "en": "You do not have permission to directly register volunteers for this opportunity.",
                            "ar": "ليس لديك إذن لتسجيل المتطوعين مباشرة لهذه الفرصة.",
                        }
                    }
                )

            successful_registrations = []
            failed_registrations = []
            registered_users = []
            user_ids_for_notification = []
            # Process each user ID
            for user_id in user_ids:
                try:
                    # Find the user by user_id
                    volunteer_user = User.objects.get(id=user_id)

                    # Check if already registered
                    existing_registration = VolunteerOpportunityRegistration.objects.filter(
                        opportunity=opportunity, user=volunteer_user, is_deleted=False
                    ).exists()

                    if existing_registration:
                        failed_registrations.append(
                            {
                                "user_id": user_id,
                                "error": {
                                    "en": f"User {volunteer_user.get_full_name() or volunteer_user.email} is already registered for this opportunity.",
                                    "ar": f"المستخدم {volunteer_user.get_full_name() or volunteer_user.email} مسجل بالفعل في هذه الفرصة.",
                                },
                            }
                        )
                        continue

                    # Create registration
                    registration = VolunteerOpportunityRegistration.objects.create(
                        opportunity=opportunity,
                        user=volunteer_user,
                    )

                    assignment = VolunteerOpportunityAssignment.objects.create(
                        registration=registration
                    )

                    if volunteer_user.user_type == "volunteer":
                        volunteer_user.volunteer_profile.total_opportunities += 1
                        volunteer_user.volunteer_profile.save()

                        event_date = (
                            getattr(opportunity, "start_date", None) or timezone.now().date()
                        )
                        stats, created = VolunteerStatistics.objects.get_or_create(
                            user=volunteer_user,
                            year=event_date.year,
                            month=event_date.month,
                            defaults={"opportunities_participated": 1},
                        )
                        if not created:
                            stats.opportunities_participated += 1
                            stats.save()

                    # Send email notification to the volunteer
                    registered_at = timezone.now()
                    registered_at_en = format_datetime_for_locale(
                        registered_at, locale="en", format_type="full"
                    )
                    registered_at_ar = format_datetime_for_locale(
                        registered_at, locale="ar", format_type="full"
                    )

                    context = {
                        "user": volunteer_user,
                        "opportunity": opportunity,
                        "link": opportunity.link,
                        "registered_at_en": registered_at_en,
                        "registered_at_ar": registered_at_ar,
                    }
                    send_dynamic_email(
                        template_name="volunteer_bulk_registration_notification",
                        user=volunteer_user,
                        context=context,
                    )

                    # Track successful registration
                    registration_serializer = self.get_serializer(registration)
                    successful_registrations.append(
                        {
                            "user_id": user_id,
                            "user_name": volunteer_user.get_full_name()
                            or volunteer_user.email,
                            "registration": registration_serializer.data,
                            "assignment_id": assignment.id,
                        }
                    )
                    registered_users.append(volunteer_user)
                    user_ids_for_notification.append(user_id)

                except User.DoesNotExist:
                    failed_registrations.append(
                        {
                            "user_id": user_id,
                            "error": {
                                "en": "User does not exist. Please ask the volunteer to register on the platform first.",
                                "ar": "المستخدم غير موجود. يرجى مطالبة المتطوع بالتسجيل على المنصة أولاً.",
                            },
                        }
                    )
                except Exception as e:
                    failed_registrations.append(
                        {
                            "user_id": user_id,
                            "error": {
                                "en": f"Error registering user: {str(e)}",
                                "ar": f"خطأ في تسجيل المستخدم: {str(e)}",
                            },
                        }
                    )

            # Create notifications for all successfully registered users
            if user_ids_for_notification:
                # NOTIFICATION_KEY: YOUVE_BEEN_REGISTERED_FOR_BY_THE_ORGANIZER_ON
                create_notification_for_users(
                    title_en=f"You've been registered for '{opportunity.title_en}' by the organizer on {timezone.now().strftime('%B %d, %Y')}",
                    title_ar=f"تم تسجيلك في '{opportunity.title_ar}' من قبل المنظم في {timezone.now().strftime('%d/%m/%Y')}",
                    message_en=f"The organizer has registered you for '{opportunity.title_en}'. The opportunity is scheduled for {opportunity.start_date.strftime('%A, %B %d, %Y') if opportunity.start_date else 'the scheduled date'}. Please check your email for more details.",
                    message_ar=f"قام المنظم بتسجيلك في '{opportunity.title_ar}'. تم جدولة الحدث في {opportunity.start_date.strftime('%d/%m/%Y') if opportunity.start_date else 'التاريخ المحدد'}. يرجى التحقق من بريدك الإلكتروني لمزيد من التفاصيل.",
                    user_ids=user_ids_for_notification,
                )

            # Calculate remaining slots
            total_required = opportunity.participants_needed
            total_assigned = VolunteerOpportunityRegistration.objects.filter(
                opportunity=opportunity, is_deleted=False
            ).count()
            remaining_slots = max(0, total_required - total_assigned)

            success_count = len(successful_registrations)
            failed_count = len(failed_registrations)

            # Prepare appropriate message based on results
            if success_count > 0 and failed_count == 0:
                message_en = f"Successfully registered {success_count} volunteer(s) for the opportunity."
                message_ar = f"تم تسجيل {success_count} متطوع(ين) بنجاح في الفرصة."
            elif success_count > 0 and failed_count > 0:
                message_en = f"Successfully registered {success_count} volunteer(s), but failed to register {failed_count} volunteer(s)."
                message_ar = f"تم تسجيل {success_count} متطوع(ين) بنجاح، ولكن فشل تسجيل {failed_count} متطوع(ين)."
            else:
                message_en = f"Failed to register any volunteers. {failed_count} registration(s) failed."
                message_ar = f"فشل تسجيل أي متطوعين. فشل {failed_count} تسجيل(ات)."

            return CustomResponse(
                data={
                    "successful_registrations": successful_registrations,
                    "failed_registrations": failed_registrations,
                    "success_count": success_count,
                    "failed_count": failed_count,
                    "remaining_slots": remaining_slots,
                },
                message_en=message_en,
                message_ar=message_ar,
                status_code=status.HTTP_201_CREATED
                if success_count > 0
                else status.HTTP_400_BAD_REQUEST,
            )
        except ValidationError as e:
            return CustomResponse(
                data=None,
                message_en="Validation error occurred.",
                message_ar="حدث خطأ في التحقق.",
                status_code=status.HTTP_400_BAD_REQUEST,
                errors=e.detail,
            )
        except Exception as e:
            return CustomResponse(
                data=None,
                message_en="An unexpected error occurred.",
                message_ar="حدث خطأ غير متوقع.",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                errors={"error": {"en": str(e), "ar": str(e)}},
            )

    @action(detail=False, methods=["post"], url_path="direct-unregister")
    def direct_unregister(self, request, *args, **kwargs):
        """
        API endpoint for opportunity owners to directly unregister volunteers
        POST: Unregister multiple volunteers directly from an opportunity
        """
        try:
            opportunity_id = request.data.get("opportunity_id")
            user_ids = request.data.get("user_ids", [])

            # Convert single user_id to list if provided in old format
            if request.data.get("user_id") and not user_ids:
                user_ids = [request.data.get("user_id")]

            if not opportunity_id:
                raise ValidationError(
                    {
                        "opportunity_id": {
                            "en": "Opportunity ID is required to unregister volunteers.",
                            "ar": "مطلوب معرف الفرصة لإلغاء تسجيل المتطوعين.",
                        }
                    }
                )

            if not user_ids or not isinstance(user_ids, list) or len(user_ids) == 0:
                raise ValidationError(
                    {
                        "user_ids": {
                            "en": "At least one User ID is required for direct unregistration.",
                            "ar": "مطلوب معرف مستخدم واحد على الأقل لإلغاء التسجيل المباشر.",
                        }
                    }
                )

            # Get the opportunity
            try:
                opportunity = VolunteerOpportunity.objects.get(
                    id=opportunity_id, is_deleted=False
                )
            except VolunteerOpportunity.DoesNotExist:
                raise ValidationError(
                    {
                        "opportunity_id": {
                            "en": "Opportunity does not exist.",
                            "ar": "الفرصة غير موجودة.",
                        }
                    }
                )

            # Verify that the user is the owner of the opportunity
            if opportunity.created_by != request.user:
                raise ValidationError(
                    {
                        "permission": {
                            "en": "You do not have permission to directly unregister volunteers from this opportunity.",
                            "ar": "ليس لديك إذن لإلغاء تسجيل المتطوعين مباشرة من هذه الفرصة.",
                        }
                    }
                )

            successful_unregistrations = []
            failed_unregistrations = []
            unregistered_users = []
            unregistered_at = timezone.now()

            unregistered_at_en = format_datetime_for_locale(
                unregistered_at, locale="en", format_type="full"
            )
            unregistered_at_ar = format_datetime_for_locale(
                unregistered_at, locale="ar", format_type="full"
            )

            # Process each user ID
            for user_id in user_ids:
                try:
                    # Find the user
                    volunteer_user = User.objects.get(id=user_id)

                    # Find registration
                    try:
                        registration = VolunteerOpportunityRegistration.objects.get(
                            opportunity=opportunity, user=volunteer_user, is_deleted=False
                        )

                        # Delete any assignments associated with this registration
                        VolunteerOpportunityAssignment.objects.filter(
                            registration=registration
                        ).delete()

                        # Delete the registration permanently
                        registration.delete()

                        if volunteer_user.user_type == "volunteer":
                            volunteer_user.volunteer_profile.total_opportunities -= 1
                            volunteer_user.volunteer_profile.save()

                            event_date = (
                                getattr(opportunity, "start_date", None)
                                or timezone.now().date()
                            )
                            stats, created = VolunteerStatistics.objects.get_or_create(
                                user=volunteer_user,
                                year=event_date.year,
                                month=event_date.month,
                                defaults={"opportunities_participated": 0},
                            )
                            if not created:
                                stats.opportunities_participated -= 1
                                stats.save()

                        # Send email notification to the volunteer
                        context = {
                            "opportunity": opportunity,
                            "user": volunteer_user,
                            "unregistered_at_en": unregistered_at_en,
                            "unregistered_at_ar": unregistered_at_ar,
                        }
                        send_dynamic_email(
                            template_name="volunteer_bulk_unregistration_notification",
                            user=volunteer_user,
                            context=context,
                        )

                        # Track successful unregistration
                        successful_unregistrations.append(
                            {
                                "user_id": user_id,
                                "user_name": volunteer_user.get_full_name()
                                or volunteer_user.email,
                            }
                        )
                        unregistered_users.append(volunteer_user)

                    except VolunteerOpportunityRegistration.DoesNotExist:
                        failed_unregistrations.append(
                            {
                                "user_id": user_id,
                                "error": {
                                    "en": f"User {volunteer_user.get_full_name() or volunteer_user.email} is not registered for this opportunity.",
                                    "ar": f"المستخدم {volunteer_user.get_full_name() or volunteer_user.email} غير مسجل في هذه الفرصة.",
                                },
                            }
                        )

                except User.DoesNotExist:
                    failed_unregistrations.append(
                        {
                            "user_id": user_id,
                            "error": {
                                "en": "User does not exist.",
                                "ar": "المستخدم غير موجود.",
                            },
                        }
                    )
                except Exception as e:
                    failed_unregistrations.append(
                        {
                            "user_id": user_id,
                            "error": {
                                "en": f"Error unregistering user with ID {user_id}: {str(e)}",
                                "ar": f"خطأ في إلغاء تسجيل المستخدم بمعرف {user_id}: {str(e)}",
                            },
                        }
                    )

            # # Send email notifications to all successfully unregistered users
            # for user in unregistered_users:
            #     subject = "Volunteer Opportunity Unregistration Notification"
            #     html_message = render_to_string(
            #         "emails/volunteer_bulk_unregistration_notification.html",
            #         {
            #             "opportunity": opportunity,
            #             "user": user,
            #             "unregistered_at": unregistered_at,
            #         },
            #     )
            #     plain_message = strip_tags(html_message)
            #     send_email_task.delay(
            #         subject, plain_message, [user.email], html_message=html_message
            #     )

            # Create notifications for all successfully unregistered users
            if unregistered_users:
                user_ids_for_notification = [user.id for user in unregistered_users]
                # NOTIFICATION_KEY: YOUVE_BEEN_UNREGISTERED_FROM_BY_THE_ORGANIZER
                create_notification_for_users(
                    title_en=f"You've been unregistered from '{opportunity.title_en}' by the organizer",
                    title_ar=f"تم إلغاء تسجيلك من '{opportunity.title_ar}' من قبل المنظم",
                    message_en=f"The organizer has unregistered you from the volunteer opportunity '{opportunity.title_en}' on {timezone.now().strftime('%B %d, %Y at %I:%M %p')}.",
                    message_ar=f"قام المنظم بإلغاء تسجيلك من فرصة التطوع '{opportunity.title_ar}' في {timezone.now().strftime('%d/%m/%Y الساعة %I:%M %p')}.",
                    user_ids=user_ids_for_notification,
                )

            success_count = len(successful_unregistrations)
            failed_count = len(failed_unregistrations)

            # Prepare appropriate message based on results
            if success_count > 0 and failed_count == 0:
                message_en = f"Successfully unregistered {success_count} volunteer(s) from the opportunity."
                message_ar = f"تم إلغاء تسجيل {success_count} متطوع(ين) بنجاح من الفرصة."
            elif success_count > 0 and failed_count > 0:
                message_en = f"Successfully unregistered {success_count} volunteer(s), but failed to unregister {failed_count} volunteer(s)."
                message_ar = f"تم إلغاء تسجيل {success_count} متطوع(ين) بنجاح، ولكن فشل إلغاء تسجيل {failed_count} متطوع(ين)."
            else:
                message_en = f"Failed to unregister any volunteers. {failed_count} unregistration(s) failed."
                message_ar = f"فشل إلغاء تسجيل أي متطوعين. فشل {failed_count} إلغاء تسجيل."

            return CustomResponse(
                data={
                    "successful_unregistrations": successful_unregistrations,
                    "failed_unregistrations": failed_unregistrations,
                    "success_count": success_count,
                    "failed_count": failed_count,
                },
                message_en=message_en,
                message_ar=message_ar,
                status_code=status.HTTP_200_OK
                if success_count > 0
                else status.HTTP_400_BAD_REQUEST,
            )
        except ValidationError as e:
            return CustomResponse(
                data=None,
                message_en="Validation error occurred.",
                message_ar="حدث خطأ في التحقق.",
                status_code=status.HTTP_400_BAD_REQUEST,
                errors=e.detail,
            )
        except Exception as e:
            return CustomResponse(
                data=None,
                message_en="An unexpected error occurred.",
                message_ar="حدث خطأ غير متوقع.",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                errors={"error": {"en": str(e), "ar": str(e)}},
            )

    def perform_create(self, serializer):
        serializer.save()

    def list(self, request, *args, **kwargs):
        try:
            user = request.user
            opportunity_id = self.request.query_params.get("opportunity_id")
            download = self.request.query_params.get("download", "false").lower() == "true"
            mark_attendance = (
                self.request.query_params.get("mark_attendance", "false").lower() == "true"
            )

            if not opportunity_id:
                raise ValidationError(
                    {
                        "opportunity_id": {
                            "en": "Opportunity ID is required to list registrations.",
                            "ar": "مطلوب معرف الفرصة لإدراج التسجيلات.",
                        }
                    }
                )

            # Get the filtered queryset with all applied filters
            queryset = self.filter_queryset(self.get_queryset())
            if not queryset.exists():
                if not download:
                    return CustomResponse(
                        data=[],
                        message_en="No registrations found for this opportunity.",
                        message_ar="لم يتم العثور على تسجيلات لهذه الفرصة.",
                        status_code=status.HTTP_200_OK,
                        meta={
                            "pagination": {
                                "page": 1,
                                "limit": self.paginator.get_page_size(request),
                                "total": 0,
                                "total_pages": 1,
                            },
                            "timestamp": datetime.now(timezone.utc).isoformat(),
                        },
                    )
                else:
                    raise ValidationError(
                        {
                            "registrations": {
                                "en": "No registrations found to generate an Excel file.",
                                "ar": "لم يتم العثور على تسجيلات لإنشاء ملف Excel.",
                            }
                        }
                    )

            # Validate ownership
            first_registration = queryset.first()
            if not hasattr(first_registration.opportunity, "created_by"):
                raise Exception(
                    "Unable to verify opportunity ownership due to an internal error."
                )

            if first_registration.opportunity.created_by != user:
                raise ValidationError(
                    {
                        "permission": {
                            "en": "You do not have permission to view registrations for this opportunity.",
                            "ar": "ليس لديك إذن لعرض التسجيلات لهذه الفرصة.",
                        }
                    }
                )

            if download:
                # Parse the selected date for attendance filtering (default to today)
                attendance_date_str = self.request.query_params.get("date", None)
                if attendance_date_str:
                    try:
                        attendance_date = date.fromisoformat(attendance_date_str)
                    except ValueError:
                        raise ValidationError(
                            {
                                "date": {
                                    "en": "Invalid date format. Please use YYYY-MM-DD.",
                                    "ar": "تنسيق التاريخ غير صالح. يرجى استخدام YYYY-MM-DD.",
                                }
                            }
                        )
                else:
                    attendance_date = date.today()

                # Generate Excel file using the filtered queryset
                workbook = openpyxl.Workbook()
                worksheet = workbook.active
                worksheet.title = "Volunteers"

                # Define headers for the Excel file
                headers = [
                    "Volunteer Name",
                    "Email",
                    "Contact Number",
                    "Team",
                    "Role",
                    "Civil ID",
                    "Emergency Contact Name",
                    "Emergency Contact Phone",
                    "Emergency Contact Civil ID",
                    "Relationship",
                ]
                if mark_attendance:
                    headers.append("Attendance Status")
                worksheet.append(headers)

                # Set column widths for readability
                column_widths = {
                    "A": 20,
                    "B": 30,
                    "C": 30,
                    "D": 25,
                    "E": 25,
                    "F": 15,
                    "G": 25,
                    "H": 25,
                    "I": 25,
                    "J": 20,
                }
                if mark_attendance:
                    column_widths["K"] = 20
                for col, width in column_widths.items():
                    worksheet.column_dimensions[col].width = width

                # Populate Excel with data from the filtered queryset
                for registration in queryset:
                    assignment = getattr(registration, "assignments", None)
                    team_name = (
                        assignment.team.team_name_en
                        if assignment and assignment.team
                        else "Not Assigned"
                    )
                    role_name = (
                        assignment.role.role_name_en
                        if assignment and assignment.role
                        else "Not Assigned"
                    )

                    user = registration.user
                    # Check if volunteer was under 18 at registration
                    is_minor = False
                    if user.dob and registration.registration_date:
                        reg_date = registration.registration_date.date()
                        age_at_reg = (
                            reg_date.year
                            - user.dob.year
                            - ((reg_date.month, reg_date.day) < (user.dob.month, user.dob.day))
                        )
                        is_minor = age_at_reg < 18

                    row = [
                        user.get_full_name() or user.username,
                        user.email,
                        (user.country_code or "") + " " + (user.phone_number or ""),
                        team_name,
                        role_name,
                        user.civil_id or "-",
                        user.emergency_contact_name or "-" if is_minor else "-",
                        (
                            (user.emergency_contact_country_code or "")
                            + " "
                            + (user.emergency_contact_phone or "")
                            if user.emergency_contact_phone
                            else "-"
                        )
                        if is_minor
                        else "-",
                        user.emergency_contact_civil_id or "-" if is_minor else "-",
                        (
                            user.emergency_contact_relationship.value_en
                            if user.emergency_contact_relationship
                            else "-"
                        )
                        if is_minor
                        else "-",
                    ]
                    if mark_attendance:
                        # Check if user has attended on the selected date for this opportunity
                        attendance_qs = VolunteerOpportunityAttendance.objects.filter(
                            registration=registration,
                            is_deleted=False,
                        )
                        is_attended = attendance_qs.filter(
                            attended_date=attendance_date,
                            is_attended=True,
                        ).exists()
                        row.append("Attended" if is_attended else "Not Attended")
                    worksheet.append(row)

                # Save the workbook to a buffer
                buffer = BytesIO()
                workbook.save(buffer)
                buffer.seek(0)

                # Define file path and name
                filename = f"List of Registered Volunteers - {attendance_date}.xlsx"
                file_path = os.path.join(
                    settings.STORAGE_PATH,
                    "volunteer_opportunity_sheets",
                    str(opportunity_id),
                    filename,
                )
                # Delete existing file to avoid stale cache
                if default_storage.exists(file_path):
                    default_storage.delete(file_path)
                default_storage.save(file_path, ContentFile(buffer.getvalue()))
                download_url = default_storage.url(file_path)

                return JsonResponse({"downloadUrl": download_url})

            # Default list response with pagination
            self.paginator.queryset = queryset
            page = self.paginate_queryset(queryset)
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        except ValidationError as e:
            return CustomResponse(
                data=None,
                message_en="Validation error occurred.",
                message_ar="حدث خطأ في التحقق.",
                status_code=status.HTTP_400_BAD_REQUEST,
                errors=e.detail,
            )
        except Exception as e:
            return CustomResponse(
                data=None,
                message_en="An unexpected error occurred.",
                message_ar="حدث خطأ غير متوقع.",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                errors={"error": {"en": str(e), "ar": str(e)}},
            )

    def destroy(self, request, *args, **kwargs):
        try:
            instance = self.get_object()
            if instance.user != request.user:
                raise ValidationError(
                    {
                        "permission": {
                            "en": "You can only delete your own registrations.",
                            "ar": "يمكنك فقط حذف تسجيلاتك الخاصة.",
                        }
                    }
                )
            instance.is_deleted = True
            instance.deleted_at = timezone.now()
            instance.opportunity.participants_needed += 1
            instance.opportunity.save()
            instance.save()
            assignment = VolunteerOpportunityAssignment.objects.filter(
                registration=instance
            ).first()
            if assignment:
                assignment.is_deleted = True
                assignment.deleted_at = timezone.now()
                assignment.save()
            return CustomResponse(
                message_en="Registration and associated assignment soft deleted successfully.",
                message_ar="تم حذف التسجيل والتعيين المرتبط بنجاح (حذف ناعم).",
                status_code=status.HTTP_204_NO_CONTENT,
            )
        except ValidationError as e:
            return CustomResponse(
                data=None,
                message_en="Validation error occurred.",
                message_ar="حدث خطأ في التحقق.",
                status_code=status.HTTP_400_BAD_REQUEST,
                errors=e.detail,
            )
        except Exception as e:
            return CustomResponse(
                data=None,
                message_en="An unexpected error occurred.",
                message_ar="حدث خطأ غير متوقع.",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                errors={"error": {"en": str(e), "ar": str(e)}},
            )


class VolunteerOpportunityTeamViewSet(viewsets.ModelViewSet):
    serializer_class = VolunteerOpportunityTeamSerializer
    permission_classes = [permissions.IsAuthenticated]
    queryset = VolunteerOpportunityTeam.objects.filter(is_deleted=False)
    pagination_class = CustomPagination

    def get_queryset(self):
        queryset = self.queryset
        # Filter out teams where opportunity is None
        queryset = queryset.filter(opportunity__isnull=False)

        # For the list action, allow any authenticated user to view teams
        if self.action == "list":
            # Ensure teams are only from non-deleted opportunities
            queryset = queryset.filter(opportunity__is_deleted=False)

            opportunity_id = self.request.query_params.get("opportunity_id")
            if opportunity_id:
                # Ensure the opportunity exists and is not soft-deleted
                try:
                    VolunteerOpportunity.objects.get(id=opportunity_id, is_deleted=False)
                except VolunteerOpportunity.DoesNotExist:
                    self.permission_denied(
                        request=self.request,
                        message_en="Opportunity does not exist or has been deleted.",
                        message_ar="الفرصة غير موجودة أو تم حذفها.",
                    )
                queryset = queryset.filter(opportunity__id=opportunity_id)
            # If no opportunity_id is provided, return an empty queryset
            else:
                queryset = queryset.none()
        else:
            # For other actions, restrict to the opportunity creator
            queryset = queryset.filter(
                opportunity__created_by=self.request.user, opportunity__is_deleted=False
            )

        return queryset

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data, context={"request": request})
        try:
            serializer.is_valid(raise_exception=True)
            self.perform_create(serializer)
            return CustomResponse(
                data=serializer.data,
                message_en="Team created successfully",
                message_ar="تم إنشاء الفريق بنجاح",
                status_code=status.HTTP_201_CREATED,
            )
        except ValidationError as e:
            return CustomResponse(
                data=None,
                message_en="Validation error occurred.",
                message_ar="حدث خطأ في التحقق.",
                status_code=status.HTTP_400_BAD_REQUEST,
                errors=e.detail,
            )
        except Exception as e:
            return CustomResponse(
                data=None,
                message_en="An unexpected error occurred.",
                message_ar="حدث خطأ غير متوقع.",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                errors={"error": {"en": str(e), "ar": str(e)}},
            )

    def perform_create(self, serializer):
        serializer.save()

    def list(self, request, *args, **kwargs):
        """
        List all teams for a specific opportunity.
        Any authenticated user can view the teams.
        Requires opportunity_id as a query parameter.
        """
        queryset = self.filter_queryset(self.get_queryset())
        # Apply pagination
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        # Fallback for when pagination is not applied
        serializer = self.get_serializer(queryset, many=True)
        return CustomResponse(
            data=serializer.data,
            message_en="Teams retrieved successfully",
            message_ar="تم استرداد الفرق بنجاح",
            status_code=status.HTTP_200_OK,
        )

    def retrieve(self, request, *args, **kwargs):
        """
        Retrieve a specific team.
        Only the opportunity creator can view the team.
        """
        instance = self.get_object()

        # Check if the opportunity exists
        if instance.opportunity is None:
            self.permission_denied(
                request,
                message_en="This team is not associated with a valid opportunity and cannot be retrieved.",
                message_ar="هذا الفريق غير مرتبط بفرصة صالحة ولا يمكن استرداده.",
            )

        # Check if the opportunity is soft-deleted
        if instance.opportunity.is_deleted:
            self.permission_denied(
                request,
                message_en="The associated opportunity has been deleted.",
                message_ar="تم حذف الفرصة المرتبطة.",
            )

        # Check if the user is the opportunity creator
        if instance.opportunity.created_by != request.user:
            self.permission_denied(
                request,
                message_en="You can only view teams for opportunities you created.",
                message_ar="يمكنك فقط عرض الفرق للفرص التي أنشأتها.",
            )

        serializer = self.get_serializer(instance)
        return CustomResponse(
            data=serializer.data,
            message_en="Team retrieved successfully",
            message_ar="تم استرداد الفريق بنجاح",
            status_code=status.HTTP_200_OK,
        )

    def update(self, request, *args, **kwargs):
        """
        Update a team (supports PATCH for partial updates).
        Only the opportunity creator can update the team.
        """
        partial = kwargs.pop("partial", False)
        instance = self.get_object()

        # Check if the opportunity exists
        if instance.opportunity is None:
            self.permission_denied(
                request,
                message_en="This team is not associated with a valid opportunity and cannot be updated.",
                message_ar="هذا الفريق غير مرتبط بفرصة صالحة ولا يمكن تحديثه.",
            )

        # Check if the opportunity is soft-deleted
        if instance.opportunity.is_deleted:
            self.permission_denied(
                request,
                message_en="The associated opportunity has been deleted.",
                message_ar="تم حذف الفرصة المرتبطة.",
            )

        # Check if the user is the opportunity creator
        if instance.opportunity.created_by != request.user:
            self.permission_denied(
                request,
                message_en="You can only update teams for opportunities you created.",
                message_ar="يمكنك فقط تحديث الفرق للفرص التي أنشأتها.",
            )

        serializer = self.get_serializer(
            instance, data=request.data, partial=partial, context={"request": request}
        )
        try:
            serializer.is_valid(raise_exception=True)
            self.perform_update(serializer)
            return CustomResponse(
                data=serializer.data,
                message_en="Team updated successfully",
                message_ar="تم تحديث الفريق بنجاح",
                status_code=status.HTTP_200_OK,
            )
        except ValidationError as e:
            return CustomResponse(
                data=None,
                message_en="Validation error occurred.",
                message_ar="حدث خطأ في التحقق.",
                status_code=status.HTTP_400_BAD_REQUEST,
                errors=e.detail,
            )
        except Exception as e:
            return CustomResponse(
                data=None,
                message_en="An unexpected error occurred.",
                message_ar="حدث خطأ غير متوقع.",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                errors={"error": {"en": str(e), "ar": str(e)}},
            )

    def perform_update(self, serializer):
        serializer.save()

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        if instance.opportunity is None:
            self.permission_denied(
                request,
                message_en="This team is not associated with a valid opportunity and cannot be deleted.",
                message_ar="هذا الفريق غير مرتبط بفرصة صالحة ولا يمكن حذفه.",
            )
        # need to restrict the deletion of role and display proper error if any volunteer is registered in that role.
        if VolunteerOpportunityAssignment.objects.filter(
            team=instance, is_deleted=False
        ).exists():
            return CustomResponse(
                data=None,
                message_en="Cannot delete team. Volunteers are registered in this team.",
                message_ar="لا يمكن حذف الفريق. المتطوعون مسجلون في هذا الفريق.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        # Check if the opportunity is soft-deleted
        if instance.opportunity.is_deleted:
            self.permission_denied(
                request,
                message_en="The associated opportunity has been deleted.",
                message_ar="تم حذف الفرصة المرتبطة.",
            )

        if instance.opportunity.created_by != request.user:
            self.permission_denied(
                request,
                message_en="You can only delete teams for opportunities you created.",
                message_ar="يمكنك فقط حذف الفرق للفرص التي أنشأتها.",
            )
        try:
            # Hard delete instead of soft delete
            instance.delete()
            return CustomResponse(
                message_en="Team deleted successfully",
                message_ar="تم حذف الفريق بنجاح",
                status_code=status.HTTP_204_NO_CONTENT,
            )
        except Exception as e:
            return CustomResponse(
                data=None,
                message_en="Failed to delete team.",
                message_ar="فشل في حذف الفريق.",
                status_code=status.HTTP_400_BAD_REQUEST,
                errors={"error": {"en": str(e), "ar": str(e)}},
            )


class ListAllOpportunities(APIView):
    permission_classes = [AllowAny]
    pagination_class = CustomPagination

    def get(self, request):
        # Get user_id from query parameters, if provided
        user_id = request.query_params.get("user_id", None)
        search_term = request.query_params.get("search", "").lower()
        opportunity_type = request.query_params.get("opportunity_type", "").lower()
        filter_type = request.query_params.get("filter_type", "").lower()

        # Determine the user to filter by
        if user_id:
            try:
                user = User.objects.get(id=user_id, is_deleted=False)
            except User.DoesNotExist:
                return CustomResponse(
                    message_en=f"User with ID {user_id} not found",
                    message_ar=f"المستخدم ذو المعرف {user_id} غير موجود",
                    status_code=status.HTTP_404_NOT_FOUND,
                )
        else:
            # Fallback to authenticated user
            if not request.user.is_authenticated:
                return CustomResponse(
                    message_en="Authentication credentials were not provided",
                    message_ar="لم يتم تقديم بيانات التوثيق",
                    status_code=status.HTTP_401_UNAUTHORIZED,
                )
            user = request.user

        # Initialize querysets
        volunteer_opportunities = VolunteerOpportunity.objects.filter(
            is_deleted=False
        ).exclude(approval_status=OrganizationStatusChoices.REJECTED)
        learn_serve_opportunities = LearnServeOpportunity.objects.filter(
            is_deleted=False
        ).exclude(approval_status=OrganizationStatusChoices.REJECTED)
        events = Event.objects.filter(is_deleted=False).exclude(
            approval_status=OrganizationStatusChoices.REJECTED
        )

        if user_id:
            volunteer_opportunities = volunteer_opportunities.exclude(
                approval_status=OrganizationStatusChoices.PENDING
            ).filter(is_public=True)
            learn_serve_opportunities = learn_serve_opportunities.exclude(
                approval_status=OrganizationStatusChoices.PENDING
            )
            events = events.exclude(approval_status=OrganizationStatusChoices.PENDING)

        # Apply filter_type parameter for different filter options
        if filter_type:
            if filter_type == "organized":
                volunteer_opportunities = volunteer_opportunities.filter(created_by=user)
                learn_serve_opportunities = learn_serve_opportunities.filter(created_by=user)
                events = events.none()

            elif filter_type == "organized_events":
                events = events.filter(created_by__user=user)
                volunteer_opportunities = volunteer_opportunities.none()
                learn_serve_opportunities = learn_serve_opportunities.none()

            elif filter_type == "volunteer":
                volunteer_opportunities = volunteer_opportunities.filter(
                    registrations__user=user, is_deleted=False
                )
                learn_serve_opportunities = learn_serve_opportunities.none()
                events = events.none()

            elif filter_type == "attendee":
                learn_serve_opportunities = learn_serve_opportunities.filter(
                    learn_serve_registrations__user=user, is_deleted=False
                )
                volunteer_opportunities = volunteer_opportunities.none()
                events = events.none()

            elif filter_type == "sponsored":
                if user.user_type == "organization":
                    volunteer_opportunities = volunteer_opportunities.filter(
                        opportunity_sponsor_images__organization__user=user,
                        is_deleted=False,
                    ).distinct()
                    learn_serve_opportunities = learn_serve_opportunities.filter(
                        opportunity_sponsor_images__organization__user=user,
                        is_deleted=False,
                    ).distinct()
                    events = events.none()
                else:
                    volunteer_opportunities = volunteer_opportunities.none()
                    learn_serve_opportunities = learn_serve_opportunities.none()
                    events = events.none()

            elif filter_type == "sponsored_events":
                events = events.filter(
                    event_sponsor_images__organization__user=user, is_deleted=False
                ).distinct()
                volunteer_opportunities = volunteer_opportunities.none()
                learn_serve_opportunities = learn_serve_opportunities.none()

            elif filter_type == "myevents":
                events = events.filter(event_registrations__user=user, is_deleted=False)
                volunteer_opportunities = volunteer_opportunities.none()
                learn_serve_opportunities = learn_serve_opportunities.none()

        # Apply opportunity_type filter with exact matching
        if opportunity_type:
            if opportunity_type == "volunteer":
                learn_serve_opportunities = learn_serve_opportunities.none()
                events = events.none()
            elif opportunity_type == "learn":
                volunteer_opportunities = volunteer_opportunities.none()
                events = events.none()
            elif opportunity_type == "event":
                volunteer_opportunities = volunteer_opportunities.none()
                learn_serve_opportunities = learn_serve_opportunities.none()

        # Apply text search if provided
        if search_term:
            search_query = Q(title_en__icontains=search_term) | Q(
                title_ar__icontains=search_term
            )
            volunteer_opportunities = volunteer_opportunities.filter(search_query)
            learn_serve_opportunities = learn_serve_opportunities.filter(search_query)
            events = events.filter(search_query)

        # Apply Opportunity Status Filter
        opportunity_status = request.query_params.get("opportunity_status")
        if opportunity_status:
            valid_statuses = [choice[0] for choice in OpportunityStatusChoices.choices]
            if opportunity_status not in valid_statuses:
                return CustomResponse(
                    message_en=f"Invalid opportunity_status value: {opportunity_status}. Valid options are: {', '.join(valid_statuses)}",
                    message_ar=f"قيمة حالة الفرصة غير صالحة: {opportunity_status}. الخيارات الصالحة هي: {', '.join(valid_statuses)}",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )
            volunteer_opportunities = volunteer_opportunities.filter(
                opportunity_status=opportunity_status
            )
            learn_serve_opportunities = learn_serve_opportunities.filter(
                opportunity_status=opportunity_status
            )
            events = events.filter(event_status=opportunity_status)

        # Apply date filters
        start_date = request.query_params.get("start_date")
        end_date = request.query_params.get("end_date")
        if start_date:
            volunteer_opportunities = volunteer_opportunities.filter(
                start_date__gte=start_date
            )
            learn_serve_opportunities = learn_serve_opportunities.filter(
                start_date__gte=start_date
            )
            events = events.filter(start_date__gte=start_date)
        if end_date:
            volunteer_opportunities = volunteer_opportunities.filter(end_date__lte=end_date)
            learn_serve_opportunities = learn_serve_opportunities.filter(
                end_date__lte=end_date
            )
            events = events.filter(end_date__lte=end_date)

        # Apply tags filter
        tags = request.query_params.getlist("tags")
        if tags:
            volunteer_query = Q()
            learn_serve_query = Q()
            events_query = Q()

            for tag in tags:
                volunteer_query |= Q(_interests__value_en__icontains=tag) | Q(
                    _interests__value_ar__icontains=tag
                )
                learn_serve_query |= Q(_interests__value_en__icontains=tag) | Q(
                    _interests__value_ar__icontains=tag
                )
                events_query |= Q(_interests__value_en__icontains=tag) | Q(
                    _interests__value_ar__icontains=tag
                )

            volunteer_opportunities = volunteer_opportunities.filter(
                volunteer_query
            ).distinct()
            learn_serve_opportunities = learn_serve_opportunities.filter(
                learn_serve_query
            ).distinct()
            events = events.filter(events_query).distinct()

        # Serialize the opportunity data
        serialized_volunteer = VolunteerOpportunitySerializer(
            volunteer_opportunities, many=True, context={"request": request}
        ).data
        serialized_learn_serve = LearnServeOpportunitySerializer(
            learn_serve_opportunities, many=True, context={"request": request}
        ).data
        serialized_events = EventSerializer(
            events, many=True, context={"request": request}
        ).data

        # Combine and sort data
        combined_data = serialized_volunteer + serialized_learn_serve + serialized_events

        # Priority order: Upcoming (1), In-Progress (2), Completed (3)
        order = {"upcoming": 1, "in_progress": 2, "completed": 3}

        def _normalize_status(s):
            if not s:
                return ""
            s = s.strip().lower()
            s = s.replace("-", "_").replace(" ", "_")
            if s == "inprogress":
                s = "in_progress"
            return s

        def _get_sort_key(item):
            """
            Sort key function:
            - Primary: Status priority (upcoming=1, in_progress=2, completed=3)
            - Secondary: For completed items, sort by end_date DESC (newest first)
            """
            status = _normalize_status(item.get("opportunity_status"))
            priority = order.get(status, 99)

            # For completed items, add end_date as secondary sort (negated for DESC)
            if status == "completed":
                end_date = item.get("end_date")
                if end_date:
                    # Convert to sortable format and negate for descending order
                    # Using negative timestamp so newer dates come first
                    try:
                        from datetime import datetime

                        date_obj = datetime.fromisoformat(str(end_date).replace("Z", "+00:00"))
                        return (priority, -date_obj.timestamp())
                    except (ValueError, AttributeError):
                        return (priority, 0)
                return (priority, 0)

            return (priority, 0)

        combined_data.sort(key=_get_sort_key)

        # Apply pagination if requested
        page_param = request.query_params.get("page")
        limit_param = request.query_params.get("limit")
        if page_param or limit_param:
            paginator = self.pagination_class()
            try:
                page = paginator.paginate_queryset(combined_data, request, view=self)
                if page is not None:
                    return paginator.get_paginated_response(page)
            except Exception as e:  # noqa
                pass

        return CustomResponse(
            data=combined_data,
            message_en="Opportunities retrieved successfully",
            message_ar="تم استرداد الفرص بنجاح",
            status_code=status.HTTP_200_OK,
        )


class ListUserOpportunities(APIView):
    permission_classes = [AllowAny]
    pagination_class = CustomPagination

    def get(self, request):
        # Get user_id from query parameters, if provided
        user_id = request.query_params.get("user_id", None)
        search_term = request.query_params.get("search", "").lower()
        opportunity_type = request.query_params.get("opportunity_type", "").lower()
        filter_type = request.query_params.get("filter_type", "").lower()

        # Determine the user to filter by
        if user_id:
            try:
                user = User.objects.get(id=user_id, is_deleted=False)
            except User.DoesNotExist:
                return CustomResponse(
                    message_en=f"User with ID {user_id} not found",
                    message_ar=f"المستخدم ذو المعرف {user_id} غير موجود",
                    status_code=status.HTTP_404_NOT_FOUND,
                )
        else:
            # Fallback to authenticated user
            if not request.user.is_authenticated:
                return CustomResponse(
                    message_en="Authentication credentials were not provided",
                    message_ar="لم يتم تقديم بيانات التوثيق",
                    status_code=status.HTTP_401_UNAUTHORIZED,
                )
            user = request.user

        # Initialize querysets
        volunteer_opportunities = VolunteerOpportunity.objects.filter(is_deleted=False)
        learn_serve_opportunities = LearnServeOpportunity.objects.filter(is_deleted=False)

        # Apply filter_type parameter for different filter options
        if filter_type:
            if filter_type == "registered":
                volunteer_opportunities = volunteer_opportunities.filter(
                    registrations__user=user, is_deleted=False
                )
                learn_serve_opportunities = learn_serve_opportunities.filter(
                    learn_serve_registrations__user=user, is_deleted=False
                )

            elif filter_type == "organized":
                # Display opportunities where user is registered, status is completed, and user attended
                volunteer_opportunities = volunteer_opportunities.filter(
                    registrations__user=user,
                    opportunity_status="completed",
                    registrations__attendances__is_attended=True,
                    is_deleted=False,
                ).distinct()
                learn_serve_opportunities = learn_serve_opportunities.filter(
                    learn_serve_registrations__user=user,
                    opportunity_status="completed",
                    learn_serve_registrations__is_attended=True,
                    is_deleted=False,
                ).distinct()

        # Apply opportunity_type filter with exact matching
        if opportunity_type:
            if opportunity_type == "volunteer":
                learn_serve_opportunities = learn_serve_opportunities.none()
            elif opportunity_type == "learn":
                volunteer_opportunities = volunteer_opportunities.none()

        # Apply text search if provided
        if search_term:
            search_query = Q(title_en__icontains=search_term) | Q(
                title_ar__icontains=search_term
            )
            volunteer_opportunities = volunteer_opportunities.filter(search_query)
            learn_serve_opportunities = learn_serve_opportunities.filter(search_query)

        # Apply Opportunity Status Filter
        opportunity_status = request.query_params.get("opportunity_status")
        if opportunity_status:
            valid_statuses = [choice[0] for choice in OpportunityStatusChoices.choices]
            if opportunity_status not in valid_statuses:
                return CustomResponse(
                    message_en=f"Invalid opportunity_status value: {opportunity_status}. Valid options are: {', '.join(valid_statuses)}",
                    message_ar=f"قيمة حالة الفرصة غير صالحة: {opportunity_status}. الخيارات الصالحة هي: {', '.join(valid_statuses)}",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )
            volunteer_opportunities = volunteer_opportunities.filter(
                opportunity_status=opportunity_status
            )
            learn_serve_opportunities = learn_serve_opportunities.filter(
                opportunity_status=opportunity_status
            )

        # Apply date filters
        start_date = request.query_params.get("start_date")
        end_date = request.query_params.get("end_date")
        if start_date:
            volunteer_opportunities = volunteer_opportunities.filter(
                start_date__gte=start_date
            )
            learn_serve_opportunities = learn_serve_opportunities.filter(
                start_date__gte=start_date
            )
        if end_date:
            volunteer_opportunities = volunteer_opportunities.filter(end_date__lte=end_date)
            learn_serve_opportunities = learn_serve_opportunities.filter(
                end_date__lte=end_date
            )

        # Apply tags filter
        tags = request.query_params.getlist("tags")
        if tags:
            volunteer_query = Q()
            learn_serve_query = Q()

            for tag in tags:
                volunteer_query |= Q(_interests__value_en__icontains=tag) | Q(
                    _interests__value_ar__icontains=tag
                )
                learn_serve_query |= Q(_interests__value_en__icontains=tag) | Q(
                    _interests__value_ar__icontains=tag
                )

            volunteer_opportunities = volunteer_opportunities.filter(
                volunteer_query
            ).distinct()
            learn_serve_opportunities = learn_serve_opportunities.filter(
                learn_serve_query
            ).distinct()

        # Serialize the opportunity data
        serialized_volunteer = VolunteerOpportunitySerializer(
            volunteer_opportunities, many=True, context={"request": request}
        ).data
        serialized_learn_serve = LearnServeOpportunitySerializer(
            learn_serve_opportunities, many=True, context={"request": request}
        ).data

        # Combine and sort data
        combined_data = serialized_volunteer + serialized_learn_serve

        # Priority order: Upcoming (1), In-Progress (2), Completed (3)
        order = {"upcoming": 1, "in_progress": 2, "completed": 3}

        def _normalize_status(s):
            if not s:
                return ""
            s = s.strip().lower()
            s = s.replace("-", "_").replace(" ", "_")
            if s == "inprogress":
                s = "in_progress"
            return s

        def _get_sort_key(item):
            """
            Sort key function:
            - Primary: Status priority (upcoming=1, in_progress=2, completed=3)
            - Secondary: For completed items, sort by end_date DESC (newest first)
            """
            status = _normalize_status(item.get("opportunity_status"))
            priority = order.get(status, 99)

            # For completed items, add end_date as secondary sort (negated for DESC)
            if status == "completed":
                end_date = item.get("end_date")
                if end_date:
                    # Convert to sortable format and negate for descending order
                    # Using negative timestamp so newer dates come first
                    try:
                        from datetime import datetime

                        date_obj = datetime.fromisoformat(str(end_date).replace("Z", "+00:00"))
                        return (priority, -date_obj.timestamp())
                    except (ValueError, AttributeError):
                        return (priority, 0)
                return (priority, 0)

            return (priority, 0)

        combined_data.sort(key=_get_sort_key)

        # Apply pagination if requested
        page_param = request.query_params.get("page")
        limit_param = request.query_params.get("limit")
        if page_param or limit_param:
            paginator = self.pagination_class()
            try:
                page = paginator.paginate_queryset(combined_data, request, view=self)
                if page is not None:
                    return paginator.get_paginated_response(page)
            except Exception as e:  # noqa
                pass

        return CustomResponse(
            data=combined_data,
            message_en="Opportunities retrieved successfully",
            message_ar="تم استرداد الفرص بنجاح",
            status_code=status.HTTP_200_OK,
        )


class LearnServeOpportunityTimeSlotViewSet(viewsets.ModelViewSet):
    serializer_class = LearnServeOpportunityTimeSlotSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ["date"]
    pagination_class = CustomPagination

    def get_queryset(self):
        opportunity_id = self.request.query_params.get("opportunity_id")
        if not opportunity_id:
            return LearnServeOpportuntiyTimeSlot.objects.none()

        # Get all time slots for the opportunity
        time_slots = LearnServeOpportuntiyTimeSlot.objects.filter(
            opportunity_id=opportunity_id, is_deleted=False
        ).select_related("opportunity")

        # Filter time slots that have available capacity
        available_time_slots = []
        for time_slot in time_slots:
            # Count registrations with this time slot
            registrations_count = LearnServeOpportunityAssignment.objects.filter(
                time_slot=time_slot, is_deleted=False
            ).count()

            # Add time slot to result if it has capacity
            if registrations_count < time_slot.participants_needed:
                available_time_slots.append(time_slot.id)

        return time_slots.filter(id__in=available_time_slots)

    def _get_remaining_participants(self, opportunity):
        """Helper method to calculate remaining participants."""
        total_existing = (
            LearnServeOpportuntiyTimeSlot.objects.filter(opportunity=opportunity).aggregate(
                total=models.Sum("participants_needed")
            )["total"]
            or 0
        )
        return opportunity.participants_needed - total_existing

    def list(self, request, *args, **kwargs):
        try:
            queryset = self.filter_queryset(self.get_queryset())
            opportunity_id = request.query_params.get("opportunity_id")
            if not opportunity_id:
                raise ValidationError(
                    {
                        "opportunity_id": {
                            "en": "Opportunity ID is required.",
                            "ar": "معرف الفرصة مطلوب.",
                        }
                    }
                )
            opportunity = get_object_or_404(LearnServeOpportunity, id=opportunity_id)

            page = self.paginate_queryset(queryset)
            remaining = self._get_remaining_participants(opportunity)

            if page is not None:
                serializer = self.get_serializer(page, many=True)
                response = self.get_paginated_response(serializer.data)
                # Add remaining participants to meta
                response.data["meta"]["remaining_participants"] = remaining
                return response

            serializer = self.get_serializer(queryset, many=True)
            return CustomResponse(
                data=serializer.data,
                message_en="Time slots retrieved successfully",
                message_ar="تم استرداد الفترات الزمنية بنجاح",
                status_code=status.HTTP_200_OK,
                meta={"remaining_participants": remaining},
            )
        except ValidationError as e:
            return CustomResponse(
                data=None,
                message_en="Validation error occurred.",
                message_ar="حدث خطأ في التحقق.",
                status_code=status.HTTP_400_BAD_REQUEST,
                errors=e.detail,
            )
        except Exception as e:
            return CustomResponse(
                data=None,
                message_en="An unexpected error occurred.",
                message_ar="حدث خطأ غير متوقع.",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                errors={"error": {"en": str(e), "ar": str(e)}},
            )

    def retrieve(self, request, *args, **kwargs):
        try:
            instance = self.get_object()
            opportunity = instance.opportunity
            serializer = self.get_serializer(instance)
            remaining = self._get_remaining_participants(opportunity)
            return CustomResponse(
                data=serializer.data,
                message_en="Time slot retrieved successfully",
                message_ar="تم استرداد الفترة الزمنية بنجاح",
                status_code=status.HTTP_200_OK,
                meta={"remaining_participants": remaining},
            )
        except ValidationError as e:
            return CustomResponse(
                data=None,
                message_en="Validation error occurred.",
                message_ar="حدث خطأ في التحقق.",
                status_code=status.HTTP_400_BAD_REQUEST,
                errors=e.detail,
            )
        except Exception as e:
            return CustomResponse(
                data=None,
                message_en="An unexpected error occurred.",
                message_ar="حدث خطأ غير متوقع.",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                errors={"error": {"en": str(e), "ar": str(e)}},
            )

    def perform_create(self, serializer):
        """
        Perform the create operation after validation.
        """
        opportunity = serializer.validated_data["opportunity"]
        if opportunity.created_by != self.request.user:
            raise ValidationError(
                {
                    "permission": {
                        "en": "Only the opportunity creator can create time slots.",
                        "ar": "يمكن فقط لمنشئ الفرصة إنشاء الفترات الزمنية.",
                    }
                }
            )
        serializer.save()

    def create(self, request, *args, **kwargs):
        try:
            serializer = self.get_serializer(data=request.data, context={"request": request})
            serializer.is_valid(raise_exception=True)
            self.perform_create(serializer)
            return CustomResponse(
                data=serializer.data,
                message_en="Time slot created successfully",
                message_ar="تم إنشاء الفترة الزمنية بنجاح",
                status_code=status.HTTP_201_CREATED,
            )
        except ValidationError as e:
            return CustomResponse(
                data=None,
                message_en="Validation error occurred.",
                message_ar="حدث خطأ في التحقق.",
                status_code=status.HTTP_400_BAD_REQUEST,
                errors=e.detail,
            )
        except Exception as e:
            return CustomResponse(
                data=None,
                message_en="An unexpected error occurred.",
                message_ar="حدث خطأ غير متوقع.",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                errors={"error": {"en": str(e), "ar": str(e)}},
            )

    def perform_update(self, serializer):
        """
        Perform the update operation after validation.
        """
        instance = self.get_object()
        if instance.opportunity.created_by != self.request.user:
            raise ValidationError(
                {
                    "permission": {
                        "en": "Only the opportunity creator can update time slots.",
                        "ar": "يمكن فقط لمنشئ الفرصة تحديث الفترات الزمنية.",
                    }
                }
            )
        serializer.save()

    def update(self, request, *args, **kwargs):
        try:
            partial = kwargs.pop("partial", False)
            instance = self.get_object()
            serializer = self.get_serializer(
                instance, data=request.data, partial=partial, context={"request": request}
            )
            serializer.is_valid(raise_exception=True)
            self.perform_update(serializer)
            return CustomResponse(
                data=serializer.data,
                message_en="Time slot updated successfully",
                message_ar="تم تحديث الفترة الزمنية بنجاح",
                status_code=status.HTTP_200_OK,
            )
        except ValidationError as e:
            return CustomResponse(
                data=None,
                message_en="Validation error occurred.",
                message_ar="حدث خطأ في التحقق.",
                status_code=status.HTTP_400_BAD_REQUEST,
                errors=e.detail,
            )
        except Exception as e:
            return CustomResponse(
                data=None,
                message_en="An unexpected error occurred.",
                message_ar="حدث خطأ غير متوقع.",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                errors={"error": {"en": str(e), "ar": str(e)}},
            )

    def destroy(self, request, *args, **kwargs):
        try:
            instance = self.get_object()
            if instance.opportunity.created_by != request.user:
                raise ValidationError(
                    {
                        "permission": {
                            "en": "Only the opportunity creator can delete time slots.",
                            "ar": "يمكن فقط لمنشئ الفرصة حذف الفترات الزمنية.",
                        }
                    }
                )  # Check if the time slot has any registrations
            if LearnServeOpportunityAssignment.objects.filter(
                time_slot=instance, is_deleted=False
            ).exists():
                return CustomResponse(
                    data=None,
                    message_en="Cannot delete time slot. Volunteers are registered in this time slot.",
                    message_ar="لا يمكن حذف الفترة الزمنية. المتطوعون مسجلون في هذه الفترة الزمنية.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

            # Hard delete instead of soft delete
            instance.delete()
            return CustomResponse(
                data=None,
                message_en="Time slot deleted successfully",
                message_ar="تم حذف الفترة الزمنية بنجاح",
                status_code=status.HTTP_204_NO_CONTENT,
            )
        except ValidationError as e:
            return CustomResponse(
                data=None,
                message_en="Validation error occurred.",
                message_ar="حدث خطأ في التحقق.",
                status_code=status.HTTP_400_BAD_REQUEST,
                errors=e.detail,
            )
        except Exception as e:
            return CustomResponse(
                data=None,
                message_en="An unexpected error occurred.",
                message_ar="حدث خطأ غير متوقع.",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                errors={"error": {"en": str(e), "ar": str(e)}},
            )


class LearnServeOpportunityRegistrationView(generics.CreateAPIView):
    serializer_class = LearnServeOpportunityRegistrationSerializer

    def _get_remaining_slots(self, opportunity):
        total_registrations = LearnServeOpportunityRegistration.objects.filter(
            opportunity=opportunity
        ).count()
        return max(0, opportunity.participants_needed - total_registrations)

    def create(self, request, *args, **kwargs):
        try:
            serializer = self.get_serializer(data=request.data, context={"request": request})
            serializer.is_valid(raise_exception=True)
            registration = serializer.save()  # noqa
            registration_time = timezone.now()

            opportunity = serializer.validated_data["opportunity"]

            # Send email to the registered user using Celery
            # Format opportunity times for proper Arabic AM/PM display
            start_time_ar = (
                format_datetime_for_locale(
                    timezone.datetime.combine(timezone.now().date(), opportunity.start_time),
                    locale="ar",
                    format_type="time_only",
                )
                if opportunity.start_time
                else None
            )

            end_time_ar = (
                format_datetime_for_locale(
                    timezone.datetime.combine(timezone.now().date(), opportunity.end_time),
                    locale="ar",
                    format_type="time_only",
                )
                if opportunity.end_time
                else None
            )

            start_time_en = (
                format_datetime_for_locale(
                    timezone.datetime.combine(timezone.now().date(), opportunity.start_time),
                    locale="en",
                    format_type="time_only",
                )
                if opportunity.start_time
                else None
            )

            end_time_en = (
                format_datetime_for_locale(
                    timezone.datetime.combine(timezone.now().date(), opportunity.end_time),
                    locale="en",
                    format_type="time_only",
                )
                if opportunity.end_time
                else None
            )

            context = {
                "user": request.user,
                "opportunity": opportunity,
                "link": opportunity.link,
                "start_time_ar": start_time_ar,
                "end_time_ar": end_time_ar,
                "start_time_en": start_time_en,
                "end_time_en": end_time_en,
            }
            send_dynamic_email(
                template_name="learn_serve_registration_confirmation",
                user=request.user,
                context=context,
            )

            # Create notification for the user
            # NOTIFICATION_KEY: YOUVE_SUCCESSFULLY_REGISTERED_FOR_ON
            create_notification_for_users(
                title_en=f"You've successfully registered for '{opportunity.title_en}' on {timezone.now().strftime('%B %d, %Y')}",
                title_ar=f"لقد سجلت بنجاح في '{opportunity.title_ar}' في {timezone.now().strftime('%d/%m/%Y')}",
                message_en=f"Your registration for this Learn & Share opportunity is confirmed. The opportunity is scheduled for {opportunity.start_date.strftime('%A, %B %d, %Y') if opportunity.start_date else 'the scheduled date'}. We look forward to your participation!",
                message_ar=f"تم تأكيد تسجيلك في فرصة التعلم والخدمة هذه. تم تحديد موعد الحدث في {opportunity.start_date.strftime('%d/%m/%Y') if opportunity.start_date else 'التاريخ المحدد'}. نتطلع إلى مشاركتك!",
                user_ids=[request.user.id],
            )

            # Send email notification to the opportunity creator
            registration_time_en = format_datetime_for_locale(
                registration_time, locale="en", format_type="full"
            )
            registration_time_ar = format_datetime_for_locale(
                registration_time, locale="ar", format_type="full"
            )

            context = {
                "opportunity": opportunity,
                "attendee": request.user,
                "registration_time_en": registration_time_en,
                "registration_time_ar": registration_time_ar,
            }
            send_dynamic_email(
                template_name="learn_serve_registration_creator_notification",
                user=opportunity.created_by,
                context=context,
            )

            # Create notification for the opportunity creator
            # NOTIFICATION_KEY: NEW_REGISTRATION_FOR_YOUR_OPPORTUNITY
            create_notification_for_users(
                title_en=f"New registration for your '{opportunity.title_en}' opportunity",
                title_ar=f"تسجيل جديد لفرصة '{opportunity.title_ar}'",
                message_en=f"{request.user.get_full_name()} has registered for your Learn & Share opportunity on {registration_time_en}.",
                message_ar=f"{request.user.get_full_name()} قام بالتسجيل في فرصة التطوع الخاصة بك في {registration_time_ar}.",
                user_ids=[opportunity.created_by.id],
            )

            remaining_slots = self._get_remaining_slots(opportunity)

            # Include age details in response
            user_age = calculate_age(request.user.birth_year)
            required_age_from = opportunity.from_age
            required_age_to = opportunity.to_age

            return CustomResponse(
                data=serializer.data,
                message_en="Successfully registered for the opportunity",
                message_ar="تم التسجيل بنجاح في الفرصة",
                status_code=status.HTTP_201_CREATED,
                meta={
                    "remaining_slots": remaining_slots,
                    "user_age": user_age,
                    "required_age_from": required_age_from,
                    "required_age_to": required_age_to,
                },
            )
        except ValidationError as e:
            return CustomResponse(
                data=None,
                message_en="Validation error occurred.",
                message_ar="حدث خطأ في التحقق.",
                status_code=status.HTTP_400_BAD_REQUEST,
                errors=e.detail,
            )
        except Exception as e:
            return CustomResponse(
                data=None,
                message_en="An unexpected error occurred.",
                message_ar="حدث خطأ غير متوقع.",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                errors={"error": {"en": str(e), "ar": str(e)}},
            )


class LearnServeUnregisterView(generics.GenericAPIView):
    serializer_class = LearnServeUnregisterSerializer
    permission_classes = [IsAuthenticated]

    def delete(self, request, opportunity_id, user_id):
        try:
            serializer = self.get_serializer(
                data={
                    "opportunity_id": opportunity_id,
                    "user_id": user_id,
                },
                context={"request": request},
            )
            serializer.is_valid(raise_exception=True)
            data = serializer.save()

            return CustomResponse(
                data=data,
                message_en="User successfully removed from the opportunity.",
                message_ar="تمت إزالة المستخدم من الفرصة بنجاح.",
                status_code=status.HTTP_200_OK,
            )

        except ValidationError as e:
            return CustomResponse(
                data=None,
                message_en="Validation error occurred.",
                message_ar="حدث خطأ في التحقق.",
                status_code=status.HTTP_400_BAD_REQUEST,
                errors=e.detail,
            )
        except Exception as e:
            return CustomResponse(
                data=None,
                message_en="Something went wrong.",
                message_ar="حدث خطأ غير متوقع.",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                errors={"error": {"en": str(e), "ar": str(e)}},
            )


class LearnServeOpportunityRegistrationListView(generics.ListAPIView):
    serializer_class = LearnServeOpportunityListRegistrationSerializer
    pagination_class = CustomPagination

    def get_queryset(self):
        opportunity_id = self.kwargs.get("opportunity_id")
        opportunity = get_object_or_404(LearnServeOpportunity, id=opportunity_id)

        # Check if the user is the opportunity creator
        if opportunity.created_by != self.request.user:
            return LearnServeOpportunityRegistration.objects.none()

        queryset = LearnServeOpportunityRegistration.objects.filter(
            opportunity_id=opportunity_id
        ).select_related("user", "opportunity")

        # Search by name (first_name or last_name)
        search_query = self.request.query_params.get("search", None)

        if search_query:
            queryset = queryset.annotate(
                full_name=Concat(
                    models.F("user__first_name"),
                    models.Value(" "),
                    models.F("user__last_name"),
                )
            ).filter(
                Q(user__first_name__icontains=search_query)
                | Q(user__last_name__icontains=search_query)
                | Q(full_name__icontains=search_query)
            )

        return queryset

    def list(self, request, *args, **kwargs):
        # Check for download flag
        download = self.request.query_params.get("download", "false").lower() == "true"
        opportunity_id = self.kwargs.get("opportunity_id")
        all_data = self.request.query_params.get("all_data", "false").lower() == "true"
        # Get the filtered queryset
        queryset = self.filter_queryset(self.get_queryset())

        if download:
            if not opportunity_id:
                return CustomResponse(
                    message_en="Opportunity ID is required to download registrations.",
                    message_ar="مطلوب معرف الفرصة لتنزيل التسجيلات.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

            if not queryset.exists():
                return CustomResponse(
                    message_en="No registrations found to generate an Excel file.",
                    message_ar="لم يتم العثور على تسجيلات لإنشاء ملف Excel.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

            try:
                # Determine opportunity type (assuming this is a LearnServe viewset)
                opportunity = LearnServeOpportunity.objects.get(id=opportunity_id)
                if opportunity.created_by != request.user:
                    return CustomResponse(
                        message_en="You are not authorized to download this data.",
                        message_ar="أنت غير مصرح لك بتنزيل هذه البيانات.",
                        status_code=status.HTTP_403_FORBIDDEN,
                    )

                # Generate Excel file
                workbook = openpyxl.Workbook()
                worksheet = workbook.active
                worksheet.title = "Volunteers"

                if all_data:
                    # Define headers for all data
                    headers = [
                        "Volunteer Name",
                        "Contact Number",
                        "Email",
                        "Civil ID",
                        "Emergency Contact Name",
                        "Emergency Contact Phone",
                        "Emergency Contact Civil ID",
                        "Relationship",
                    ]

                    worksheet.append(headers)

                    # Set column widths
                    column_widths = {
                        "A": 20,
                        "B": 20,
                        "C": 25,
                        "D": 15,
                        "E": 25,
                        "F": 25,
                        "G": 25,
                        "H": 20,
                    }
                    for col, width in column_widths.items():
                        worksheet.column_dimensions[col].width = width

                    # Populate Excel with data from the filtered queryset
                    for registration in queryset:
                        user = registration.user
                        # Check if volunteer was under 18 at registration
                        is_minor = False
                        if user.dob and registration.registration_date:
                            reg_date = registration.registration_date.date()
                            age_at_reg = (
                                reg_date.year
                                - user.dob.year
                                - (
                                    (reg_date.month, reg_date.day)
                                    < (user.dob.month, user.dob.day)
                                )
                            )
                            is_minor = age_at_reg < 18

                        row = [
                            user.get_full_name() or user.username,
                            (user.country_code or "") + " " + (user.phone_number or ""),
                            user.email,
                            user.civil_id or "-",
                            user.emergency_contact_name or "-" if is_minor else "-",
                            (
                                (user.emergency_contact_country_code or "")
                                + " "
                                + (user.emergency_contact_phone or "")
                                if user.emergency_contact_phone
                                else "-"
                            )
                            if is_minor
                            else "-",
                            user.emergency_contact_civil_id or "-" if is_minor else "-",
                            (
                                user.emergency_contact_relationship.value_en
                                if user.emergency_contact_relationship
                                else "-"
                            )
                            if is_minor
                            else "-",
                        ]
                        worksheet.append(row)

                    # Save to BytesIO buffer
                    buffer = BytesIO()
                    workbook.save(buffer)
                    buffer.seek(0)

                    # Updated lines start here
                    # Generate the filename
                    filename = "List of Registered Volunteers.xlsx"
                    # Use STORAGE_PATH from settings and include opportunity_id in the path (assuming learn_serve)
                    file_path = os.path.join(
                        settings.STORAGE_PATH,
                        "learn_serve_opportunity_sheets",
                        str(opportunity_id),
                        filename,
                    )
                    # Updated lines end here

                    # Delete existing file to avoid stale cache
                    if default_storage.exists(file_path):
                        default_storage.delete(file_path)
                    # Save to storage (e.g., S3/MinIO)
                    default_storage.save(file_path, ContentFile(buffer.getvalue()))
                    download_url = default_storage.url(file_path)

                    return JsonResponse({"downloadUrl": download_url})

                else:
                    # Define headers for learn_serve
                    headers = [
                        "Volunteer Name",
                        "Attendance",
                        "Civil ID",
                        "Emergency Contact Name",
                        "Emergency Contact Phone",
                        "Emergency Contact Civil ID",
                        "Relationship",
                    ]
                    worksheet.append(headers)

                    # Set column widths
                    column_widths = {
                        "A": 20,
                        "B": 15,
                        "C": 15,
                        "D": 25,
                        "E": 25,
                        "F": 25,
                        "G": 20,
                    }
                    for col, width in column_widths.items():
                        worksheet.column_dimensions[col].width = width

                    # Populate Excel with data from the filtered queryset
                    for registration in queryset:
                        user = registration.user
                        # Check if volunteer was under 18 at registration
                        is_minor = False
                        if user.dob and registration.registration_date:
                            reg_date = registration.registration_date.date()
                            age_at_reg = (
                                reg_date.year
                                - user.dob.year
                                - (
                                    (reg_date.month, reg_date.day)
                                    < (user.dob.month, user.dob.day)
                                )
                            )
                            is_minor = age_at_reg < 18

                        row = [
                            user.get_full_name() or user.username,
                            "Attended" if registration.is_attended else "Not Attended",
                            user.civil_id or "-",
                            user.emergency_contact_name or "-" if is_minor else "-",
                            (
                                (user.emergency_contact_country_code or "")
                                + " "
                                + (user.emergency_contact_phone or "")
                                if user.emergency_contact_phone
                                else "-"
                            )
                            if is_minor
                            else "-",
                            user.emergency_contact_civil_id or "-" if is_minor else "-",
                            (
                                user.emergency_contact_relationship.value_en
                                if user.emergency_contact_relationship
                                else "-"
                            )
                            if is_minor
                            else "-",
                        ]
                        worksheet.append(row)

                    # Save to BytesIO buffer
                    buffer = BytesIO()
                    workbook.save(buffer)
                    buffer.seek(0)

                    # Updated lines start here
                    # Generate the filename
                    filename = "List of Registered Volunteers.xlsx"
                    # Use STORAGE_PATH from settings and include opportunity_id in the path (assuming learn_serve)
                    file_path = os.path.join(
                        settings.STORAGE_PATH,
                        "learn_serve_opportunity_sheets",
                        str(opportunity_id),
                        filename,
                    )
                    # Updated lines end here

                    # Delete existing file to avoid stale cache
                    if default_storage.exists(file_path):
                        default_storage.delete(file_path)
                    # Save to storage (e.g., S3/MinIO)
                    default_storage.save(file_path, ContentFile(buffer.getvalue()))
                    download_url = default_storage.url(file_path)

                    return JsonResponse({"downloadUrl": download_url})

            except LearnServeOpportunity.DoesNotExist:
                return CustomResponse(
                    message_en=f"Learn Share Opportunity with ID {opportunity_id} not found.",
                    message_ar=f"فرصة التعلم والخدمة ذات المعرف {opportunity_id} غير موجودة.",
                    status_code=status.HTTP_404_NOT_FOUND,
                )
            except Exception as e:
                return CustomResponse(
                    message_en=f"Failed to generate Excel file: {str(e)}",
                    message_ar=f"فشل في إنشاء ملف Excel: {str(e)}",
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                )

        # Default list response with pagination
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = self.get_serializer(queryset, many=True)
        return CustomResponse(
            data=serializer.data,
            message_en="Registered volunteers retrieved successfully",
            message_ar="تم استرداد المتطوعين المسجلين بنجاح",
            status_code=status.HTTP_200_OK,
        )


class UpdateAttendanceView(generics.UpdateAPIView):
    serializer_class = UpdateAttendanceSerializer

    def get_queryset(self):
        opportunity_id = self.kwargs.get("opportunity_id")
        opportunity = get_object_or_404(LearnServeOpportunity, id=opportunity_id)

        # Check if the user is the opportunity creator
        if opportunity.created_by != self.request.user:
            return LearnServeOpportunityRegistration.objects.none()

        return LearnServeOpportunityRegistration.objects.filter(opportunity_id=opportunity_id)

    def update(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        opportunity_id = self.kwargs.get("opportunity_id")  # noqa
        mark_all = serializer.validated_data.get("mark_all")
        registration_ids = serializer.validated_data.get("registration_ids")
        is_attended = serializer.validated_data["is_attended"]

        # Determine which registrations to update
        if mark_all:
            registrations = self.get_queryset()
        else:
            registrations = self.get_queryset().filter(id__in=registration_ids)

        # Capture user IDs before update to trigger sync
        user_ids = list(registrations.values_list("user_id", flat=True))

        # Update is_attended for the selected registrations
        updated_count = registrations.update(is_attended=is_attended)

        # Trigger real-time sync for volunteers
        for u_id in user_ids:
            sync_user_task.delay(u_id)

        # Trigger sync for the organization that created the opportunity
        try:
            opportunity = LearnServeOpportunity.objects.filter(id=opportunity_id).first()
            if opportunity:
                sync_user_task.delay(opportunity.created_by_id)
        except Exception as e:
            logger.error(
                f"Error triggering sync for organization in UpdateAttendanceView: {e}"
            )

        return CustomResponse(
            data={"updated_count": updated_count},
            message_en=f"Successfully updated attendance for {updated_count} registration(s)",
            message_ar=f"تم تحديث الحضور بنجاح لـ {updated_count} تسجيل(ات)",
            status_code=status.HTTP_200_OK,
        )


class OpportunityFeedbackViewSet(viewsets.ModelViewSet):
    queryset = OpportunityFeedback.objects.filter(is_deleted=False)
    serializer_class = OpportunityFeedbackSerializer
    pagination_class = None  # Disable pagination entirely

    def get_permissions(self):
        if self.action in ["list", "retrieve"]:
            permission_classes = [permissions.AllowAny]
        else:
            permission_classes = [permissions.IsAuthenticated]
        return [permission() for permission in permission_classes]

    def get_queryset(self):
        queryset = self.queryset
        opportunity_id = self.request.query_params.get("opportunity_id")
        if opportunity_id:
            queryset = queryset.filter(
                learn_serve_opportunity=opportunity_id, is_deleted=False
            )
        return queryset

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        serializer = self.get_serializer(queryset, many=True)
        return CustomResponse(
            message_en="Data retrieved successfully",
            message_ar="تم استرجاع البيانات بنجاح",
            data=serializer.data,
            meta={"timestamp": timezone.now().isoformat()},
            status_code=status.HTTP_200_OK,
        )

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        if instance.user != request.user:
            return CustomResponse(
                message_en="You can only update your own feedback.",
                message_ar="يمكنك فقط تحديث ملاحظاتك الخاصة.",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        return super().update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        if instance.user != request.user:
            message_en = "You can only delete your own feedback."
            message_ar = "يمكنك فقط حذف ملاحظاتك الخاصة."
            return CustomResponse(
                message_en=message_en,
                message_ar=message_ar,
                status_code=status.HTTP_403_FORBIDDEN,
            )
        instance.is_deleted = True
        instance.deleted_at = timezone.now()
        instance.save()
        return CustomResponse(
            message_en="Feedback deleted successfully.",
            message_ar="تم حذف الملاحظات بنجاح.",
            status_code=status.HTTP_204_NO_CONTENT,
        )


class FeedbackLikeView(APIView):
    def post(self, request, feedback_id):
        feedback = get_object_or_404(OpportunityFeedback, id=feedback_id, is_deleted=False)
        if not request.user.is_authenticated:
            return CustomResponse(
                message="You must be logged in to like a feedback.",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )
        like, created = FeedbackLike.objects.get_or_create(
            user=request.user, feedback=feedback
        )

        if not created:
            like.is_liked = not like.is_liked
            like.save()
        else:
            like.is_liked = True
            like.save()

        feedback.is_read = True
        feedback.save()

        serializer = FeedbackLikeSerializer(like)
        return CustomResponse(
            data=serializer.data,
            message_en="Feedback like status updated successfully.",
            message_ar="تم تحديث حالة الإعجاب بالملاحظات بنجاح.",
            status_code=status.HTTP_200_OK,
        )


def validate_uuid_or_none(raw_value):
    """
    Validates a scanned QR value.
    - Returns the cleaned UUID string if valid
    - Returns None if invalid
    """
    if not raw_value:
        return None

    # Make sure it's a string and strip spaces or quotes
    value = str(raw_value).strip().strip('"').strip("'")

    try:
        return str(uuid.UUID(value))
    except ValueError:
        return None


class VolunteerAttendanceView(APIView):
    """
    API View to handle volunteer QR code scanning for attendance tracking.
    POST: Scan a volunteer's QR code to record entry/exit time automatically
    """

    permission_classes = [IsAuthenticated]

    def post(self, request):
        opportunity_id = request.data.get("opportunity_id")
        event_id = request.data.get("event_id")
        volunteer_uuid = request.data.get("volunteer_uuid")
        volunteer_ids = request.data.get("volunteer_ids")

        # NEW: Optional attendance date
        # If passed → attendance will be marked for this date and all date validations will be skipped
        attendance_date_str = request.data.get("attendance_date")
        if attendance_date_str:
            try:
                attendance_date = date.fromisoformat(attendance_date_str)
            except ValueError:
                return CustomResponse(
                    message_en="Invalid attendance_date format. Use YYYY-MM-DD.",
                    message_ar="صيغة تاريخ الحضور غير صالحة. استخدم YYYY-MM-DD.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )
        else:
            attendance_date = date.today()

        # BASIC VALIDATION
        if not opportunity_id and not event_id:
            return CustomResponse(
                message_en="Either 'opportunity_id' or 'event_id' must be provided.",
                message_ar="يجب توفير إما 'opportunity_id' أو 'event_id'.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        if opportunity_id and event_id:
            return CustomResponse(
                message_en="Only one of 'opportunity_id' or 'event_id' must be provided.",
                message_ar="يجب توفير واحد فقط من 'opportunity_id' أو 'event_id'.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        if not volunteer_uuid and not volunteer_ids:
            return CustomResponse(
                message_en="Either 'volunteer_uuid' or 'volunteer_ids' must be provided.",
                message_ar="يجب توفير 'volunteer_uuid' أو 'volunteer_ids'.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        if volunteer_uuid and volunteer_ids:
            return CustomResponse(
                message_en="Only one of 'volunteer_uuid' or 'volunteer_ids' should be provided.",
                message_ar="يجب توفير واحد فقط من 'volunteer_uuid' أو 'volunteer_ids'.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        uuids = [volunteer_uuid] if volunteer_uuid else volunteer_ids
        is_single_scan = len(uuids) == 1

        # OPPORTUNITY FLOW
        if opportunity_id:
            try:
                opportunity = VolunteerOpportunity.objects.get(
                    id=opportunity_id, is_deleted=False
                )
            except VolunteerOpportunity.DoesNotExist:
                return CustomResponse(
                    message_en="Opportunity does not exist.",
                    message_ar="الفرصة غير موجودة.",
                    status_code=status.HTTP_404_NOT_FOUND,
                )

            # DATE VALIDATION SKIPPED IF attendance_date PASSED
            if not attendance_date_str:
                if opportunity.start_date and opportunity.end_date:
                    if not (opportunity.start_date <= attendance_date <= opportunity.end_date):
                        return CustomResponse(
                            message_en="You cannot record attendance before or after the opportunity dates",
                            message_ar="لا يمكنك تسجيل الحضور قبل أو بعد تواريخ الفرصة",
                            status_code=status.HTTP_400_BAD_REQUEST,
                        )
                elif opportunity.start_date:
                    if attendance_date != opportunity.start_date:
                        return CustomResponse(
                            message_en="Attendance can only be recorded on the scheduled date.",
                            message_ar="يمكن تسجيل الحضور فقط في التاريخ المحدد.",
                            status_code=status.HTTP_400_BAD_REQUEST,
                        )

            # Permission check
            if not (
                opportunity.created_by == request.user
                or ScanPermission.objects.filter(
                    user=request.user, opportunity=opportunity, is_allowed=True
                ).exists()
            ):
                return CustomResponse(
                    message_en="You don't have permission to manage attendance for this opportunity.",
                    message_ar="ليس لديك إذن لإدارة الحضور لهذه الفرصة.",
                    status_code=status.HTTP_403_FORBIDDEN,
                )

            responses = []
            for raw_uuid in uuids:
                valid_uuid = validate_uuid_or_none(raw_uuid)
                if not valid_uuid:
                    if is_single_scan:
                        return CustomResponse(
                            message_en="Scanned QR code is not valid.",
                            message_ar="رمز QR الممسوح غير صالح.",
                            status_code=status.HTTP_400_BAD_REQUEST,
                        )
                    responses.append({"uuid": raw_uuid, "status": "invalid"})
                    continue

                volunteer = VolunteerProfile.objects.filter(uuid=valid_uuid).first()
                if not volunteer:
                    if is_single_scan:
                        return CustomResponse(
                            message_en="Volunteer does not exist in the platform.",
                            message_ar="المتطوع غير موجود في المنصة.",
                            status_code=status.HTTP_404_NOT_FOUND,
                        )
                    responses.append({"uuid": valid_uuid, "status": "not_found"})
                    continue

                registration = VolunteerOpportunityRegistration.objects.filter(
                    opportunity=opportunity, user=volunteer.user
                ).first()
                if not registration:
                    if is_single_scan:
                        return CustomResponse(
                            message_en="This user is not registered for this opportunity.",
                            message_ar="هذا المستخدم غير مسجل لهذه الفرصة.",
                            status_code=status.HTTP_400_BAD_REQUEST,
                        )
                    responses.append({"uuid": valid_uuid, "status": "not_registered"})
                    continue

                # Prevent duplicate attendance on same day
                if VolunteerOpportunityAttendance.objects.filter(
                    registration=registration, attended_date=attendance_date, is_attended=True
                ).exists():
                    if is_single_scan:
                        return CustomResponse(
                            message_en="Attendance already recorded for today.",
                            message_ar="تم تسجيل الحضور بالفعل لهذا اليوم.",
                            status_code=status.HTTP_409_CONFLICT,
                        )
                    responses.append({"uuid": valid_uuid, "status": "already_attended"})
                    continue
                # Record attendance
                with transaction.atomic():
                    attendance = VolunteerOpportunityAttendance.objects.create(
                        registration=registration, attended_date=attendance_date
                    )
                    hours_to_add = attendance.total_hours or 0
                    volunteer.total_volunteer_hours += hours_to_add
                    volunteer.save(update_fields=["total_volunteer_hours"])

                    stat, created = VolunteerStatistics.objects.get_or_create(
                        user=volunteer.user,
                        year=attendance_date.year,
                        month=attendance_date.month,
                        defaults={
                            "volunteer_hours": hours_to_add,
                            "opportunities_participated": 0,
                            "opportunities_organized": 0,
                            "certificates_earned": 0,
                        },
                    )
                    if not created:
                        stat.volunteer_hours += hours_to_add
                        stat.save(update_fields=["volunteer_hours"])

                # Trigger real-time sync for volunteer and organization
                sync_user_task.delay(volunteer.user.id)
                sync_user_task.delay(opportunity.created_by_id)

                if is_single_scan:
                    return CustomResponse(
                        message_en="Attendance recorded successfully.",
                        message_ar="تم تسجيل الحضور بنجاح.",
                        status_code=status.HTTP_200_OK,
                    )

                responses.append({"uuid": valid_uuid, "status": "success"})

            if any(r["status"] == "success" for r in responses):
                return CustomResponse(
                    message_en="Attendance recorded successfully for one or more volunteers.",
                    message_ar="تم تسجيل الحضور بنجاح لمتطوع واحد أو أكثر.",
                    status_code=status.HTTP_200_OK,
                )
            return CustomResponse(
                message_en="No attendance recorded. Please check scanned codes.",
                message_ar="لم يتم تسجيل أي حضور. يرجى التحقق من الرموز الممسوحة.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        # EVENT FLOW
        if event_id:
            try:
                event = Event.objects.get(id=event_id, is_deleted=False)
            except Event.DoesNotExist:
                return CustomResponse(
                    message_en="Event does not exist.",
                    message_ar="الحدث غير موجود.",
                    status_code=status.HTTP_404_NOT_FOUND,
                )

            # DATE VALIDATION SKIPPED IF attendance_date PASSED
            if not attendance_date_str:
                if event.start_date and event.end_date:
                    if not (event.start_date <= attendance_date <= event.end_date):
                        return CustomResponse(
                            message_en="You cannot record attendance before or after the opportunity dates",
                            message_ar="لا يمكنك تسجيل الحضور قبل أو بعد تواريخ الفرصة",
                            status_code=status.HTTP_400_BAD_REQUEST,
                        )
                elif event.start_date:
                    if attendance_date != event.start_date:
                        return CustomResponse(
                            message_en="Attendance can only be recorded on the scheduled date.",
                            message_ar="يمكن تسجيل الحضور فقط في التاريخ المحدد.",
                            status_code=status.HTTP_400_BAD_REQUEST,
                        )

            if not (
                event.created_by.user == request.user
                or ScanPermission.objects.filter(
                    user=request.user, event=event, is_allowed=True
                ).exists()
            ):
                return CustomResponse(
                    message_en="You don't have permission to manage attendance for this event.",
                    message_ar="ليس لديك إذن لإدارة الحضور لهذا الحدث.",
                    status_code=status.HTTP_403_FORBIDDEN,
                )

            responses = []
            for raw_uuid in uuids:
                valid_uuid = validate_uuid_or_none(raw_uuid)
                if not valid_uuid:
                    if is_single_scan:
                        return CustomResponse(
                            message_en="Scanned QR code is not valid.",
                            message_ar="رمز QR الممسوح غير صالح.",
                            status_code=status.HTTP_400_BAD_REQUEST,
                        )
                    responses.append({"uuid": raw_uuid, "status": "invalid"})
                    continue

                volunteer = VolunteerProfile.objects.filter(uuid=valid_uuid).first()
                if not volunteer:
                    if is_single_scan:
                        return CustomResponse(
                            message_en="Volunteer does not exist in the platform.",
                            message_ar="المتطوع غير موجود في المنصة.",
                            status_code=status.HTTP_404_NOT_FOUND,
                        )
                    responses.append({"uuid": valid_uuid, "status": "not_found"})
                    continue

                registration = EventRegistration.objects.filter(
                    event=event, user=volunteer.user
                ).first()
                if not registration:
                    if is_single_scan:
                        return CustomResponse(
                            message_en="This user is not registered for this event.",
                            message_ar="هذا المستخدم غير مسجل لهذه الفرصة.",
                            status_code=status.HTTP_400_BAD_REQUEST,
                        )
                    responses.append({"uuid": valid_uuid, "status": "not_registered"})
                    continue

                if EventOpportunityAttendance.objects.filter(
                    registration=registration, attended_date=attendance_date, is_attended=True
                ).exists():
                    if is_single_scan:
                        return CustomResponse(
                            message_en="Attendance already recorded for today.",
                            message_ar="تم تسجيل الحضور بالفعل لهذا اليوم.",
                            status_code=status.HTTP_409_CONFLICT,
                        )
                    responses.append({"uuid": valid_uuid, "status": "already_attended"})
                    continue

                with transaction.atomic():
                    attendance = EventOpportunityAttendance.objects.create(
                        registration=registration, attended_date=attendance_date
                    )
                    hours_to_add = attendance.total_hours or 0
                    volunteer.total_volunteer_hours += hours_to_add
                    volunteer.save(update_fields=["total_volunteer_hours"])

                    stat, created = VolunteerStatistics.objects.get_or_create(
                        user=volunteer.user,
                        year=attendance_date.year,
                        month=attendance_date.month,
                        defaults={
                            "volunteer_hours": hours_to_add,
                            "opportunities_participated": 0,
                            "opportunities_organized": 0,
                            "certificates_earned": 0,
                        },
                    )
                    if not created:
                        stat.volunteer_hours += hours_to_add
                        stat.save(update_fields=["volunteer_hours"])

                # Trigger real-time sync for volunteer and event organizer
                sync_user_task.delay(volunteer.user.id)
                sync_user_task.delay(event.created_by.user.id)

                if is_single_scan:
                    return CustomResponse(
                        message_en="Attendance recorded successfully.",
                        message_ar="تم تسجيل الحضور بنجاح.",
                        status_code=status.HTTP_200_OK,
                    )

                responses.append({"uuid": valid_uuid, "status": "success"})

            if any(r["status"] == "success" for r in responses):
                return CustomResponse(
                    message_en="Attendance recorded successfully for one or more volunteers.",
                    message_ar="تم تسجيل الحضور بنجاح لمتطوع واحد أو أكثر.",
                    status_code=status.HTTP_200_OK,
                )
            return CustomResponse(
                message_en="No attendance recorded. Please check scanned codes.",
                message_ar="لم يتم تسجيل أي حضور. يرجى التحقق من الرموز الممسوحة.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )


class VolunteerAttendanceHistoryView(generics.ListAPIView):
    """
    View to retrieve attendance history for volunteers or opportunities
    """

    serializer_class = VolunteerOpportunityAttendanceSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = CustomPagination

    def get_queryset(self):
        queryset = VolunteerOpportunityAttendance.objects.filter(is_deleted=False)

        # Filter by opportunity if provided
        opportunity_id = self.request.query_params.get("opportunity_id")
        if opportunity_id:
            queryset = queryset.filter(registration__opportunity_id=opportunity_id)

        # Filter by volunteer if provided
        volunteer_uuid = self.request.query_params.get("volunteer_uuid")
        if volunteer_uuid:
            queryset = queryset.filter(
                registration__user__volunteer_profile__uuid=volunteer_uuid
            )

        # Filter by registration if provided
        registration_id = self.request.query_params.get("registration_id")
        if registration_id:
            queryset = queryset.filter(registration_id=registration_id)

        # Filter by date range if provided
        start_date = self.request.query_params.get("start_date")
        if start_date:
            queryset = queryset.filter(attended_date__gte=start_date)

        end_date = self.request.query_params.get("end_date")
        if end_date:
            queryset = queryset.filter(attended_date__lte=end_date)

        # Ensure user has appropriate permissions
        user = self.request.user
        if not user.is_staff:
            # Regular users can only view attendance for:
            # 1. Opportunities they created (as organization)
            # 2. Their own volunteer attendance
            queryset = queryset.filter(
                Q(registration__opportunity__created_by=user)
                | Q(  # Opportunities they created
                    registration__user=user
                )  # Their own attendance
            )

        return queryset.order_by("-attended_date", "-entry_time")

    def list(self, request, *args, **kwargs):
        queryset = self.get_queryset()
        page = self.paginate_queryset(queryset)

        if page is not None:
            serializer = self.get_serializer(page, many=True)
            paginated_response = self.get_paginated_response(serializer.data)

            # Calculate total hours for the filtered data
            total_hours = queryset.aggregate(Sum("total_hours"))["total_hours__sum"] or 0

            # Add total hours to response data
            response_data = paginated_response.data
            response_data["total_hours"] = round(total_hours, 2)

            return CustomResponse(
                data=response_data,
                message_en="Attendance records retrieved successfully",
                message_ar="تم استرداد سجلات الحضور بنجاح",
                status_code=status.HTTP_200_OK,
            )

        serializer = self.get_serializer(queryset, many=True)
        total_hours = queryset.aggregate(Sum("total_hours"))["total_hours__sum"] or 0

        return CustomResponse(
            data={
                "results": serializer.data,
                "total_hours": round(total_hours, 2),
                "count": queryset.count(),
            },
            message_en="Attendance records retrieved successfully",
            message_ar="تم استرداد سجلات الحضور بنجاح",
            status_code=status.HTTP_200_OK,
        )


# need to create 1 api to delete all the time slots for learn serve opportunity, also check if the time slots are not used in any registration and in payload i will get the learnserve opportunity id without using serializer
class DeleteAllTimeSlotsView(APIView):
    permission_classes = [IsAuthenticated]

    def delete(self, request, opportunity_id):
        try:
            # Check if the user is the creator of the opportunity
            opportunity = get_object_or_404(
                LearnServeOpportunity, id=opportunity_id, created_by=request.user
            )

            # Check if any time slots are registered
            if LearnServeOpportunityAssignment.objects.filter(
                time_slot__opportunity=opportunity, is_deleted=False
            ).exists():
                return CustomResponse(
                    message_en="Cannot delete time slots. Volunteers are registered in these time slots.",
                    message_ar="لا يمكن حذف الفترات الزمنية. المتطوعون مسجلون في هذه الفترات الزمنية.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

            # Delete all time slots for the opportunity
            LearnServeOpportuntiyTimeSlot.objects.filter(opportunity=opportunity).delete()

            return CustomResponse(
                message_en="All time slots deleted successfully.",
                message_ar="تم حذف جميع الفترات الزمنية بنجاح.",
                status_code=status.HTTP_204_NO_CONTENT,
            )
        except Exception as e:
            return CustomResponse(
                message_en=f"An error occurred: {str(e)}",
                message_ar=f"حدث خطأ: {str(e)}",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
        except ValidationError as e:
            return CustomResponse(
                message_en="Validation error occurred.",
                message_ar="حدث خطأ في التحقق.",
                status_code=status.HTTP_400_BAD_REQUEST,
                errors=e.detail,
            )
        except ObjectDoesNotExist:
            return CustomResponse(
                message_en="Opportunity not found.",
                message_ar="لم يتم العثور على الفرصة.",
                status_code=status.HTTP_404_NOT_FOUND,
            )


class DeleteAllRolesView(APIView):
    permission_classes = [IsAuthenticated]

    def delete(self, request, opportunity_id):
        try:
            # Check if the user is the creator of the opportunity
            opportunity = get_object_or_404(
                VolunteerOpportunity,
                id=opportunity_id,
                created_by=request.user,
                is_deleted=False,
            )

            # Check if any roles are assigned to volunteers
            if VolunteerOpportunityAssignment.objects.filter(
                role__opportunity=opportunity, is_deleted=False
            ).exists():
                return CustomResponse(
                    message_en="Cannot delete roles. Volunteers are assigned to these roles.",
                    message_ar="لا يمكن حذف الأدوار. المتطوعون معينون في هذه الأدوار.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

            # Delete all roles for the opportunity
            VolunteerOpportunityRole.objects.filter(opportunity=opportunity).delete()

            return CustomResponse(
                message_en="All roles deleted successfully.",
                message_ar="تم حذف جميع الأدوار بنجاح.",
                status_code=status.HTTP_204_NO_CONTENT,
            )
        except Exception as e:
            return CustomResponse(
                message_en=f"An error occurred: {str(e)}",
                message_ar=f"حدث خطأ: {str(e)}",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
        except ValidationError as e:
            return CustomResponse(
                message_en="Validation error occurred.",
                message_ar="حدث خطأ في التحقق.",
                status_code=status.HTTP_400_BAD_REQUEST,
                errors=e.detail,
            )
        except ObjectDoesNotExist:
            return CustomResponse(
                message_en="Opportunity not found.",
                message_ar="لم يتم العثور على الفرصة.",
                status_code=status.HTTP_404_NOT_FOUND,
            )


class DeleteOpportunityImageView(APIView):
    """
    API View to delete specific opportunity images.
    Accepts a list of image IDs to delete and the opportunity type.
    type parameter options: "volunteer" or "learnserve"
    """

    permission_classes = [IsAuthenticated]

    def delete(self, request):
        try:
            image_ids = request.data.get("image_ids", [])
            opportunity_type = request.data.get("type", "volunteer").lower()

            if not image_ids or not isinstance(image_ids, list):
                return CustomResponse(
                    message_en="A list of image IDs is required.",
                    message_ar="مطلوب قائمة بمعرفات الصور.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

            if opportunity_type not in ["volunteer", "learnserve"]:
                return CustomResponse(
                    message_en="Invalid opportunity type. Must be either 'volunteer' or 'learnshare'.",
                    message_ar="نوع الفرصة غير صالح. يجب أن يكون إما 'volunteer' أو 'learnshare'.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

            deleted_count = 0
            errors = []

            for img_id in image_ids:
                try:
                    # Find the image
                    image = OpportunityImage.objects.get(id=img_id)

                    # Check if the opportunity exists
                    if opportunity_type == "volunteer":
                        if not image.volunteer_opportunity:
                            errors.append(
                                {
                                    "image_id": img_id,
                                    "error": {
                                        "en": "This image is not associated with any volunteer opportunity.",
                                        "ar": "هذه الصورة غير مرتبطة بأي فرصة تطوع.",
                                    },
                                }
                            )
                            continue

                        # Check if the user is the creator of the opportunity
                        if image.volunteer_opportunity.created_by != request.user:
                            errors.append(
                                {
                                    "image_id": img_id,
                                    "error": {
                                        "en": "You don't have permission to delete this image.",
                                        "ar": "ليس لديك إذن لحذف هذه الصورة.",
                                    },
                                }
                            )
                            continue
                    elif opportunity_type == "learnserve":
                        if not image.learn_serve_opportunity:
                            errors.append(
                                {
                                    "image_id": img_id,
                                    "error": {
                                        "en": "This image is not associated with any learn & Share opportunity.",
                                        "ar": "هذه الصورة غير مرتبطة بأي فرصة تعلم وخدمة.",
                                    },
                                }
                            )
                            continue

                        # Check if the user is the creator of the opportunity
                        if image.learn_serve_opportunity.created_by != request.user:
                            errors.append(
                                {
                                    "image_id": img_id,
                                    "error": {
                                        "en": "You don't have permission to delete this image.",
                                        "ar": "ليس لديك إذن لحذف هذه الصورة.",
                                    },
                                }
                            )
                            continue

                    # Delete the image
                    image.delete()
                    deleted_count += 1

                except OpportunityImage.DoesNotExist:
                    errors.append(
                        {
                            "image_id": img_id,
                            "error": {
                                "en": "Image not found.",
                                "ar": "لم يتم العثور على الصورة.",
                            },
                        }
                    )

            if deleted_count > 0:
                if errors:
                    # Some images were deleted, but some failed
                    return CustomResponse(
                        message_en=f"Successfully deleted {deleted_count} image(s), but failed to delete {len(errors)} image(s).",
                        message_ar=f"تم حذف {deleted_count} صورة (صور) بنجاح، ولكن فشل حذف {len(errors)} صورة (صور).",
                        data={"errors": errors, "type": opportunity_type},
                        status_code=status.HTTP_207_MULTI_STATUS,
                    )
                else:
                    # All images were deleted successfully
                    return CustomResponse(
                        message_en=f"Successfully deleted {deleted_count} image(s).",
                        message_ar=f"تم حذف {deleted_count} صورة (صور) بنجاح.",
                        data={"type": opportunity_type},
                        status_code=status.HTTP_200_OK,
                    )
            else:
                # No images were deleted
                return CustomResponse(
                    message_en="Failed to delete any images.",
                    message_ar="فشل في حذف أي صور.",
                    data={"errors": errors, "type": opportunity_type},
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

        except Exception as e:
            return CustomResponse(
                message_en=f"An error occurred: {str(e)}",
                message_ar=f"حدث خطأ: {str(e)}",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


class UnregisterVolunteerOpportunityView(APIView):
    """
    API View to unregister from a volunteer opportunity.
    DELETE: Permanently delete the registration for the authenticated user
    """

    permission_classes = [IsAuthenticated]

    def delete(self, request, opportunity_id):
        try:
            # Check if registration exists
            registration = get_object_or_404(
                VolunteerOpportunityRegistration,
                opportunity_id=opportunity_id,
                user=request.user,
                is_deleted=False,
            )

            opportunity = registration.opportunity
            user = request.user
            unregistered_at = timezone.now()

            unregistered_at_en = format_datetime_for_locale(
                unregistered_at, locale="en", format_type="full"
            )
            unregistered_at_ar = format_datetime_for_locale(
                unregistered_at, locale="ar", format_type="full"
            )

            # Delete any assignments associated with this registration
            VolunteerOpportunityAssignment.objects.filter(registration=registration).delete()

            # Delete the registration permanently
            registration.delete()

            if user.user_type == "volunteer":
                user.volunteer_profile.total_opportunities -= 1
                user.volunteer_profile.save()

                event_date = getattr(opportunity, "start_date", None) or timezone.now().date()
                stats, created = VolunteerStatistics.objects.get_or_create(
                    user=user,
                    year=event_date.year,
                    month=event_date.month,
                    defaults={"opportunities_participated": 0},
                )
                if not created:
                    stats.opportunities_participated -= 1
                    stats.save()

            # Send email notification to opportunity creator
            context = {
                "opportunity": opportunity,
                "user": user,
                "unregistered_at_en": unregistered_at_en,
                "unregistered_at_ar": unregistered_at_ar,
            }
            send_dynamic_email(
                template_name="volunteer_unregistration_creator_notification",
                user=opportunity.created_by,
                context=context,
            )

            # Create notification for opportunity creator
            # NOTIFICATION_KEY: REGISTRATION_CANCELLED_FOR
            create_notification_for_users(
                title_en=f"Registration cancelled for '{opportunity.title_en}'",
                title_ar=f"تم إلغاء التسجيل في '{opportunity.title_ar}'",
                message_en=f"{user.get_full_name()} has cancelled their registration for your volunteer opportunity at {unregistered_at_en}.",
                message_ar=f"قام {user.get_full_name()} بإلغاء تسجيله في فرصة التطوع الخاصة بك في {unregistered_at_ar}.",
                user_ids=[opportunity.created_by.id],
            )

            # Create notification for the user who unregistered
            # NOTIFICATION_KEY: YOUVE_CANCELLED_YOUR_REGISTRATION_FOR
            create_notification_for_users(
                title_en=f"You've cancelled your registration for '{opportunity.title_en}'",
                title_ar=f"لقد ألغيت تسجيلك في '{opportunity.title_ar}'",
                message_en=f"You have successfully cancelled your registration for the volunteer opportunity on {unregistered_at_en}. Thank you for letting us know.",
                message_ar=f"لقد ألغيت تسجيلك بنجاح في فرصة التطوع في {unregistered_at_ar}. شكرا لإعلامنا.",
                user_ids=[user.id],
            )

            return CustomResponse(
                message_en="Successfully unregistered from the opportunity.",
                message_ar="تم إلغاء التسجيل من الفرصة بنجاح.",
                status_code=status.HTTP_204_NO_CONTENT,
            )
        except ObjectDoesNotExist:
            return CustomResponse(
                message_en="You are not registered for this opportunity.",
                message_ar="أنت غير مسجل في هذه الفرصة.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        except Exception as e:
            return CustomResponse(
                message_en=f"An error occurred: {str(e)}",
                message_ar=f"حدث خطأ: {str(e)}",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    def post(self, request, opportunity_id):
        # Add post method to support both DELETE and POST
        return self.delete(request, opportunity_id)


class UnregisterLearnServeOpportunityView(APIView):
    """
    API View to unregister from a learn serve opportunity.
    DELETE: Permanently delete the registration for the authenticated user
    """

    permission_classes = [IsAuthenticated]

    def delete(self, request, opportunity_id):
        try:
            # Check if registration exists
            registration = get_object_or_404(
                LearnServeOpportunityRegistration,
                opportunity_id=opportunity_id,
                user=request.user,
            )

            opportunity = registration.opportunity
            user = request.user
            unregistered_at = timezone.now()

            unregistered_at_en = format_datetime_for_locale(
                unregistered_at, locale="en", format_type="full"
            )
            unregistered_at_ar = format_datetime_for_locale(
                unregistered_at, locale="ar", format_type="full"
            )

            # Delete any assignments associated with this registration
            LearnServeOpportunityAssignment.objects.filter(registration=registration).delete()

            # Delete the registration permanently
            registration.delete()

            # Send email notification to opportunity creator
            context = {
                "opportunity": opportunity,
                "user": user,
                "unregistered_at_en": unregistered_at_en,
                "unregistered_at_ar": unregistered_at_ar,
            }
            send_dynamic_email(
                template_name="learn_serve_unregistration_notification",
                user=opportunity.created_by,
                context=context,
            )

            # Create notification for opportunity creator
            # NOTIFICATION_KEY: REGISTRATION_CANCELLED_FOR
            create_notification_for_users(
                title_en=f"Registration cancelled for '{opportunity.title_en}'",
                title_ar=f"تم إلغاء التسجيل في '{opportunity.title_ar}'",
                message_en=f"{user.get_full_name()} has cancelled their registration for your learn & Share opportunity at {unregistered_at_en}.",
                message_ar=f"قام {user.get_full_name()} بإلغاء تسجيله في فرصة التعلم والخدمة الخاصة بك في {unregistered_at_ar}.",
                user_ids=[opportunity.created_by.id],
            )

            # Create notification for the user who unregistered
            # NOTIFICATION_KEY: YOUVE_CANCELLED_YOUR_REGISTRATION_FOR
            create_notification_for_users(
                title_en=f"You've cancelled your registration for '{opportunity.title_en}'",
                title_ar=f"لقد ألغيت تسجيلك في '{opportunity.title_ar}'",
                message_en=f"You have successfully cancelled your registration for the Learn & Share opportunity on {unregistered_at_en}. Thank you for letting us know.",
                message_ar=f"لقد ألغيت تسجيلك بنجاح في فرصة التعلم والخدمة في {unregistered_at_ar}. شكرا لإعلامنا.",
                user_ids=[user.id],
            )

            return CustomResponse(
                message_en="Successfully unregistered from the learn Share opportunity.",
                message_ar="تم إلغاء التسجيل من فرصة التعلم والخدمة بنجاح.",
                status_code=status.HTTP_204_NO_CONTENT,
            )
        except ObjectDoesNotExist:
            return CustomResponse(
                message_en="You are not registered for this learn Share opportunity.",
                message_ar="أنت غير مسجل في فرصة التعلم والخدمة هذه.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        except Exception as e:
            return CustomResponse(
                message_en=f"An error occurred: {str(e)}",
                message_ar=f"حدث خطأ: {str(e)}",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    def post(self, request, opportunity_id):
        # Add post method to support both DELETE and POST
        return self.delete(request, opportunity_id)


class RequestOpportunityDeletionView(APIView):
    """
    API View to request deletion of an opportunity.

    Only the creator can request deletion and only up to one week before the due date.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request, opportunity_id):
        opportunity_type = request.data.get("type")
        reason = request.data.get("reason", "")

        if opportunity_type not in ["volunteer", "learnserve"]:
            return CustomResponse(
                message_en="Invalid opportunity type. Must be either 'volunteer' or 'learnshare'.",
                message_ar="نوع الفرصة غير صالح. يجب أن يكون إما 'volunteer' أو 'learnshare'.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        try:
            # Get the opportunity based on type
            if opportunity_type == "volunteer":
                opportunity = get_object_or_404(
                    VolunteerOpportunity,
                    id=opportunity_id,
                    created_by=request.user,
                    is_deleted=False,
                )
            else:
                opportunity = get_object_or_404(
                    LearnServeOpportunity,
                    id=opportunity_id,
                    created_by=request.user,
                    is_deleted=False,
                )

            # Check if the opportunity already has a pending deletion request
            if opportunity.deletion_status == DeletionStatusChoices.PENDING:
                return CustomResponse(
                    message_en="A deletion request for this opportunity is already pending.",
                    message_ar="طلب حذف هذه الفرصة قيد الانتظار بالفعل.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

            # Check if the due date is set and is more than one week away
            now = timezone.now()  # noqa
            # if opportunity.due_date and (opportunity.due_date - now) < timedelta(days=7):
            #     return CustomResponse(
            #         message_en="Opportunities can only be deleted up to one week before the due date.",
            #         message_ar="يمكن حذف الفرص فقط حتى أسبوع واحد قبل تاريخ الاستحقاق.",
            #         status_code=status.HTTP_400_BAD_REQUEST,
            #     )

            # Update the opportunity's deletion status to pending
            opportunity.deletion_status = DeletionStatusChoices.PENDING
            opportunity.save()

            # Send notification to all admins
            title_en = f"Opportunity Deletion Request: {opportunity.title_en}"
            title_ar = f"طلب حذف الفرصة: {opportunity.title_ar}"
            message_en = f"A deletion request has been submitted for opportunity '{opportunity.title_en}' by {request.user.get_full_name() or request.user.email}."
            message_ar = f"تم تقديم طلب حذف للفرصة '{opportunity.title_ar}' بواسطة {request.user.get_full_name() or request.user.email}."

            send_admin_notification(title_en, title_ar, message_en, message_ar)

            # Send email notification to all admins
            # Send email notification to all admins
            model_name = (
                "volunteeropportunity"
                if opportunity_type == "volunteer"
                else "learnserveopportunity"
            )
            deep_link = f"{settings.BACKEND_HOST}/admin/opportunity/{model_name}/"

            context = {
                "opportunity": opportunity,
                "opportunity_name": opportunity.title_en or opportunity.title_ar,
                "opportunity_type": (
                    "Volunteer Opportunity"
                    if opportunity_type == "volunteer"
                    else "Learn & Serve Opportunity"
                ),
                "request_date": now,
                "reason": reason,
                "user": request.user,
            }

            send_admin_notification_email(
                template_name="opportunity_deletion_request_admin",
                context_data=context,
                deep_link=deep_link,
            )

            return CustomResponse(
                message_en="Your deletion request has been submitted and is awaiting admin approval.",
                message_ar="لقد تم تقديم طلب الحذف الخاص بك وهو الآن في انتظار موافقة المسؤول.",
                status_code=status.HTTP_200_OK,
            )

        except Exception as e:
            return CustomResponse(
                message_en=f"An error occurred: {str(e)}",
                message_ar=f"حدث خطأ: {str(e)}",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


class AdminOpportunityDeletionActionView(APIView):
    """
    API View for admins to approve or reject opportunity deletion requests.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request):
        opportunity_id = request.data.get("opportunity_id")
        opportunity_type = request.data.get("type", "volunteer").lower()
        action = request.data.get("action", "").lower()
        rejection_reason = request.data.get("rejection_reason", "")

        if not opportunity_id:
            return CustomResponse(
                message_en="Opportunity ID is required.",
                message_ar="معرف الفرصة مطلوب.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        if opportunity_type not in ["volunteer", "learnserve"]:
            return CustomResponse(
                message_en="Invalid opportunity type. Must be either 'volunteer' or 'learnshare'.",
                message_ar="نوع الفرصة غير صالح. يجب أن يكون إما 'volunteer' أو 'learnshare'.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        if action not in ["approve", "reject"]:
            return CustomResponse(
                message_en="Invalid action. Must be either 'approve' or 'reject'.",
                message_ar="إجراء غير صالح. يجب أن يكون إما 'approve' أو 'reject'.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        try:
            # Get the opportunity based on type
            if opportunity_type == "volunteer":
                opportunity = get_object_or_404(
                    VolunteerOpportunity,
                    id=opportunity_id,
                    is_deleted=False,
                    deletion_status=DeletionStatusChoices.PENDING,
                )
            else:
                opportunity = get_object_or_404(
                    LearnServeOpportunity,
                    id=opportunity_id,
                    is_deleted=False,
                    deletion_status=DeletionStatusChoices.PENDING,
                )

            now = timezone.now()  # noqa
            user = opportunity.created_by

            if action == "approve":
                # Get deletion request date (this is a placeholder, you might need to store this)
                request_date = now - timedelta(days=1)  # Example, replace with actual logic

                # Update the opportunity's deletion status and perform soft delete
                opportunity.deletion_status = DeletionStatusChoices.APPROVED
                opportunity.is_deleted = True
                opportunity.save()

                if user.user_type == "volunteer":
                    user.volunteer_profile.opportunities_organized -= 1
                    user.volunteer_profile.save()

                    event_date = (
                        getattr(opportunity, "start_date", None) or timezone.now().date()
                    )
                    stats, created = VolunteerStatistics.objects.get_or_create(
                        user=user,
                        year=event_date.year,
                        month=event_date.month,
                        defaults={"opportunities_organized": 0},
                    )
                    if not created:
                        stats.opportunities_organized -= 1
                        stats.save()

                # Send notification to the user
                title_en = "Opportunity Deletion Request Approved"
                title_ar = "تمت الموافقة على طلب حذف الفرصة"
                message_en = f"Your request to delete opportunity '{opportunity.title_en}' has been approved."
                message_ar = f"تمت الموافقة على طلبك لحذف الفرصة '{opportunity.title_ar}'."

                create_notification_for_users(
                    title_en=title_en,
                    title_ar=title_ar,
                    message_en=message_en,
                    message_ar=message_ar,
                    user_ids=[user.id],
                )

                # Send email notification to the user
                context = {
                    "user": opportunity.created_by,
                    "opportunity": opportunity,
                    "request_date": request_date,
                    "approval_date": now,
                }
                send_dynamic_email(
                    template_name="opportunity_deletion_approved",
                    user=user,
                    context=context,
                )

                return CustomResponse(
                    message_en="Opportunity deletion request approved successfully.",
                    message_ar="تمت الموافقة على طلب حذف الفرصة بنجاح.",
                    status_code=status.HTTP_200_OK,
                )
            else:  # reject
                # Update the opportunity's deletion status to rejected
                opportunity.deletion_status = DeletionStatusChoices.REJECTED
                opportunity.deletion_rejected_reason = rejection_reason
                opportunity.save()

                # Get deletion request date (this is a placeholder, you might need to store this)
                request_date = now - timedelta(days=1)  # Example, replace with actual logic

                # Send notification to the user
                title_en = "Opportunity Deletion Request Rejected"
                title_ar = "تم رفض طلب حذف الفرصة"
                message_en = f"Your request to delete opportunity '{opportunity.title_en}' has been rejected."
                message_ar = f"تم رفض طلبك لحذف الفرصة '{opportunity.title_ar}'."

                if rejection_reason:
                    message_en += f" Reason: {rejection_reason}"
                    message_ar += f" السبب: {rejection_reason}"

                create_notification_for_users(
                    title_en=title_en,
                    title_ar=title_ar,
                    message_en=message_en,
                    message_ar=message_ar,
                    user_ids=[user.id],
                )

                # Send email notification to the user
                context = {
                    "user": opportunity.created_by,
                    "opportunity": opportunity,
                    "request_date": request_date,
                    "rejection_date": now,
                    "rejection_reason": rejection_reason,
                }
                send_dynamic_email(
                    template_name="opportunity_deletion_rejected",
                    user=user,
                    context=context,
                )

                return CustomResponse(
                    message_en="Opportunity deletion request rejected successfully.",
                    message_ar="تم رفض طلب حذف الفرصة بنجاح.",
                    status_code=status.HTTP_200_OK,
                )

        except Exception as e:
            return CustomResponse(
                message_en=f"An error occurred: {str(e)}",
                message_ar=f"حدث خطأ: {str(e)}",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


class ImageDownloadURLView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, *args, **kwargs):
        image_id = request.GET.get("image_id")

        if not image_id:
            return JsonResponse({"error": "Missing image ID"}, status=400)

        try:
            obj = OpportunityImage.objects.get(id=image_id)
        except OpportunityImage.DoesNotExist:
            return JsonResponse({"error": "Image not found"}, status=404)

        image_path = obj.image.name

        # if not default_storage.exists(image_path):
        #     print(f"File does not exist at: {image_path}")
        #     return JsonResponse({"error": "Image file not found"}, status=404)

        # Open the file from storage
        file = default_storage.open(image_path, "rb")
        content_type, _ = guess_type(image_path)
        if not content_type:
            content_type = "application/octet-stream"

        # Create response with Content-Disposition: attachment
        response = HttpResponse(file, content_type=content_type)
        filename = image_path.split("/")[-1]  # Extract filename
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response


def certificate_preview(request, registration_id):
    registration = get_object_or_404(LearnServeOpportunityRegistration, id=registration_id)
    opportunity = registration.opportunity
    organizer_profile = getattr(opportunity.created_by, "organizer_profile", None)

    context = {
        "name": registration.user.get_full_name(),
        "course": opportunity.title_en,
        "start_date": opportunity.start_date.strftime("%Y-%m-%d"),
        "end_date": opportunity.end_date.strftime("%Y-%m-%d"),
        "instructor": opportunity.created_by.get_full_name(),
        "instructor_title": getattr(opportunity.created_by, "title", "Instructor"),
        "organization_name": getattr(organizer_profile, "organization_name", "Organization"),
    }

    return render(request, "Certificate/certificate.html", context)


class CertificateDownloadURLView(APIView):
    # permission_classes = [AllowAny]  # Adjust permissions as needed

    def get(self, request, *args, **kwargs):
        registration_id = request.GET.get("registration_id")

        # Validate registration_id
        if not registration_id:
            return JsonResponse({"error": "Missing registration ID"}, status=400)

        # Retrieve the LearnServeOpportunityRegistration object
        try:
            obj = LearnServeOpportunityRegistration.objects.get(id=registration_id)
        except LearnServeOpportunityRegistration.DoesNotExist:
            return JsonResponse({"error": "Registration not found"}, status=404)

        # Check if the certificate exists
        if not obj.certificate_image:
            return JsonResponse(
                {"error": "No certificate available for this registration"}, status=404
            )

        # Get the certificate image path
        certificate_path = obj.certificate_image.name
        print(f"Serving certificate_path: {certificate_path}")  # Debug: Log the path

        # Check if the file exists in the storage backend (optional, uncomment if needed)
        # if not default_storage.exists(certificate_path):
        #     print(f"File does not exist at: {certificate_path}")
        #     return JsonResponse({"error": "Certificate file not found"}, status=404)

        # Open the file from storage
        try:
            file = default_storage.open(certificate_path, "rb")
        except Exception as e:
            print(f"Error opening file: {str(e)}")
            return JsonResponse({"error": "Failed to open certificate file"}, status=500)

        # Determine the content type
        content_type, _ = guess_type(certificate_path)
        if not content_type:
            content_type = "application/octet-stream"

        # Create response with Content-Disposition: attachment
        response = HttpResponse(file, content_type=content_type)
        filename = certificate_path.split("/")[-1]  # Extract filename (e.g., certificate.jpg)
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response


class ScanPermissionBulkUpdateView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ScanPermissionBulkSerializer(data=request.data)
        if not serializer.is_valid():
            return CustomResponse(
                data=None,
                message_en="Validation error occurred.",
                message_ar="حدث خطأ في التحقق.",
                status_code=status.HTTP_400_BAD_REQUEST,
                errors=serializer.errors,
            )
        validated = serializer.validated_data
        # Only creator of opportunity/event can update
        user = request.user
        opportunity = validated.get("opportunity")
        event = validated.get("event")
        if opportunity:
            if opportunity.created_by != user:
                return CustomResponse(
                    data=None,
                    message_en="Only the opportunity creator can update scan permissions.",
                    message_ar="فقط منشئ الفرصة يمكنه تحديث أذونات المسح.",
                    status_code=status.HTTP_403_FORBIDDEN,
                )

        if event:
            if event.created_by.user.email != user:
                return CustomResponse(
                    data=None,
                    message_en="Only the event creator can update scan permissions.",
                    message_ar="فقط منشئ الحدث يمكنه تحديث أذونات المسح.",
                    status_code=status.HTTP_403_FORBIDDEN,
                )
        results = serializer.save()

        for result in results:
            user_id = result["user_id"]
            is_allowed = result["is_allowed"]

            affected_user = User.objects.get(id=user_id)
            context = {
                "user_name": affected_user.get_full_name(),
                "entity_title": opportunity.title_en if opportunity else event.title_en,
                "entity_type": "Opportunity" if opportunity else "Event",
                "status": "granted" if is_allowed else "revoked",
                "status_ar": "تم منحها" if is_allowed else "تم إلغاؤها",
            }

            # --- Email ---
            template_name = (
                "scan_permission_granted" if is_allowed else "scan_permission_revoked"
            )
            send_dynamic_email(
                template_name=template_name,
                user=affected_user,
                context=context,
            )

            # --- Notification ---
            # NOTIFICATION_KEY: SCAN_PERMISSION_FOR
            create_notification_for_users(
                title_en=f"Scan permission {'granted' if is_allowed else 'revoked'} for {context['entity_type']}",
                title_ar=f"تم {context['status_ar']} إذن المسح لـ {context['entity_type']}",
                message_en=(
                    f"You have been granted scan permission for '{opportunity.title_en}'. You can now scan QR codes for volunteer."
                ),
                message_ar=(
                    f"تم منحك إذن المسح لـ '{opportunity.title_ar}'. يمكنك الآن مسح رموز QR للمتطوعين."
                ),
                user_ids=[affected_user.id],
            )

        return CustomResponse(
            data=results,
            message_en="Scan permissions updated successfully.",
            message_ar="تم تحديث أذونات المسح بنجاح.",
            status_code=status.HTTP_200_OK,
        )


class ScanPermissionListView(generics.ListAPIView):
    """
    List users added by the creator in ScanPermission for a given opportunity_id or event_id.
    Only accessible by the creator of the opportunity or event.
    Returns user info (CustomUserSerializer) and volunteer details if user is a volunteer.
    Paginated, uses CustomResponse.
    """

    pagination_class = CustomPagination

    def get_serializer_class(self):
        # Dynamically choose serializer based on user type
        return CustomUserSerializer

    def get_queryset(self):
        request = self.request
        opportunity_id = request.query_params.get("opportunity_id")
        event_id = request.query_params.get("event_id")
        search = request.query_params.get("search", "").strip()
        if not opportunity_id and not event_id:
            return ScanPermission.objects.none()

        # Validate and get the parent object
        if opportunity_id:
            try:
                opportunity = VolunteerOpportunity.objects.get(id=opportunity_id)
            except VolunteerOpportunity.DoesNotExist:
                return ScanPermission.objects.none()
            if opportunity.created_by != request.user:
                return ScanPermission.objects.none()
            scan_qs = ScanPermission.objects.filter(
                opportunity_id=opportunity_id, is_deleted=False, is_allowed=True
            )
        elif event_id:
            try:
                event = Event.objects.get(id=event_id)
            except Event.DoesNotExist:
                return ScanPermission.objects.none()
            if event.created_by.user != request.user:
                return ScanPermission.objects.none()
            scan_qs = ScanPermission.objects.filter(
                event_id=event_id, is_deleted=False, is_allowed=True
            )
        else:
            scan_qs = ScanPermission.objects.none()

        scan_qs = scan_qs.select_related("user")

        # Search by user email or full name
        if search:
            scan_qs = scan_qs.annotate(
                full_name=Concat(
                    "user__first_name", Value(" "), "user__last_name", output_field=CharField()
                )
            ).filter(Q(user__email__icontains=search) | Q(full_name__icontains=search))
        return scan_qs

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        download = request.query_params.get("download", "false").lower() == "true"

        def get_results(qs):
            results = []
            for scan in qs:
                user_data = CustomUserSerializer(scan.user, context={"request": request}).data
                volunteer_profile = getattr(scan.user, "volunteer_profile", None)
                if volunteer_profile:
                    volunteer_data = VolunteerProfileWithUserSerializer(
                        volunteer_profile, context={"request": request}
                    ).data
                    user_data["volunteer_profile"] = volunteer_data
                user_data["is_allowed"] = scan.is_allowed
                user_data["scan_permission_id"] = scan.id
                results.append(user_data)
            return results

        if download:
            # No pagination, get all data
            all_results = get_results(queryset)
            # Prepare workbook
            workbook = openpyxl.Workbook()
            worksheet = workbook.active
            worksheet.title = "Scan Permission Volunteers"

            # Define headers for the Excel file
            headers = ["Full Name", "Email", "Contact Number"]
            worksheet.append(headers)

            # Set column widths for readability
            column_widths = {"A": 30, "B": 30, "C": 25}
            for col, width in column_widths.items():
                worksheet.column_dimensions[col].width = width

            # Populate Excel with data from the filtered queryset
            for user in all_results:
                full_name = (
                    user.get("first_name", "") + " " + user.get("last_name", "")
                ).strip()
                email = user.get("email", "")
                country_code = user.get("country_code", "") or ""
                phone_number = user.get("phone_number", "") or ""
                contact_number = (
                    (country_code + " " + phone_number).strip() if phone_number else ""
                )
                row = [full_name, email, contact_number]
                worksheet.append(row)

            # Save the workbook to a buffer
            buffer = BytesIO()
            workbook.save(buffer)
            buffer.seek(0)

            # Define file path and name
            filename = "Scan_Permission_Volunteers.xlsx"
            file_path = os.path.join(
                getattr(settings, "STORAGE_PATH", ""),
                "scan_permission_sheets",
                filename,
            )
            # Ensure directory exists in storage
            from django.core.files.storage import default_storage

            dir_name = os.path.dirname(file_path)
            if not default_storage.exists(dir_name):
                try:
                    default_storage.makedirs(dir_name)
                except Exception:
                    pass
            default_storage.save(file_path, ContentFile(buffer.getvalue()))
            download_url = default_storage.url(file_path)

            return CustomResponse(
                data={"downloadUrl": download_url},
                message_en="Scan permission users exported successfully.",
                message_ar="تم تصدير المستخدمين المضافين في صلاحية المسح بنجاح.",
                status_code=status.HTTP_200_OK,
            )

        # Default: paginated response
        page = self.paginate_queryset(queryset)
        results = get_results(page if page is not None else queryset)
        if page is not None:
            return self.get_paginated_response(results)
        return CustomResponse(
            data=results,
            message_en="Scan permission users retrieved successfully.",
            message_ar="تم استرجاع المستخدمين المضافين في صلاحية المسح بنجاح.",
            status_code=status.HTTP_200_OK,
        )
