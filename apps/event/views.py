from __future__ import annotations

import os
from datetime import date
from datetime import timedelta
from io import BytesIO

import openpyxl
from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db import models
from django.db.models import Case
from django.db.models import IntegerField
from django.db.models import Q
from django.db.models import Value
from django.db.models import When
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.template.loader import render_to_string
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.utils.html import strip_tags
from django.utils.timezone import now
from django_filters import rest_framework as filters
from rest_framework import status
from rest_framework import viewsets
from rest_framework.authentication import TokenAuthentication
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.permissions import IsAdminUser
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from .models import Event
from .models import EventFeedback
from .models import EventFeedbackLike
from .models import EventOpportunityAttendance
from .models import EventRegistration
from .models import EventTimeSlot
from .serializers import EventFeedbackLikeSerializer
from .serializers import EventFeedbackSerializer
from .serializers import EventRegistrationSerializer
from .serializers import EventSerializer
from .serializers import EventTimeSlotSerializer
from apps.authentication.models import CustomUser as User
from apps.authentication.tasks import send_email_task
from apps.base.models import MasterChoice
from apps.base.paginator import CustomPagination
from apps.base.response import CustomResponse
from apps.email_template.models import EmailTemplate
from apps.email_template.utils import render_email_template_string
from apps.email_template.utils import render_email_template_with_base
from apps.notification.utils import create_notification_for_users
from apps.notification.utils import send_admin_notification
from apps.opportunity.constants import OpportunityStatusChoices
from apps.opportunity.models import DeletionStatusChoices
from apps.organizationprofile.models import OrganizationStatusChoices


# for listing and retreiving event I want the condition of authentication to be optional
# for the rest of the methods I want the authentication to be required


