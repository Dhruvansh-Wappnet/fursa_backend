from __future__ import annotations

import os
from io import BytesIO

import openpyxl
from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework import viewsets
from rest_framework.authentication import TokenAuthentication
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated

from .models import Event
from .models import EventFeedback
from .models import EventFeedbackLike
from .models import EventRegistration
from .serializers import EventFeedbackLikeSerializer
from .serializers import EventFeedbackSerializer
from .serializers import EventRegistrationSerializer
from .serializers import EventSerializer
from apps.base.paginator import CustomPagination
from apps.base.response import CustomResponse


class EventViewSet(viewsets.ModelViewSet):
    queryset = Event.objects.all()
    serializer_class = EventSerializer
    pagination_class = CustomPagination
    permission_classes = [IsAuthenticated]
    authentication_classes = [TokenAuthentication]

    def get_queryset(self):
        queryset = super().get_queryset()
        org_id = self.request.query_params.get("organization", None)
        if org_id:
            queryset = queryset.filter(created_by__id=org_id)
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

            serializer = self.get_serializer(
                instance, data=request.data, partial=True, context={"request": request}
            )
            serializer.is_valid(raise_exception=True)
            self.perform_update(serializer)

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

    def list(self, request, *args, **kwargs):
        try:
            queryset = self.filter_queryset(self.get_queryset())

            # Check for download flag
            download = request.query_params.get("download", "false").lower() == "true"

            # Filter by event if provided
            event_id = request.query_params.get("event")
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

    def retrieve(self, request, *args, **kwargs):
        """
        Retrieve a single event by its ID.
        """
        try:
            instance = self.get_object()
            serializer = self.get_serializer(instance)

            # Add information about remaining slots
            data = serializer.data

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
                        "event": {
                            "id": event.id,
                            "title": event.title_en or event.title_ar,
                        },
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

            event = get_object_or_404(Event, id=event_id)

            serializer = self.get_serializer(
                data={"event": event_id}, context={"request": request}
            )
            serializer.is_valid(raise_exception=True)
            registration = serializer.save()  # noqa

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
                        "event": {"id": event.id, "title": event.title_en or event.title_ar},
                        "due_date": event.due_date,
                    },
                    message_en=str(e.detail.get("event", ["Registration closed"])[0]),
                    message_ar="تم إغلاق التسجيل",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    errors=e.detail,
                )
            # Handle creator cannot register error
            elif "event" in e.detail and "creators cannot register" in str(
                e.detail.get("event", [""])[0]
            ):
                return CustomResponse(
                    data={
                        "event": {"id": event.id, "title": event.title_en or event.title_ar}
                    },
                    message_en=str(e.detail.get("event", ["Creator cannot register"])[0]),
                    message_ar="لا يمكن للمنشئ التسجيل",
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

            # Filter by event if provided
            event_id = request.query_params.get("event")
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
    permission_classes = [IsAuthenticated]
    authentication_classes = [TokenAuthentication]
    pagination_class = CustomPagination  # Add pagination

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(user=request.user)
        return CustomResponse(
            data=serializer.data,
            message="Feedback submitted successfully.",
            status_code=status.HTTP_201_CREATED,
        )

    def get_queryset(self):
        queryset = super().get_queryset()
        event_id = self.request.query_params.get("event_id")
        if event_id:
            queryset = queryset.filter(event_id=event_id)
        return queryset

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = self.get_serializer(queryset, many=True)
        return CustomResponse(
            data=serializer.data,
            message="Feedback retrieved successfully.",
            status_code=status.HTTP_200_OK,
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
                message="Feedback like status toggled successfully.",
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
            message="Feedback liked successfully.",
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
            message="Feedback likes retrieved successfully.",
            status_code=status.HTTP_200_OK,
        )