class EventViewSet(viewsets.ModelViewSet):
    queryset = Event.objects.filter(is_deleted=False)
    serializer_class = EventSerializer
    pagination_class = CustomPagination
    # permission_classes = [IsAuthenticated]
    # authentication_classes = [TokenAuthentication]

    def get_permissions(self):
        """
        Override permissions to allow unauthenticated access to list and retrieve actions.
        """
        if self.action in ["list", "retrieve"]:
            return []  # No permissions required for these actions
        return [permission() for permission in self.permission_classes]

    def get_queryset(self):
        """
        Optionally restricts the returned events by query parameters and authentication.
        Filters events by type, status, date range, location, gender, age range, tags,
        match my interests, free/paid events, and free events with registration.
        """
        queryset = super().get_queryset()

        # Base filters from original queryset
        org_id = self.request.query_params.get("organization", None)
        if org_id:
            queryset = queryset.filter(created_by__id=org_id)

        # Only filter by approval status for list and retrieve actions for non-staff users
        if self.action in ["list", "retrieve"] and not self.request.user.is_staff:
            queryset = queryset.filter(approval_status=OrganizationStatusChoices.APPROVED)

        # Extract query parameters
        event_type = self.request.query_params.get("event")
        event_status = self.request.query_params.get("status")
        start_date = self.request.query_params.get("start_date")
        end_date = self.request.query_params.get("end_date")
        location = self.request.query_params.get("location")
        gender = self.request.query_params.get("gender")
        min_age = self.request.query_params.get("min_age")
        max_age = self.request.query_params.get("max_age")
        tags = self.request.query_params.getlist("tags")
        match_my_interests = self.request.query_params.get("match_my_interests")
        free_event = self.request.query_params.get("free_event")
        paid_event = self.request.query_params.get("paid_event")
        free_event_with_registration = self.request.query_params.get(
            "free_event_with_registration"
        )
        search = self.request.query_params.get("search")

        # Event type filter
        if event_type:
            try:
                # Check if a matching MasterChoice exists using the ID
                event_id = MasterChoice.objects.get(
                    choice_type__name="event_type",
                    id=event_type,  # Compare against the ID field
                )
                queryset = queryset.filter(event_type=event_id)
            except MasterChoice.DoesNotExist:
                # Fetch valid options for event_type
                valid_options_en = list(
                    MasterChoice.objects.filter(choice_type__name="event_type").values_list(
                        "value_en", flat=True
                    )
                )
                valid_options_ar = list(
                    MasterChoice.objects.filter(choice_type__name="event_type").values_list(
                        "value_ar", flat=True
                    )
                )

                # Log the error for debugging purposes
                import logging

                logger = logging.getLogger(__name__)
                logger.error(
                    f"Invalid event_type: {event_type}. Valid options are IDs: {valid_options_en}"
                )

                # Return a detailed error response
                return CustomResponse(
                    message_en=f"Invalid event type ID: {event_type}. Valid options are: {', '.join(valid_options_en)}",
                    message_ar=f"معرف نوع الحدث غير صالح: {event_type}. الخيارات الصالحة هي: {', '.join(valid_options_ar)}",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

        # Event status filter
        if event_status:
            if event_status in [choice[0] for choice in OpportunityStatusChoices.choices]:
                queryset = queryset.filter(event_status=event_status)
            else:
                return CustomResponse(
                    message_en=f"Invalid status value: {event_status}. Valid options are: {', '.join([choice[0] for choice in OpportunityStatusChoices.choices])}",
                    message_ar=f"قيمة الحالة غير صالحة: {event_status}. الخيارات الصالحة هي: {', '.join([choice[0] for choice in OpportunityStatusChoices.choices])}",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

        # Date range filter
        filters = {}

        # Validate and parse start_date
        if start_date:
            try:
                start_date = parse_date(start_date)
                if not start_date:
                    raise ValueError  # Handle None result from parse_date
                filters["start_date__gte"] = start_date
            except ValueError:
                return CustomResponse(
                    message_en="Invalid start_date format. Use YYYY-MM-DD.",
                    message_ar="تنسيق تاريخ البدء غير صالح. استخدم YYYY-MM-DD.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

        # Validate and parse end_date
        if end_date:
            try:
                end_date = parse_date(end_date)
                if not end_date:
                    raise ValueError
                filters["end_date__lte"] = end_date
            except ValueError:
                return CustomResponse(
                    message_en="Invalid end_date format. Use YYYY-MM-DD.",
                    message_ar="تنسيق تاريخ الانتهاء غير صالح. استخدم YYYY-MM-DD.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

        # Apply filter if valid dates exist
        if filters:
            queryset = queryset.filter(**filters)
        # Location filter (search both English and Arabic)
        if location:
            queryset = queryset.filter(
                Q(location_en__icontains=location) | Q(location_ar__icontains=location)
            )

        # Gender filter
        if gender and gender != "all":
            try:
                # Try to convert to integer as it's likely a foreign key ID
                gender_id = int(gender)
                queryset = queryset.filter(gender_id=gender_id)
            except (ValueError, TypeError):
                # If not a valid integer, don't apply the filter
                pass

        # Age range filter
        if min_age:
            try:
                queryset = queryset.filter(from_age__gte=int(min_age))
                print("queryset: ", queryset)
            except ValueError:
                return CustomResponse(
                    message_en="Invalid min_age value. Must be a number.",
                    message_ar="قيمة العمر الأدنى غير صالحة. يجب أن تكون رقمًا.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )
        if max_age:
            try:
                queryset = queryset.filter(to_age__lte=int(max_age))
                print("queryset: ", queryset)
            except ValueError:
                return CustomResponse(
                    message_en="Invalid max_age value. Must be a number.",
                    message_ar="قيمة العمر الأقصى غير صالحة. يجب أن تكون رقمًا.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

        # Tags/Interests filter
        if tags:
            try:
                query = Q()
                for tag in tags:
                    query |= Q(_interests__value_en__icontains=tag)
                queryset = queryset.filter(query).distinct()
            except Exception:
                return CustomResponse(
                    message_en="Invalid tags provided.",
                    message_ar="العلامات المقدمة غير صالحة.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

        # Match my interests filter
        if match_my_interests and match_my_interests.lower() in ["true"]:
            if self.request.user.is_authenticated:
                try:
                    user_interests = self.request.user._interests.all()
                    if user_interests:
                        # Create a Q object to hold all the filter conditions
                        interest_query = Q()
                        for interest in user_interests:
                            # Add conditions to match either English or Arabic name
                            interest_query |= Q(
                                _interests__value_en__icontains=interest.value_en
                            )
                            interest_query |= Q(
                                _interests__value_ar__icontains=interest.value_ar
                            )

                        # Filter the queryset
                        queryset = queryset.filter(interest_query).distinct()
                    else:
                        # If the user has no interests, return an empty queryset
                        queryset = queryset.none()
                except Exception as e:  # noqa
                    import traceback

                    traceback.print_exc()
                    return CustomResponse(
                        message_en="Error processing user interests.",
                        message_ar="خطأ في معالجة اهتمامات المستخدم.",
                        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    )

        # Free event filter
        filters = []
        if free_event and free_event.lower() == "true":
            filters.append(Q(paid_registration=False))

        if paid_event and paid_event.lower() == "true":
            filters.append(Q(paid_registration=True))

        if free_event_with_registration and free_event_with_registration.lower() == "true":
            filters.append(Q(paid_registration=False, registration_required=True))

        # Apply filters with OR logic if there are any
        if filters:
            # Combine all filters with OR (using | operator)
            combined_filter = filters[0]
            for f in filters[1:]:
                combined_filter |= f
            queryset = queryset.filter(combined_filter)

        # Search filter (title in English or Arabic)
        if search:
            queryset = queryset.filter(
                Q(title_en__icontains=search) | Q(title_ar__icontains=search)
            )

        # Annotate future/past events and order
        today = now().date()
        queryset = queryset.annotate(
            is_future=Case(
                When(due_date__gte=today, then=Value(0)),  # Future or today
                default=Value(1),  # Past
                output_field=IntegerField(),
            )
        ).order_by("is_future", "due_date")

        return queryset

    def create(self, request, *args, **kwargs):
        try:
            user = request.user
            if not hasattr(user, "organizer_profile") or not user.organizer_profile:
                raise ValidationError(
                    {
                        "permission": {
                            "en": "Only organizations can create events",
                            "ar": "يمكن فقط للمنظمات إنشاء الأحداث",
                        }
                    }
                )

            organizer_profile = user.organizer_profile
            serializer = self.get_serializer(data=request.data, context={"request": request})
            serializer.is_valid(raise_exception=True)
            serializer.save(created_by=organizer_profile)  # Explicitly set created_by

            # Re-fetch the instance with related fields and re-serialize
            instance = Event.objects.prefetch_related(
                "event_images", "event_sponsor_images"
            ).get(id=serializer.instance.id)
            response_serializer = self.get_serializer(instance)

            return CustomResponse(
                data=response_serializer.data,
                message_en="Event created successfully",
                message_ar="تم إنشاء الحدث بنجاح",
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
        try:
            instance = self.get_object()
            user_org = getattr(request.user, "organizer_profile", None)
            if not user_org or instance.created_by != user_org:
                raise ValidationError(
                    {
                        "permission": {
                            "en": "You can only update your own events",
                            "ar": "يمكنك فقط تحديث الأحداث الخاصة بك",
                        }
                    }
                )

            # Track which fields are being updated
            updated_fields = []
            for field in request.data:
                if field in [
                    "title_en",
                    "title_ar",
                    "description_en",
                    "description_ar",
                    "start_date",
                    "end_date",
                    "location_en",
                    "location_ar",
                ]:
                    updated_fields.append(field)

            serializer = self.get_serializer(
                instance, data=request.data, partial=True, context={"request": request}
            )
            serializer.is_valid(raise_exception=True)
            self.perform_update(serializer)

            # Send notifications and emails to registered users if any fields were updated
            if updated_fields:
                # Get all registered users for this event
                registered_users = EventRegistration.objects.filter(
                    event=instance, is_deleted=False
                ).select_related("user")

                # Send notifications and emails to each registered user
                for registration in registered_users:
                    user = registration.user

                    # Prepare email content
                    subject = "Event Update Notification"
                    try:
                        # Load dynamic template from DB
                        template = EmailTemplate.objects.get(name="event_update_notification")

                        context = {
                            "user": user,
                            "event": instance,
                            "updated_fields": updated_fields,
                        }

                        subject = render_email_template_string(template.subject, context)
                        html_message = render_email_template_with_base(
                            template.content, context
                        )
                        plain_message = strip_tags(html_message)

                    except EmailTemplate.DoesNotExist:
                        # Fallback to static template
                        subject = f"Event Updated: {instance.title_en}"
                        html_message = render_to_string(
                            "emails/event_update_notification.html",
                            {
                                "user": user,
                                "event": instance,
                                "updated_fields": updated_fields,
                            },
                        )
                        plain_message = strip_tags(html_message)

                    # Send email using Celery task
                    send_email_task.delay(
                        subject, plain_message, [user.email], html_message=html_message
                    )

                    # Create notification
                    notification_title_en = f"Important update for '{instance.title_en}'"
                    notification_title_ar = f"تحديث مهم لحدث '{instance.title_ar}'"
                    notification_message_en = f"The organizer has made important updates to '{instance.title_en}'. Please check the event details to see the latest information that may affect your participation."
                    notification_message_ar = f"قام المنظم بإجراء تحديثات مهمة على '{instance.title_ar}'. يرجى التحقق من تفاصيل الحدث للاطلاع على أحدث المعلومات التي قد تؤثر على مشاركتك."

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
                message_en="Event updated successfully",
                message_ar="تم تحديث الحدث بنجاح",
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
            user_org = getattr(request.user, "organizer_profile", None)
            if not user_org or instance.created_by != user_org:
                raise ValidationError(
                    {
                        "permission": {
                            "en": "You can only delete your own events",
                            "ar": "يمكنك فقط حذف الأحداث الخاصة بك",
                        }
                    }
                )

            self.perform_destroy(instance)
            return CustomResponse(
                data=None,
                message_en="Event deleted successfully",
                message_ar="تم حذف الحدث بنجاح",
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

    # need to filter the list by event_type

    def list(self, request, *args, **kwargs):
        """
        List all events with optional filtering by organization ID.
        """
        try:
            queryset = self.get_queryset()
            event_type = request.query_params.get("event_type")
            if event_type:
                event_id = MasterChoice.objects.get(
                    choice_type__name="event_type",
                    value_en=event_type,
                )
                queryset = queryset.filter(event_type=event_id)
            page = self.paginate_queryset(queryset)
            if page is not None:
                serializer = self.get_serializer(page, many=True)
                return self.get_paginated_response(serializer.data)

            serializer = self.get_serializer(queryset, many=True)
            return CustomResponse(
                data=serializer.data,
                message_en="Events retrieved successfully",
                message_ar="تم استرداد الأحداث بنجاح",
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
        Retrieve a single event by its ID.
        """
        try:
            instance = self.get_object()
            serializer = self.get_serializer(instance)

            # Add information about remaining slots
            data = serializer.data

            # need to increase one count for the event retrieve
            if request.user != instance.created_by.user and request.user.is_authenticated:
                # Only increment view count if the user is not the creator
                instance.view_count += 1
                instance.save()

            # Calculate registration statistics
            if instance.registration_required and instance.participants_needed > 0:
                total_registrations = EventRegistration.objects.filter(
                    event=instance, is_deleted=False
                ).count()
                remaining_slots = max(0, instance.participants_needed - total_registrations)

                # Add slot information to the response
                data["remaining_slots"] = remaining_slots
                data["total_slots"] = instance.participants_needed
                data["slots_filled"] = total_registrations

            return CustomResponse(
                data=data,
                message_en="Event retrieved successfully",
                message_ar="تم استرداد الحدث بنجاح",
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

    @action(detail=True, methods=["post"], url_path="register")
    def register(self, request, pk=None):
        """Register the authenticated user for the event"""
        try:
            event = self.get_object()

            # Create serializer with the event
            serializer = EventRegistrationSerializer(
                data={"event": event.id}, context={"request": request}
            )

            serializer.is_valid(raise_exception=True)
            registration = serializer.save()  # noqa
            registration_time = timezone.now()

            # Send email notification to the registered user
            context = {
                "user": request.user,
                "event": event,
            }

            try:
                template = EmailTemplate.objects.get(name="event_registration_confirmation")
                subject = render_email_template_string(template.subject, context)
                html_message = render_email_template_with_base(template.content, context)
                plain_message = strip_tags(html_message)
            except EmailTemplate.DoesNotExist:
                # Fallback to static version
                subject = "Registration Confirmation for Event"
                html_message = render_to_string(
                    "emails/event_registration_confirmation.html", context
                )
                plain_message = strip_tags(html_message)

            send_email_task.delay(
                subject,
                plain_message,
                [request.user.email],
                html_message=html_message,
            )

            # Create notification for the registered user
            create_notification_for_users(
                title_en=f"You've successfully registered for '{event.title_en}' on {timezone.now().strftime('%B %d, %Y')}",
                title_ar=f"لقد سجلت بنجاح في '{event.title_ar}' في {timezone.now().strftime('%d/%m/%Y')}",
                message_en=f"Your registration is confirmed. The event is scheduled to begin at {event.start_time if hasattr(event, 'start_time') and event.start_time else 'the designated time'} on {event.start_date.strftime('%A, %B %d, %Y') if event.start_date else 'the scheduled date'}. Please arrive 15 minutes early. We look forward to your participation!",
                message_ar=f"تم تأكيد تسجيلك. من المقرر أن يبدأ الحدث في الساعة {event.start_time if hasattr(event, 'start_time') and event.start_time else 'الوقت المحدد'} في {event.start_date.strftime('%d/%m/%Y') if event.start_date else 'التاريخ المحدد'}. يرجى الحضور قبل 15 دقيقة. نتطلع إلى مشاركتك!",
                user_ids=[request.user.id],
            )

            # Determine creator email
            creator_email = (
                event.created_by.user.email
                if hasattr(event.created_by, "user")
                else event.created_by.email
            )

            context = {
                "event": event,
                "user": request.user,
                "registration_time": registration_time,
            }

            try:
                template = EmailTemplate.objects.get(
                    name="event_registration_creator_notification"
                )
                subject = render_email_template_string(template.subject, context)
                html_message = render_email_template_with_base(template.content, context)
                plain_message = strip_tags(html_message)
            except EmailTemplate.DoesNotExist:
                # Fallback to static version
                subject = f"New Registration: {event.title_en}"
                html_message = render_to_string(
                    "emails/event_registration_creator_notification.html", context
                )
                plain_message = strip_tags(html_message)

            send_email_task.delay(
                subject,
                plain_message,
                [creator_email],
                html_message=html_message,
            )

            # Create notification for the event creator
            # Get the creator's user ID - for organization events
            creator_user_id = (
                event.created_by.user.id
                if hasattr(event.created_by, "user")
                else event.created_by.id
            )

            create_notification_for_users(
                title_en=f"New registration for your '{event.title_en}' event",
                title_ar=f"تسجيل جديد في حدث '{event.title_ar}' الخاص بك",
                message_en=f"{request.user.get_full_name()} has registered for your event on {registration_time.strftime('%B %d, %Y at %I:%M %p')}.",
                message_ar=f"قام {request.user.get_full_name()} بالتسجيل في الحدث الخاص بك في {registration_time.strftime('%d/%m/%Y الساعة %I:%M %p')}.",
                user_ids=[creator_user_id],
            )

            # Calculate remaining slots
            total_required = event.participants_needed
            total_registered = EventRegistration.objects.filter(
                event=event, is_deleted=False
            ).count()
            remaining_slots = max(0, total_required - total_registered)

            return CustomResponse(
                data={
                    "registration": serializer.data,
                    "remaining_slots": remaining_slots,
                    "payment_required": event.paid_registration,
                },
                message_en="Successfully registered for the event.",
                message_ar="تم التسجيل بنجاح في الحدث.",
                status_code=status.HTTP_201_CREATED,
            )
        except ValidationError as e:
            # Check for slots error
            if "event" in e.detail and "No remaining slots" in str(
                e.detail.get("event", [""])[0]
            ):
                # Get slots information
                if hasattr(serializer, "_remaining_slots"):
                    remaining_slots = getattr(serializer, "_remaining_slots", 0)
                else:
                    # Manually calculate if not available
                    total_registered = EventRegistration.objects.filter(
                        event=event, is_deleted=False
                    ).count()
                    remaining_slots = max(0, event.participants_needed - total_registered)

                return CustomResponse(
                    data={
                        "event": {"id": event.id, "title": event.title_en or event.title_ar},
                        "remaining_slots": remaining_slots,
                        "total_slots": event.participants_needed,
                    },
                    message_en=str(e.detail.get("event", ["No slots available"])[0]),
                    message_ar="لا توجد أماكن متاحة",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    errors=e.detail,
                )
            # Handle due date error
            elif "event" in e.detail and "due date" in str(e.detail.get("event", [""])[0]):
                return CustomResponse(
                    data={
                        "event": {
                            "id": event.id,
                            "title": event.title_en or event.title_ar,
                        },
                        "due_date": event.due_date,
                    },
                    message_en=str(e.detail.get("event", ["Registration closed"])[0]),
                    message_ar="تم إغلاق التسجيل",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    errors=e.detail,
                )
            # Handle other validation errors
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

    @action(detail=True, methods=["post"], url_path="approve")
    def approve(self, request, pk=None):
        """Approve an event"""
        try:
            event = self.get_object()
            if not request.user.is_staff:
                raise ValidationError(
                    {
                        "permission": {
                            "en": "Only staff members can approve events",
                            "ar": "يمكن فقط لأعضاء الموظفين الموافقة على الأحداث",
                        }
                    }
                )

            event.approval_status = OrganizationStatusChoices.APPROVED
            event.rejected_reason = None
            event.save()

            return CustomResponse(
                data=self.get_serializer(event).data,
                message_en="Event approved successfully",
                message_ar="تمت الموافقة على الحدث بنجاح",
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

    @action(detail=True, methods=["post"], url_path="reject")
    def reject(self, request, pk=None):
        """Reject an event"""
        try:
            event = self.get_object()
            if not request.user.is_staff:
                raise ValidationError(
                    {
                        "permission": {
                            "en": "Only staff members can reject events",
                            "ar": "يمكن فقط لأعضاء الموظفين رفض الأحداث",
                        }
                    }
                )

            reason = request.data.get("reason")
            if not reason:
                raise ValidationError(
                    {
                        "reason": {
                            "en": "Rejection reason is required",
                            "ar": "سبب الرفض مطلوب",
                        }
                    }
                )

            event.approval_status = OrganizationStatusChoices.REJECTED
            event.rejected_reason = reason
            event.save()

            return CustomResponse(
                data=self.get_serializer(event).data,
                message_en="Event rejected successfully",
                message_ar="تم رفض الحدث بنجاح",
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
            )  # noqa


def update(self, request, *args, **kwargs):
    try:
        instance = self.get_object()
        user_org = getattr(request.user, "organizer_profile", None)
        if not user_org or instance.created_by != user_org:
            raise ValidationError(
                {
                    "permission": {
                        "en": "You can only update your own events",
                        "ar": "يمكنك فقط تحديث الأحداث الخاصة بك",
                    }
                }
            )

        # Track which fields are being updated
        updated_fields = []
        for field in request.data:
            if field in [
                "title_en",
                "title_ar",
                "description_en",
                "description_ar",
                "start_date",
                "end_date",
                "location_en",
                "location_ar",
            ]:
                updated_fields.append(field)

        serializer = self.get_serializer(
            instance, data=request.data, partial=True, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)

        # Send notifications and emails to registered users if any fields were updated
        if updated_fields:
            # Get all registered users for this event
            registered_users = EventRegistration.objects.filter(
                event=instance, is_deleted=False
            ).select_related("user")

            # Send notifications and emails to each registered user
            for registration in registered_users:
                user = registration.user

                # Prepare email content
                subject = "Event Update Notification"
                try:
                    # Load dynamic template from DB
                    template = EmailTemplate.objects.get(name="event_update_notification")

                    context = {
                        "user": user,
                        "event": instance,
                        "updated_fields": updated_fields,
                    }

                    subject = render_email_template_string(template.subject, context)
                    html_message = render_email_template_with_base(template.content, context)
                    plain_message = strip_tags(html_message)

                except EmailTemplate.DoesNotExist:
                    # Fallback to static template
                    subject = f"Event Updated: {instance.title_en}"
                    html_message = render_to_string(
                        "emails/event_update_notification.html",
                        {
                            "user": user,
                            "event": instance,
                            "updated_fields": updated_fields,
                        },
                    )
                    plain_message = strip_tags(html_message)

                # Send email using Celery task
                send_email_task.delay(
                    subject, plain_message, [user.email], html_message=html_message
                )

                # Create notification
                notification_title_en = f"Important update for '{instance.title_en}'"
                notification_title_ar = f"تحديث مهم لحدث '{instance.title_ar}'"
                notification_message_en = f"The organizer has made important updates to '{instance.title_en}'. Please check the event details to see the latest information that may affect your participation."
                notification_message_ar = f"قام المنظم بإجراء تحديثات مهمة على '{instance.title_ar}'. يرجى التحقق من تفاصيل الحدث للاطلاع على أحدث المعلومات التي قد تؤثر على مشاركتك."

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
            message_en="Event updated successfully",
            message_ar="تم تحديث الحدث بنجاح",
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


class EventRegistrationViewSet(viewsets.ModelViewSet):
    """
    ViewSet for managing event registrations.

    Features:
    - Organization users can manage registrations for their events
    - Regular users can only see their own registrations
    - Filter registrations by event, status, payment status, and attendance
    - Search registrations by user's first name and last name
    - Sort results by registration date, user name, status, etc.

    Filtering parameters:
    - event: Filter by event ID (e.g., ?event=123)
    - status: Filter by registration status (e.g., ?status=pending)
    - payment_status: Filter by payment status (e.g., ?payment_status=paid)
    - is_attended: Filter by attendance status (e.g., ?is_attended=true)

    Search parameter:
    - search: Search only in user's first name and last name (e.g., ?search=john)

    Sorting parameters:
    - sort_by: Field to sort by [registration_date, name, email, status, attendance, payment]
    - sort_order: Sort direction [asc, desc] (default: desc)

    Example queries:
    - /event-registrations/?search=john&status=approved&sort_by=name&sort_order=asc
    - /event-registrations/?event=123&is_attended=true
    """

    serializer_class = EventRegistrationSerializer
    pagination_class = CustomPagination
    permission_classes = [IsAuthenticated]
    authentication_classes = [TokenAuthentication]

    def get_queryset(self):
        user = self.request.user
        if hasattr(user, "organizer_profile") and user.organizer_profile:
            # Organization users can see registrations for their events
            return EventRegistration.objects.filter(
                event__created_by=user.organizer_profile, is_deleted=False
            ).select_related("user", "event")
        else:
            # Regular users can only see their own registrations
            return EventRegistration.objects.filter(
                user=user, is_deleted=False
            ).select_related("event")

    def create(self, request, *args, **kwargs):
        event = None
        serializer = None
        try:
            event_id = request.data.get("event")
            if not event_id:
                raise ValidationError(
                    {
                        "event": {
                            "en": "Event ID is required to register.",
                            "ar": "معرف الحدث مطلوب للتسجيل.",
                        }
                    }
                )

            # Get event object first
            try:
                event = Event.objects.get(id=event_id)
            except Event.DoesNotExist:
                raise ValidationError(
                    {
                        "event": {
                            "en": "Event not found.",
                            "ar": "الحدث غير موجود.",
                        }
                    }
                )

            # Ensure time_slot_id is included in the data if it's in the request
            data = request.data.copy()

            serializer = self.get_serializer(data=data, context={"request": request})
            serializer.is_valid(raise_exception=True)
            registration = serializer.save()  # noqa
            registration_time = timezone.now()

            # Send email notification to the registered user
            context = {
                "user": request.user,
                "event": event,
            }

            try:
                template = EmailTemplate.objects.get(name="event_registration_confirmation")
                subject = render_email_template_string(template.subject, context)
                html_message = render_email_template_with_base(template.content, context)
                plain_message = strip_tags(html_message)
            except EmailTemplate.DoesNotExist:
                # Fallback to static version
                subject = "Registration Confirmation for Event"
                html_message = render_to_string(
                    "emails/event_registration_confirmation.html", context
                )
                plain_message = strip_tags(html_message)

            send_email_task.delay(
                subject,
                plain_message,
                [request.user.email],
                html_message=html_message,
            )

            # Create notification for the registered user
            create_notification_for_users(
                title_en=f"You've successfully registered for '{event.title_en}' on {timezone.now().strftime('%B %d, %Y')}",
                title_ar=f"لقد سجلت بنجاح في '{event.title_ar}' في {timezone.now().strftime('%d/%m/%Y')}",
                message_en=f"Your registration is confirmed. The event is scheduled to begin at {event.start_time if hasattr(event, 'start_time') and event.start_time else 'the designated time'} on {event.start_date.strftime('%A, %B %d, %Y') if event.start_date else 'the scheduled date'}. Please arrive 15 minutes early. We look forward to your participation!",
                message_ar=f"تم تأكيد تسجيلك. من المقرر أن يبدأ الحدث في الساعة {event.start_time if hasattr(event, 'start_time') and event.start_time else 'الوقت المحدد'} في {event.start_date.strftime('%d/%m/%Y') if event.start_date else 'التاريخ المحدد'}. يرجى الحضور قبل 15 دقيقة. نتطلع إلى مشاركتك!",
                user_ids=[request.user.id],
            )

            # Send email notification to the event creator
            # Determine creator email
            creator_email = (
                event.created_by.user.email
                if hasattr(event.created_by, "user")
                else event.created_by.email
            )

            context = {
                "event": event,
                "user": request.user,
                "registration_time": registration_time,
            }

            try:
                template = EmailTemplate.objects.get(
                    name="event_registration_creator_notification"
                )
                subject = render_email_template_string(template.subject, context)
                html_message = render_email_template_with_base(template.content, context)
                plain_message = strip_tags(html_message)
            except EmailTemplate.DoesNotExist:
                # Fallback to static version
                subject = f"New Registration: {event.title_en}"
                html_message = render_to_string(
                    "emails/event_registration_creator_notification.html", context
                )
                plain_message = strip_tags(html_message)

            send_email_task.delay(
                subject,
                plain_message,
                [creator_email],
                html_message=html_message,
            )

            # Create notification for the event creator
            # Get the creator's user ID - for organization events
            creator_user_id = (
                event.created_by.user.id
                if hasattr(event.created_by, "user")
                else event.created_by.id
            )

            create_notification_for_users(
                title_en=f"New registration for your '{event.title_en}' event",
                title_ar=f"تسجيل جديد في حدث '{event.title_ar}' الخاص بك",
                message_en=f"{request.user.get_full_name()} has registered for your event on {registration_time.strftime('%B %d, %Y at %I:%M %p')}.",
                message_ar=f"قام {request.user.get_full_name()} بالتسجيل في الحدث الخاص بك في {registration_time.strftime('%d/%m/%Y الساعة %I:%M %p')}.",
                user_ids=[creator_user_id],
            )

            # Calculate remaining slots
            total_required = event.participants_needed
            total_registered = EventRegistration.objects.filter(
                event=event, is_deleted=False
            ).count()
            remaining_slots = max(0, total_required - total_registered)

            return CustomResponse(
                data={
                    "registration": serializer.data,
                    "remaining_slots": remaining_slots,
                    "payment_required": event.paid_registration,
                },
                message_en="Successfully registered for the event.",
                message_ar="تم التسجيل بنجاح في الحدث.",
                status_code=status.HTTP_201_CREATED,
            )
        except ValidationError as e:
            error_detail = e.detail
            error_message = None
            response_data = None

            # Check for slots error
            if event and "event" in error_detail:
                event_errors = error_detail.get("event", [])
                if (
                    isinstance(event_errors, list)
                    and event_errors
                    and "No remaining slots" in str(event_errors[0])
                ):
                    # Get slots information
                    if serializer and hasattr(serializer, "_remaining_slots"):
                        remaining_slots = getattr(serializer, "_remaining_slots", 0)
                    else:
                        # Manually calculate if not available
                        total_registered = EventRegistration.objects.filter(
                            event=event, is_deleted=False
                        ).count()
                        remaining_slots = max(0, event.participants_needed - total_registered)

                    response_data = {
                        "event": {"id": event.id, "title": event.title_en or event.title_ar},
                        "remaining_slots": remaining_slots,
                        "total_slots": event.participants_needed,
                    }
                    error_message = str(event_errors[0])
                # Handle due date error
                elif (
                    isinstance(event_errors, list)
                    and event_errors
                    and "due date" in str(event_errors[0])
                ):
                    response_data = {
                        "event": {"id": event.id, "title": event.title_en or event.title_ar},
                        "due_date": event.due_date,
                    }
                    error_message = str(event_errors[0])
                # Handle creator cannot register error
                elif (
                    isinstance(event_errors, list)
                    and event_errors
                    and "creators cannot register" in str(event_errors[0])
                ):
                    response_data = {
                        "event": {"id": event.id, "title": event.title_en or event.title_ar}
                    }
                    error_message = str(event_errors[0])
                # Handle other validation errors
                else:
                    error_message = "Validation error occurred."
            else:
                error_message = "Validation error occurred."

            return CustomResponse(
                data=response_data,
                message_en=error_message,
                message_ar=error_message,
                status_code=status.HTTP_400_BAD_REQUEST,
                errors=error_detail,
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
        try:
            instance = self.get_object()

            # Only organization users can update registration status
            user = request.user
            if not (
                hasattr(user, "organizer_profile")
                and user.organizer_profile
                and instance.event.created_by == user.organizer_profile
            ):
                raise ValidationError(
                    {
                        "permission": {
                            "en": "Only the event organizer can update registrations.",
                            "ar": "يمكن فقط لمنظم الحدث تحديث التسجيلات.",
                        }
                    }
                )

            # Handle field name mappings for backwards compatibility
            if "status" in request.data and "registration_status" not in request.data:
                request.data["registration_status"] = request.data.pop("status")

            serializer = self.get_serializer(
                instance, data=request.data, partial=True, context={"request": request}
            )
            serializer.is_valid(raise_exception=True)
            registration = serializer.save()  # noqa

            return CustomResponse(
                data=serializer.data,
                message_en="Registration updated successfully.",
                message_ar="تم تحديث التسجيل بنجاح.",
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

            # Check if user has permission to delete
            user = request.user
            is_organizer = (
                hasattr(user, "organizer_profile")
                and user.organizer_profile
                and instance.event.created_by == user.organizer_profile
            )
            is_owner = instance.user == user

            if not (is_organizer or is_owner):
                raise ValidationError(
                    {
                        "permission": {
                            "en": "You don't have permission to cancel this registration.",
                            "ar": "ليس لديك إذن لإلغاء هذا التسجيل.",
                        }
                    }
                )

            # Soft delete instead of hard delete
            instance.is_deleted = True
            instance.save()

            return CustomResponse(
                data=None,
                message_en="Registration cancelled successfully.",
                message_ar="تم إلغاء التسجيل بنجاح.",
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

    def list(self, request, *args, **kwargs):
        try:
            queryset = self.filter_queryset(self.get_queryset())

            # Check for download flag
            download = request.query_params.get("download", "false").lower() == "true"
            mark_attendance = (
                self.request.query_params.get("mark_attendance", "false").lower() == "true"
            )

            # Filter by event if provided
            event_id = request.query_params.get("event_id")
            if event_id:
                queryset = queryset.filter(event_id=event_id)

            # Filter by registration status if provided
            status_param = request.query_params.get("status")
            if status_param:
                queryset = queryset.filter(registration_status=status_param)

            # Filter by payment status if provided
            payment_status = request.query_params.get("payment_status")
            if payment_status:
                queryset = queryset.filter(payment_status=payment_status)

            # Filter by attendance status if provided
            attendance = request.query_params.get("is_attended")
            if attendance is not None:
                is_attended = attendance.lower() == "true"
                queryset = queryset.filter(is_attended=is_attended)

            # Search functionality
            search_query = request.query_params.get("search")
            if search_query:
                queryset = queryset.filter(
                    Q(user__first_name__icontains=search_query)
                    | Q(user__last_name__icontains=search_query)
                    | Q(user__email__icontains=search_query)
                    | Q(user__phone_number__icontains=search_query)
                )

            # Sorting functionality
            sort_by = request.query_params.get("sort_by", "registration_date")
            sort_order = request.query_params.get("sort_order", "desc")

            # Define allowed sort fields
            allowed_sort_fields = {
                "registration_date": "registration_date",
                "name": "user__first_name",
                "email": "user__email",
                "status": "registration_status",
                "attendance": "is_attended",
                "payment": "payment_status",
            }

            # Get the actual field to sort by
            sort_field = allowed_sort_fields.get(sort_by, "registration_date")

            # Apply sorting
            if sort_order.lower() == "asc":
                queryset = queryset.order_by(sort_field)
            else:
                queryset = queryset.order_by(f"-{sort_field}")

            # Handle download request
            if download:
                if not event_id:
                    raise ValidationError(
                        {
                            "event_id": {
                                "en": "Event ID is required to download registrations.",
                                "ar": "معرف الحدث مطلوب لتنزيل التسجيلات.",
                            }
                        }
                    )

                if not queryset.exists():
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
                if not hasattr(first_registration.event, "created_by"):
                    raise ValidationError(
                        {
                            "event": {
                                "en": "Unable to verify event ownership due to an internal error.",
                                "ar": "تعذر التحقق من ملكية الحدث بسبب خطأ داخلي.",
                            }
                        }
                    )

                user = request.user
                if not (
                    hasattr(user, "organizer_profile")
                    and user.organizer_profile
                    and first_registration.event.created_by == user.organizer_profile
                ):
                    raise ValidationError(
                        {
                            "permission": {
                                "en": "You do not have permission to download registrations for this event.",
                                "ar": "ليس لديك إذن لتنزيل التسجيلات لهذا الحدث.",
                            }
                        }
                    )

                # Generate Excel file
                workbook = openpyxl.Workbook()
                worksheet = workbook.active
                worksheet.title = "Event Registrations"

                # Define headers for the Excel file
                headers = ["Participant Name", "Contact Number", "Email"]
                if mark_attendance:
                    headers.append("Attendance Status")
                worksheet.append(headers)

                # Set column widths for readability
                column_widths = {"A": 25, "B": 20, "C": 30}
                if mark_attendance:
                    column_widths["D"] = 20
                for col, width in column_widths.items():
                    worksheet.column_dimensions[col].width = width

                # Populate Excel with data from the filtered queryset
                for registration in queryset:
                    row = [
                        registration.user.get_full_name() or registration.user.username,
                        registration.user.country_code + " " + registration.user.phone_number
                        if registration.user.country_code
                        else "" + registration.user.phone_number,
                        registration.user.email,
                    ]

                    if mark_attendance:
                        is_attended = EventOpportunityAttendance.objects.filter(
                            registration=registration,
                            attended_date=date.today(),
                            is_attended=True,
                        ).exists()
                        row.append("Attended" if is_attended else "Not Attended")
                    worksheet.append(row)

                # Save the workbook to a buffer
                buffer = BytesIO()
                workbook.save(buffer)
                buffer.seek(0)

                # Define file path and name
                filename = "Event_Registrations.xlsx"
                file_path = os.path.join(
                    settings.STORAGE_PATH,
                    "event_registration_sheets",
                    str(event_id),
                    filename,
                )
                default_storage.save(file_path, ContentFile(buffer.getvalue()))
                download_url = default_storage.url(file_path)

                return JsonResponse({"downloadUrl": download_url})

            # Default list response with pagination
            page = self.paginate_queryset(queryset)
            if page is not None:
                serializer = self.get_serializer(page, many=True)
                return self.get_paginated_response(serializer.data)

            serializer = self.get_serializer(queryset, many=True)
            return CustomResponse(
                data=serializer.data,
                message_en="Registrations retrieved successfully.",
                message_ar="تم استرداد التسجيلات بنجاح.",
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

    @action(detail=False, methods=["get"], url_path="my-registrations")
    def my_registrations(self, request):
        """Get all registrations for the current user"""
        try:
            queryset = EventRegistration.objects.filter(
                user=request.user, is_deleted=False
            ).select_related("event")

            # Filter by status if provided
            status_param = request.query_params.get("status")
            if status_param:
                queryset = queryset.filter(registration_status=status_param)

            # Filter by upcoming/past events
            time_filter = request.query_params.get("time")
            today = timezone.now().date()
            if time_filter == "upcoming":
                queryset = queryset.filter(event__start_date__gte=today)
            elif time_filter == "past":
                queryset = queryset.filter(event__end_date__lt=today)

            page = self.paginate_queryset(queryset)
            if page is not None:
                serializer = self.get_serializer(page, many=True)
                return self.get_paginated_response(serializer.data)

            serializer = self.get_serializer(queryset, many=True)
            return CustomResponse(
                data=serializer.data,
                message_en="Your registrations retrieved successfully.",
                message_ar="تم استرداد تسجيلاتك بنجاح.",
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

    @action(detail=True, methods=["get"], url_path="registrations")
    def event_registrations(self, request, pk=None):
        """
        Get all registrations for a specific event with search, filtering, and sorting.
        """
        try:
            # Check for download flag
            download = request.query_params.get("download", "false").lower() == "true"

            # Check if the event exists and if the user has permission to view it
            event = get_object_or_404(Event, id=pk, is_deleted=False)

            # Check permission to access registrations
            user = request.user
            is_organizer = (
                hasattr(user, "organizer_profile")
                and user.organizer_profile
                and event.created_by == user.organizer_profile
            )

            if not is_organizer:
                raise ValidationError(
                    {
                        "permission": {
                            "en": "Only the event organizer can view all registrations.",
                            "ar": "يمكن فقط لمنظم الحدث عرض جميع التسجيلات.",
                        }
                    }
                )

            # Get registrations for this event
            queryset = EventRegistration.objects.filter(
                event_id=pk, is_deleted=False
            ).select_related("user", "event")

            # Apply search, filtering, and sorting

            # Filter by registration status if provided
            status_param = request.query_params.get("status")
            if status_param:
                queryset = queryset.filter(registration_status=status_param)

            # Filter by payment status if provided
            payment_status = request.query_params.get("payment_status")
            if payment_status:
                queryset = queryset.filter(payment_status=payment_status)

            # Filter by attendance status if provided
            attendance = request.query_params.get("is_attended")
            if attendance is not None:
                is_attended = attendance.lower() == "true"
                queryset = queryset.filter(is_attended=is_attended)

            # Search functionality - exact filtering on name
            search_query = request.query_params.get("search")
            if search_query:
                queryset = queryset.filter(
                    Q(user__first_name__icontains=search_query)
                    | Q(user__last_name__icontains=search_query)
                )

            # Sorting functionality
            sort_by = request.query_params.get("sort_by", "registration_date")
            sort_order = request.query_params.get("sort_order", "desc")

            # Define allowed sort fields
            allowed_sort_fields = {
                "registration_date": "registration_date",
                "name": "user__first_name",
                "email": "user__email",
                "status": "registration_status",
                "attendance": "is_attended",
                "payment": "payment_status",
            }

            # Get the actual field to sort by
            sort_field = allowed_sort_fields.get(sort_by, "registration_date")

            # Apply sorting
            if sort_order.lower() == "asc":
                queryset = queryset.order_by(sort_field)
            else:
                queryset = queryset.order_by(f"-{sort_field}")

            # Calculate statistics
            total_registrations = queryset.count()
            pending = queryset.filter(registration_status="pending").count()
            approved = queryset.filter(registration_status="approved").count()
            rejected = queryset.filter(registration_status="rejected").count()
            attended = queryset.filter(is_attended=True).count()

            # Calculate available slots
            total_slots = event.participants_needed
            slots_available = max(0, total_slots - total_registrations)

            # Handle download request
            if download:
                if not queryset.exists():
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
                if not hasattr(first_registration.event, "created_by"):
                    raise ValidationError(
                        {
                            "event": {
                                "en": "Unable to verify event ownership due to an internal error.",
                                "ar": "تعذر التحقق من ملكية الحدث بسبب خطأ داخلي.",
                            }
                        }
                    )

                user = request.user
                if not (
                    hasattr(user, "organizer_profile")
                    and user.organizer_profile
                    and first_registration.event.created_by == user.organizer_profile
                ):
                    raise ValidationError(
                        {
                            "permission": {
                                "en": "You do not have permission to download registrations for this event.",
                                "ar": "ليس لديك إذن لتنزيل التسجيلات لهذا الحدث.",
                            }
                        }
                    )

                # Generate Excel file
                workbook = openpyxl.Workbook()
                worksheet = workbook.active
                worksheet.title = "Event Registrations"

                # Define headers for the Excel file
                headers = ["Participant Name", "Email", "Country Code", "Phone Number"]
                worksheet.append(headers)

                # Set column widths for readability
                column_widths = {"A": 25, "B": 30, "C": 15, "D": 20}
                for col, width in column_widths.items():
                    worksheet.column_dimensions[col].width = width

                # Populate Excel with data from the filtered queryset
                for registration in queryset:
                    row = [
                        registration.user.get_full_name() or registration.user.username,
                        registration.user.email,
                        registration.user.country_code or "",
                        registration.user.phone_number,
                    ]
                    worksheet.append(row)

                # Save the workbook to a buffer
                buffer = BytesIO()
                workbook.save(buffer)
                buffer.seek(0)

                # Define file path and name
                filename = "Event_Registrations.xlsx"
                file_path = os.path.join(
                    settings.STORAGE_PATH,
                    "event_registration_sheets",
                    str(pk),
                    filename,
                )
                default_storage.save(file_path, ContentFile(buffer.getvalue()))
                download_url = default_storage.url(file_path)

                return JsonResponse({"downloadUrl": download_url})

            # Paginate results
            page = self.paginate_queryset(queryset)
            if page is not None:
                serializer = self.get_serializer(page, many=True)
                response_data = {
                    "registrations": serializer.data,
                    "stats": {
                        "total": total_registrations,
                        "pending": pending,
                        "approved": approved,
                        "rejected": rejected,
                        "attended": attended,
                        "slots_available": slots_available,
                    },
                }
                return self.get_paginated_response(response_data)

            serializer = self.get_serializer(queryset, many=True)
            response_data = {
                "registrations": serializer.data,
                "stats": {
                    "total": total_registrations,
                    "pending": pending,
                    "approved": approved,
                    "rejected": rejected,
                    "attended": attended,
                    "slots_available": slots_available,
                },
            }

            return CustomResponse(
                data=response_data,
                message_en=f"Registrations for event {event.title_en or event.title_ar} retrieved successfully.",
                message_ar=f"تم استرداد تسجيلات الحدث {event.title_en or event.title_ar} بنجاح.",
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

    def get_paginated_response(self, data):
        """
        Override to handle custom response format with stats.
        """
        if isinstance(data, dict) and "registrations" in data and "stats" in data:
            # If we already have the proper structure with registrations and stats
            return self.paginator.get_paginated_response(data)
        else:
            # Default case - wrap standard data
            return self.paginator.get_paginated_response(data)

    def event_registrations_by_id(self, request, event_id=None):
        """
        Get all registrations for a specific event by direct event ID.
        Supports optional search and filtering.
        """
        try:
            # Check for download flag
            download = request.query_params.get("download", "false").lower() == "true"

            # Check if the event exists and if the user has permission to view it
            event = get_object_or_404(Event, id=event_id, is_deleted=False)

            # Check permission to access registrations
            user = request.user
            is_organizer = (
                hasattr(user, "organizer_profile")
                and user.organizer_profile
                and event.created_by == user.organizer_profile
            )

            if not is_organizer:
                raise ValidationError(
                    {
                        "permission": {
                            "en": "Only the event organizer can view all registrations.",
                            "ar": "يمكن فقط لمنظم الحدث عرض جميع التسجيلات.",
                        }
                    }
                )

            # Get all registrations for this event
            queryset = EventRegistration.objects.filter(
                event_id=event_id, is_deleted=False
            ).select_related("user", "event")

            # Apply search on user name only if search parameter is provided
            search_query = request.query_params.get("search")
            if search_query:
                queryset = queryset.filter(
                    Q(user__first_name__icontains=search_query)
                    | Q(user__last_name__icontains=search_query)
                )

            # Filter by registration status if provided
            status_param = request.query_params.get("status")
            if status_param:
                queryset = queryset.filter(registration_status=status_param)

            # Filter by payment status if provided
            payment_status = request.query_params.get("payment_status")
            if payment_status:
                queryset = queryset.filter(payment_status=payment_status)

            # Filter by attendance status if provided
            attendance = request.query_params.get("is_attended")
            if attendance is not None:
                is_attended = attendance.lower() == "true"
                queryset = queryset.filter(is_attended=is_attended)

            # Handle download request
            if download:
                if not queryset.exists():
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
                if not hasattr(first_registration.event, "created_by"):
                    raise ValidationError(
                        {
                            "event": {
                                "en": "Unable to verify event ownership due to an internal error.",
                                "ar": "تعذر التحقق من ملكية الحدث بسبب خطأ داخلي.",
                            }
                        }
                    )

                user = request.user
                if not (
                    hasattr(user, "organizer_profile")
                    and user.organizer_profile
                    and first_registration.event.created_by == user.organizer_profile
                ):
                    raise ValidationError(
                        {
                            "permission": {
                                "en": "You do not have permission to download registrations for this event.",
                                "ar": "ليس لديك إذن لتنزيل التسجيلات لهذا الحدث.",
                            }
                        }
                    )

                # Generate Excel file
                workbook = openpyxl.Workbook()
                worksheet = workbook.active
                worksheet.title = "Event Registrations"

                # Define headers for the Excel file
                headers = ["Participant Name", "Email", "Country Code", "Phone Number"]
                worksheet.append(headers)

                # Set column widths for readability
                column_widths = {"A": 25, "B": 30, "C": 15, "D": 20}
                for col, width in column_widths.items():
                    worksheet.column_dimensions[col].width = width

                # Populate Excel with data from the filtered queryset
                for registration in queryset:
                    row = [
                        registration.user.get_full_name() or registration.user.username,
                        registration.user.email,
                        registration.user.country_code or "",
                        registration.user.phone_number,
                    ]
                    worksheet.append(row)

                # Save the workbook to a buffer
                buffer = BytesIO()
                workbook.save(buffer)
                buffer.seek(0)

                # Define file path and name
                filename = "Event_Registrations.xlsx"
                file_path = os.path.join(
                    settings.STORAGE_PATH,
                    "event_registration_sheets",
                    str(event_id),
                    filename,
                )
                default_storage.save(file_path, ContentFile(buffer.getvalue()))
                download_url = default_storage.url(file_path)

                return JsonResponse({"downloadUrl": download_url})

            # Calculate statistics - get stats for all registrations for this event
            all_registrations = EventRegistration.objects.filter(
                event_id=event_id, is_deleted=False
            )
            total_registrations = all_registrations.count()
            pending = all_registrations.filter(registration_status="pending").count()
            approved = all_registrations.filter(registration_status="approved").count()
            rejected = all_registrations.filter(registration_status="rejected").count()
            attended = all_registrations.filter(is_attended=True).count()

            # Calculate available slots
            total_slots = event.participants_needed
            slots_available = max(0, total_slots - total_registrations)

            # Apply sorting
            sort_by = request.query_params.get("sort_by", "registration_date")
            sort_order = request.query_params.get("sort_order", "desc")

            # Define allowed sort fields
            allowed_sort_fields = {
                "registration_date": "registration_date",
                "name": "user__first_name",
                "email": "user__email",
                "status": "registration_status",
                "attendance": "is_attended",
                "payment": "payment_status",
            }

            # Get the actual field to sort by
            sort_field = allowed_sort_fields.get(sort_by, "registration_date")

            # Apply sorting
            if sort_order.lower() == "asc":
                queryset = queryset.order_by(sort_field)
            else:
                queryset = queryset.order_by(f"-{sort_field}")

            # Paginate results
            page = self.paginate_queryset(queryset)
            if page is not None:
                serializer = self.get_serializer(page, many=True)
                response_data = {
                    "registrations": serializer.data,
                    "stats": {
                        "total": total_registrations,
                        "pending": pending,
                        "approved": approved,
                        "rejected": rejected,
                        "attended": attended,
                        "slots_available": slots_available,
                    },
                }
                return self.get_paginated_response(response_data)

            serializer = self.get_serializer(queryset, many=True)
            response_data = {
                "registrations": serializer.data,
                "stats": {
                    "total": total_registrations,
                    "pending": pending,
                    "approved": approved,
                    "rejected": rejected,
                    "attended": attended,
                    "slots_available": slots_available,
                },
            }

            return CustomResponse(
                data=response_data,
                message_en=f"Registrations for event {event.title_en or event.title_ar} retrieved successfully.",
                message_ar=f"تم استرداد تسجيلات الحدث {event.title_en or event.title_ar} بنجاح.",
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
    Retrieve a single event registration.
    """
    try:
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        return CustomResponse(
            data=serializer.data,
            message_en="Registration retrieved successfully.",
            message_ar="تم استرداد التسجيل بنجاح.",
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


class EventFeedbackViewSet(viewsets.ModelViewSet):
    """
    ViewSet for managing event feedback.
    """

    queryset = EventFeedback.objects.filter(is_deleted=False)
    serializer_class = EventFeedbackSerializer
    pagination_class = None  # Add pagination

    def get_permissions(self):
        if self.action in ["list", "retrieve"]:
            return [AllowAny()]
        return [IsAuthenticated()]

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(user=request.user)
        return CustomResponse(
            data=serializer.data,
            message_en="Feedback submitted successfully.",
            message_ar="تم إرسال التغذية الرجعية بنجاح.",
            status_code=status.HTTP_201_CREATED,
        )

    def get_queryset(self):
        queryset = super().get_queryset()
        queryset = queryset.filter(is_deleted=False)
        event_id = self.request.query_params.get("event_id")
        if event_id:
            queryset = queryset.filter(event_id=event_id)
        return queryset

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        # page = self.paginate_queryset(queryset)
        # if page is not None:
        #     serializer = self.get_serializer(page, many=True)
        #     return self.get_paginated_response(serializer.data)

        serializer = self.get_serializer(queryset, many=True)
        return CustomResponse(
            data=serializer.data,
            message_en="Feedback retrieved successfully.",
            message_ar="تم استرداد التغذية الرجعية بنجاح.",
            status_code=status.HTTP_200_OK,
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        if instance.user != request.user:
            return CustomResponse(
                data=None,
                message_en="You do not have permission to update this feedback.",
                message_ar="ليس لديك إذن لتحديث هذه التغذية الرجعية.",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)

        return CustomResponse(
            data=serializer.data,
            message_en="Feedback updated successfully.",
            message_ar="تم تحديث التغذية الرجعية بنجاح.",
            status_code=status.HTTP_200_OK,
        )

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        # implement soft delete
        if instance.user != request.user:
            return CustomResponse(
                data=None,
                message_en="You do not have permission to delete this feedback.",
                message_ar="ليس لديك إذن لحذف هذه التغذية الرجعية.",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        instance.is_deleted = True
        instance.save()

        return CustomResponse(
            data=None,
            message_en="Feedback deleted successfully.",
            message_ar="تم حذف التغذية الرجعية بنجاح.",
            status_code=status.HTTP_204_NO_CONTENT,
        )


class EventFeedbackLikeViewSet(viewsets.ModelViewSet):
    """
    ViewSet for managing likes on event feedback.
    """

    queryset = EventFeedbackLike.objects.filter(is_deleted=False)
    serializer_class = EventFeedbackLikeSerializer
    permission_classes = [IsAuthenticated]
    authentication_classes = [TokenAuthentication]
    pagination_class = CustomPagination  # Add pagination

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

    def create(self, request, *args, **kwargs):
        feedback_id = request.data.get("feedback")

        # Check if the user has already liked the feedback
        existing_like = EventFeedbackLike.objects.filter(
            user=request.user, feedback_id=feedback_id
        ).first()

        if existing_like:
            # Toggle the like status
            existing_like.is_liked = not existing_like.is_liked
            existing_like.save()
            total_likes = EventFeedbackLike.objects.filter(
                feedback_id=feedback_id, is_liked=True
            ).count()
            return CustomResponse(
                data={
                    "like": self.get_serializer(existing_like).data,
                    "total_likes": total_likes,
                },
                message_en="Feedback like status toggled successfully.",
                message_ar="تم تعديل حالة الإعجاب بالتغذية بنجاح.",
                status_code=status.HTTP_200_OK,
            )

        # Create a new like (default to `is_liked=True`)
        serializer = self.get_serializer(data={"feedback": feedback_id, "is_liked": True})
        serializer.is_valid(raise_exception=True)
        serializer.save(user=request.user)
        total_likes = EventFeedbackLike.objects.filter(
            feedback_id=feedback_id, is_liked=True
        ).count()
        return CustomResponse(
            data={
                "like": serializer.data,
                "total_likes": total_likes,
            },
            message_en="Feedback liked successfully.",
            message_ar="تم إعجاب التغذية بنجاح.",
            status_code=status.HTTP_201_CREATED,
        )

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = self.get_serializer(queryset, many=True)
        return CustomResponse(
            data=serializer.data,
            message_en="Feedback likes retrieved successfully.",
            message_ar="تم استرداد الإعجابات بالتغذية بنجاح.",
            status_code=status.HTTP_200_OK,
        )


class UnregisterEventView(APIView):
    """
    View for unregistering from an event.
    """

    permission_classes = [IsAuthenticated]
    authentication_classes = [TokenAuthentication]

    def delete(self, request, event_id):
        try:
            # Get the event registration
            registration = get_object_or_404(
                EventRegistration, event_id=event_id, user=request.user, is_deleted=False
            )

            # Store event and user info before deletion
            event = registration.event
            user = registration.user
            unregistration_time = timezone.now()

            # Send email notification to event creator
            try:
                template = EmailTemplate.objects.get(name="event_unregistration_notification")

                context = {
                    "event_title": event.title_en or event.title_ar,
                    "user_name": user.get_full_name(),
                    "user_email": user.email,
                    "unregistration_time": unregistration_time,
                }

                subject = render_email_template_string(template.subject, context)
                html_message = render_email_template_with_base(template.content, context)
                plain_message = strip_tags(html_message)

            except EmailTemplate.DoesNotExist:
                # Fallback to static template
                subject = "Event Unregistration Notification"
                html_message = render_to_string(
                    "emails/event_unregistration_notification.html",
                    {
                        "event_title": event.title_en or event.title_ar,
                        "user_name": user.get_full_name(),
                        "user_email": user.email,
                        "unregistration_time": unregistration_time,
                    },
                )
                plain_message = strip_tags(html_message)

            # Send email asynchronously
            send_email_task.delay(
                subject,
                plain_message,
                [event.created_by.user.email],
                html_message=html_message,
            )

            # Create notification for event creator
            create_notification_for_users(
                title_en=f"Registration cancelled for '{event.title_en}'",
                title_ar=f"تم إلغاء التسجيل في '{event.title_ar}'",
                message_en=f"{user.get_full_name()} has cancelled their registration for the event on {unregistration_time.strftime('%B %d, %Y at %I:%M %p')}.",
                message_ar=f"قام {user.get_full_name()} بإلغاء التسجيل في الحدث في {unregistration_time.strftime('%d/%m/%Y الساعة %I:%M %p')}.",
                user_ids=[event.created_by.user.id],
            )

            # Create notification for the user who unregistered
            create_notification_for_users(
                title_en=f"You've cancelled your registration for '{event.title_en}'",
                title_ar=f"لقد ألغيت تسجيلك في '{event.title_ar}'",
                message_en=f"You have successfully cancelled your registration for the event on {unregistration_time.strftime('%B %d, %Y at %I:%M %p')}. Thank you for letting us know.",
                message_ar=f"لقد ألغيت تسجيلك بنجاح في الحدث في {unregistration_time.strftime('%d/%m/%Y الساعة %I:%M %p')}. شكرا لإعلامنا.",
                user_ids=[user.id],
            )

            # Permanently delete the registration
            registration.delete()

            return CustomResponse(
                data=None,
                message_en="Successfully unregistered from the event.",
                message_ar="تم إلغاء التسجيل في الحدث بنجاح.",
                status_code=status.HTTP_200_OK,
            )

        except Exception as e:
            return CustomResponse(
                data=None,
                message_en="An error occurred while unregistering from the event.",
                message_ar="حدث خطأ أثناء إلغاء التسجيل في الحدث.",
                status_code=status.HTTP_400_BAD_REQUEST,
                errors={"error": {"en": str(e), "ar": str(e)}},
            )


class RequestEventDeletionView(APIView):
    """
    API View to request deletion of an event.

    Only the creator can request deletion and only up to one week before the due date.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request, event_id):
        reason = request.data.get("reason", "")

        try:
            # Get the event
            event = get_object_or_404(
                Event, id=event_id, created_by__user=request.user, is_deleted=False
            )

            # Check if the event already has a pending deletion request
            if event.deletion_status == DeletionStatusChoices.PENDING:
                return CustomResponse(
                    message_en="A deletion request for this event is already pending.",
                    message_ar="طلب حذف هذا الحدث قيد الانتظار بالفعل.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

            # Check if the due date is set and is more than one week away
            now = timezone.now()
            if event.due_date and (event.due_date - now) < timedelta(days=7):
                return CustomResponse(
                    message_en="Events can only be deleted up to one week before the due date.",
                    message_ar="يمكن حذف الأحداث فقط حتى أسبوع واحد قبل تاريخ الاستحقاق.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

            # Update the event's deletion status to pending
            event.deletion_status = DeletionStatusChoices.PENDING
            event.save()

            # Send notification to all admins
            title_en = f"Event Deletion Request: {event.title_en}"
            title_ar = f"طلب حذف الحدث: {event.title_ar}"
            message_en = f"A deletion request has been submitted for event '{event.title_en}' by {request.user.get_full_name() or request.user.email}."
            message_ar = f"تم تقديم طلب حذف للحدث '{event.title_ar}' بواسطة {request.user.get_full_name() or request.user.email}."

            send_admin_notification(title_en, title_ar, message_en, message_ar)

            # Send email notification to all admins
            admin_users = User.objects.filter(is_staff=True, is_active=True)

            context = {
                "event": event,
                "request_date": now,
                "reason": reason,
            }

            # Attempt to get dynamic template
            try:
                template = EmailTemplate.objects.get(name="event_deletion_request_admin")
                subject = render_email_template_string(template.subject, context)
                html_message = render_email_template_with_base(template.content, context)
                plain_message = strip_tags(html_message)
            except EmailTemplate.DoesNotExist:
                subject = title_en
                html_message = render_to_string(
                    "emails/event_deletion_request_admin.html", context
                )
                plain_message = strip_tags(html_message)

            # Send to all admins
            for admin in admin_users:
                send_email_task.delay(
                    subject,
                    plain_message,
                    [admin.email],
                    html_message=html_message,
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


class AdminEventDeletionActionView(APIView):
    """
    API View for admins to approve or reject event deletion requests.
    """

    permission_classes = [IsAuthenticated, IsAdminUser]

    def post(self, request):
        event_id = request.data.get("event_id")
        action = request.data.get("action", "").lower()
        rejection_reason = request.data.get("rejection_reason", "")

        if not event_id:
            return CustomResponse(
                message_en="Event ID is required.",
                message_ar="معرف الحدث مطلوب.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        if action not in ["approve", "reject"]:
            return CustomResponse(
                message_en="Invalid action. Must be either 'approve' or 'reject'.",
                message_ar="إجراء غير صالح. يجب أن يكون إما 'approve' أو 'reject'.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        try:
            # Get the event
            event = get_object_or_404(
                Event,
                id=event_id,
                is_deleted=False,
                deletion_status=DeletionStatusChoices.PENDING,
            )

            now = timezone.now()
            user = event.created_by.user

            if action == "approve":
                # Get deletion request date (this is a placeholder, you might need to store this)
                request_date = now - timedelta(days=1)  # Example, replace with actual logic

                # Update the event's deletion status and perform soft delete
                event.deletion_status = DeletionStatusChoices.APPROVED
                event.is_deleted = True
                event.save()

                # Send notification to the user
                title_en = "Event Deletion Request Approved"
                title_ar = "تمت الموافقة على طلب حذف الحدث"
                message_en = (
                    f"Your request to delete event '{event.title_en}' has been approved."
                )
                message_ar = f"تمت الموافقة على طلبك لحذف الحدث '{event.title_ar}'."

                create_notification_for_users(
                    title_en=title_en,
                    title_ar=title_ar,
                    message_en=message_en,
                    message_ar=message_ar,
                    user_ids=[user.id],
                )

                # Send email notification to the user
                context = {
                    "user": event.created_by.user,
                    "event": event,
                    "request_date": request_date,
                    "approval_date": now,
                }

                try:
                    template = EmailTemplate.objects.get(name="event_deletion_approved")
                    subject = render_email_template_string(template.subject, context)
                    html_message = render_email_template_with_base(template.content, context)
                    plain_message = strip_tags(html_message)
                except EmailTemplate.DoesNotExist:
                    subject = title_en  # fallback subject
                    html_message = render_to_string(
                        "emails/event_deletion_approved.html", context
                    )
                    plain_message = strip_tags(html_message)

                send_email_task.delay(
                    subject,
                    plain_message,
                    [event.created_by.user.email],
                    html_message=html_message,
                )

                # Notify all registered users
                registrations = event.event_registrations.filter(is_deleted=False)
                if registrations.exists():
                    registered_user_ids = list(registrations.values_list("user_id", flat=True))

                    reg_title_en = "Event Deleted"
                    reg_title_ar = "تم حذف الحدث"
                    reg_message_en = f"The event '{event.title_en}' you registered for has been deleted by the organizer."
                    reg_message_ar = (
                        f"تم حذف الحدث '{event.title_ar}' الذي سجلت فيه من قبل المنظم."
                    )

                    create_notification_for_users(
                        title_en=reg_title_en,
                        title_ar=reg_title_ar,
                        message_en=reg_message_en,
                        message_ar=reg_message_ar,
                        user_ids=registered_user_ids,
                    )

                    # Send emails to registered users
                    # Prepare context for rendering
                    context = {
                        "event": event,
                        "deletion_date": now,
                    }

                    try:
                        # Attempt to load dynamic template from database
                        template = EmailTemplate.objects.get(name="event_deleted_notification")
                        subject = render_email_template_string(template.subject, context)
                        html_message_reg = render_email_template_with_base(
                            template.content, context
                        )
                        plain_message_reg = strip_tags(html_message_reg)
                    except EmailTemplate.DoesNotExist:
                        # Fallback to static template if not found
                        subject = reg_title_en
                        html_message_reg = render_to_string(
                            "emails/event_deleted_notification.html", context
                        )
                        plain_message_reg = strip_tags(html_message_reg)

                    # Send email to all registered users
                    for reg_user_id in registered_user_ids:
                        try:
                            reg_user = User.objects.get(id=reg_user_id)
                            send_email_task.delay(
                                subject,
                                plain_message_reg,
                                [reg_user.email],
                                html_message=html_message_reg,
                            )
                        except User.DoesNotExist:
                            continue

                return CustomResponse(
                    message_en="Event deletion request approved successfully.",
                    message_ar="تمت الموافقة على طلب حذف الحدث بنجاح.",
                    status_code=status.HTTP_200_OK,
                )

            elif action == "reject":
                if not rejection_reason:
                    return CustomResponse(
                        message_en="Rejection reason is required.",
                        message_ar="سبب الرفض مطلوب.",
                        status_code=status.HTTP_400_BAD_REQUEST,
                    )

                # Update the event's deletion status
                event.deletion_status = DeletionStatusChoices.REJECTED
                event.deletion_rejected_reason = rejection_reason
                event.save()

                # Send notification to the user
                title_en = "Event Deletion Request Rejected"
                title_ar = "تم رفض طلب حذف الحدث"
                message_en = f"Your request to delete event '{event.title_en}' has been rejected. Reason: {rejection_reason}"
                message_ar = (
                    f"تم رفض طلبك لحذف الحدث '{event.title_ar}'. السبب: {rejection_reason}"
                )

                create_notification_for_users(
                    title_en=title_en,
                    title_ar=title_ar,
                    message_en=message_en,
                    message_ar=message_ar,
                    user_ids=[user.id],
                )

                # Send email notification to the user
                request_date = now - timedelta(days=1)  # Example, replace with actual logic
                context = {
                    "user": event.created_by.user,
                    "event": event,
                    "request_date": request_date,
                    "rejection_date": now,
                    "rejection_reason": rejection_reason,
                }

                try:
                    template = EmailTemplate.objects.get(name="event_deletion_rejected")
                    subject = render_email_template_string(template.subject, context)
                    html_message = render_email_template_with_base(template.content, context)
                    plain_message = strip_tags(html_message)
                except EmailTemplate.DoesNotExist:
                    subject = title_en  # fallback
                    html_message = render_to_string(
                        "emails/event_deletion_rejected.html", context
                    )
                    plain_message = strip_tags(html_message)

                send_email_task.delay(
                    subject,
                    plain_message,
                    [event.created_by.user.email],
                    html_message=html_message,
                )

                return CustomResponse(
                    message_en="Event deletion request rejected successfully.",
                    message_ar="تم رفض طلب حذف الحدث بنجاح.",
                    status_code=status.HTTP_200_OK,
                )

        except Event.DoesNotExist:
            return CustomResponse(
                message_en="Event not found or deletion is not pending.",
                message_ar="الحدث غير موجود أو الحذف ليس قيد الانتظار.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        except Exception as e:
            return CustomResponse(
                message_en=f"An error occurred: {str(e)}",
                message_ar=f"حدث خطأ: {str(e)}",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


class EventTimeSlotViewSet(viewsets.ModelViewSet):
    serializer_class = EventTimeSlotSerializer
    filter_backends = [filters.DjangoFilterBackend]
    filterset_fields = ["date"]
    pagination_class = CustomPagination

    def get_queryset(self):
        event_id = self.request.query_params.get("event_id")
        if not event_id:
            return EventTimeSlot.objects.none()

        # Get all time slots for the event
        time_slots = EventTimeSlot.objects.filter(
            event_id=event_id, is_deleted=False
        ).select_related("event")

        # Filter time slots that have available capacity
        available_time_slots = []
        for time_slot in time_slots:
            # Count registrations for this event
            registrations_count = EventRegistration.objects.filter(
                event=time_slot.event, time_slot=time_slot, is_deleted=False
            ).count()

            # Add time slot to result if it has capacity
            if registrations_count < time_slot.participants_needed:
                available_time_slots.append(time_slot.id)

        return time_slots.filter(id__in=available_time_slots)

    def _get_remaining_participants(self, event):
        """Helper method to calculate remaining participants."""
        total_existing = (
            EventTimeSlot.objects.filter(event=event).aggregate(
                total=models.Sum("participants_needed")
            )["total"]
            or 0
        )
        return event.participants_needed - total_existing

    def list(self, request, *args, **kwargs):
        try:
            queryset = self.filter_queryset(self.get_queryset())
            event_id = request.query_params.get("event_id")
            if not event_id:
                raise ValidationError(
                    {
                        "event_id": {
                            "en": "Event ID is required.",
                            "ar": "معرف الحدث مطلوب.",
                        }
                    }
                )
            event = get_object_or_404(Event, id=event_id)

            page = self.paginate_queryset(queryset)
            remaining = self._get_remaining_participants(event)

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
            event = instance.event
            serializer = self.get_serializer(instance)
            remaining = self._get_remaining_participants(event)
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
        event = serializer.validated_data["event"]
        if event.created_by.user != self.request.user:
            raise ValidationError(
                {
                    "permission": {
                        "en": "Only the event creator can create time slots.",
                        "ar": "يمكن فقط لمنشئ الحدث إنشاء الفترات الزمنية.",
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
        if instance.event.created_by.user != self.request.user:
            raise ValidationError(
                {
                    "permission": {
                        "en": "Only the event creator can update time slots.",
                        "ar": "يمكن فقط لمنشئ الحدث تحديث الفترات الزمنية.",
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
            if instance.event.created_by.user != self.request.user:
                raise ValidationError(
                    {
                        "permission": {
                            "en": "Only the event creator can delete time slots.",
                            "ar": "يمكن فقط لمنشئ الحدث حذف الفترات الزمنية.",
                        }
                    }
                )
            self.perform_destroy(instance)
            return CustomResponse(
                data=None,
                message_en="Time slot deleted successfully",
                message_ar="تم حذف الفترة الزمنية بنجاح",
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
