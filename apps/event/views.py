from __future__ import annotations

from django.utils import timezone
from rest_framework import serializers
from rest_framework import status
from rest_framework import viewsets
from rest_framework.authentication import TokenAuthentication
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated

from .models import Event
from .models import EventRegistration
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
        user = request.user
        if not hasattr(user, "organizer_profile") or not user.organizer_profile:
            return CustomResponse(
                data=None,
                message="Only organizations can create events",
                status_code=status.HTTP_403_FORBIDDEN,
                errors={"detail": "User is not an organization"},
            )

        organizer_profile = user.organizer_profile
        serializer = self.get_serializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        serializer.save(created_by=organizer_profile)

        # Re-fetch the instance with related fields and re-serialize
        instance = Event.objects.prefetch_related("event_images", "event_sponsor_images").get(
            id=serializer.instance.id
        )
        response_serializer = self.get_serializer(instance)

        return CustomResponse(
            data=response_serializer.data,
            message="Event created successfully",
            status_code=status.HTTP_201_CREATED,
        )

    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        user_org = getattr(request.user, "organizer_profile", None)
        if not user_org or instance.created_by != user_org:
            return CustomResponse(
                data=None,
                message="You can only update your own events",
                status_code=status.HTTP_403_FORBIDDEN,
                errors={"detail": "Permission denied"},
            )

        serializer = self.get_serializer(
            instance, data=request.data, partial=True, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)

        return CustomResponse(
            data=serializer.data,
            message="Event updated successfully",
            status_code=status.HTTP_200_OK,
        )

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        user_org = getattr(request.user, "organizer_profile", None)
        if not user_org or instance.created_by != user_org:
            return CustomResponse(
                data=None,
                message="You can only delete your own events",
                status_code=status.HTTP_403_FORBIDDEN,
                errors={"detail": "Permission denied"},
            )

        self.perform_destroy(instance)
        return CustomResponse(
            data=None,
            message="Event deleted successfully",
            status_code=status.HTTP_204_NO_CONTENT,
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
            message="Events retrieved successfully",
            status_code=status.HTTP_200_OK,
        )

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        return CustomResponse(
            data=serializer.data,
            message="Event retrieved successfully",
            status_code=status.HTTP_200_OK,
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

            try:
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
                    message="Successfully registered for the event.",
                    status_code=status.HTTP_201_CREATED,
                )
            except serializers.ValidationError as e:
                # Check for slots error
                if "opportunity" in e.detail and "No remaining slots" in str(
                    e.detail.get("opportunity", [""])[0]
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
                        message=str(e.detail.get("opportunity", ["No slots available"])[0]),
                        status_code=status.HTTP_400_BAD_REQUEST,
                        errors=e.detail,
                    )
                # Handle other validation errors
                return CustomResponse(
                    message="Registration validation failed.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    errors=e.detail,
                )
        except Exception as e:
            return CustomResponse(
                message=f"Error registering for event: {str(e)}",
                status_code=status.HTTP_400_BAD_REQUEST,
                errors={"detail": str(e)},
            )


class EventRegistrationViewSet(viewsets.ModelViewSet):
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
        event_id = request.data.get("event")
        if not event_id:
            return CustomResponse(
                message="Event ID is required to register.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        try:
            event = Event.objects.get(id=event_id)
        except Event.DoesNotExist:
            return CustomResponse(
                message=f"Event with ID {event_id} does not exist.",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        serializer = self.get_serializer(
            data={"event": event_id}, context={"request": request}
        )

        try:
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
                message="Successfully registered for the event.",
                status_code=status.HTTP_201_CREATED,
            )
        except serializers.ValidationError as e:
            # Check for slots error
            if "opportunity" in e.detail and "No remaining slots" in str(
                e.detail.get("opportunity", [""])[0]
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
                    message=str(e.detail.get("opportunity", ["No slots available"])[0]),
                    status_code=status.HTTP_400_BAD_REQUEST,
                    errors=e.detail,
                )
            # Handle other validation errors
            return CustomResponse(
                message="Registration validation failed.",
                status_code=status.HTTP_400_BAD_REQUEST,
                errors=e.detail,
            )

    def update(self, request, *args, **kwargs):
        instance = self.get_object()

        # Only organization users can update registration status
        user = request.user
        if not (
            hasattr(user, "organizer_profile")
            and user.organizer_profile
            and instance.event.created_by == user.organizer_profile
        ):
            return CustomResponse(
                message="Only the event organizer can update registrations.",
                status_code=status.HTTP_403_FORBIDDEN,
            )

        serializer = self.get_serializer(
            instance, data=request.data, partial=True, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        registration = serializer.save()  # noqa

        return CustomResponse(
            data=serializer.data,
            message="Registration updated successfully.",
            status_code=status.HTTP_200_OK,
        )

    def destroy(self, request, *args, **kwargs):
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
            return CustomResponse(
                message="You don't have permission to cancel this registration.",
                status_code=status.HTTP_403_FORBIDDEN,
            )

        # Soft delete instead of hard delete
        instance.is_deleted = True
        instance.save()

        return CustomResponse(
            message="Registration cancelled successfully.",
            status_code=status.HTTP_200_OK,
        )

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())

        # Filter by event if provided
        event_id = request.query_params.get("event")
        if event_id:
            queryset = queryset.filter(event_id=event_id)

        # Filter by status if provided
        status_param = request.query_params.get("status")
        if status_param:
            queryset = queryset.filter(status=status_param)

        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = self.get_serializer(queryset, many=True)
        return CustomResponse(
            data=serializer.data,
            message="Registrations retrieved successfully.",
            status_code=status.HTTP_200_OK,
        )

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance)

        return CustomResponse(
            data=serializer.data,
            message="Registration retrieved successfully.",
            status_code=status.HTTP_200_OK,
        )

    @action(detail=False, methods=["get"], url_path="my-registrations")
    def my_registrations(self, request):
        """Get all registrations for the current user"""
        queryset = EventRegistration.objects.filter(
            user=request.user, is_deleted=False
        ).select_related("event")

        # Filter by status if provided
        status_param = request.query_params.get("status")
        if status_param:
            queryset = queryset.filter(status=status_param)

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
            message="Your registrations retrieved successfully.",
            status_code=status.HTTP_200_OK,
        )

    @action(detail=False, methods=["get"], url_path="event-registrations/(?P<event_id>[^/.]+)")
    def event_registrations(self, request, event_id=None):
        """Get all registrations for a specific event (for organizers only)"""
        try:
            event = Event.objects.get(pk=event_id)
        except Event.DoesNotExist:
            return CustomResponse(
                message=f"Event with ID {event_id} does not exist.",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        # Check if user is the organizer
        user = request.user
        if not (
            hasattr(user, "organizer_profile")
            and user.organizer_profile
            and event.created_by == user.organizer_profile
        ):
            return CustomResponse(
                message="Only the event organizer can view all registrations.",
                status_code=status.HTTP_403_FORBIDDEN,
            )

        queryset = EventRegistration.objects.filter(
            event=event, is_deleted=False
        ).select_related("user")

        # Filter by status if provided
        status_param = request.query_params.get("status")
        if status_param:
            queryset = queryset.filter(status=status_param)

        # Get registration stats
        registration_stats = {
            "total": queryset.count(),
            "pending": queryset.filter(status="pending").count(),
            "approved": queryset.filter(status="approved").count(),
            "rejected": queryset.filter(status="rejected").count(),
            "attended": queryset.filter(is_attended=True).count(),
            "slots_available": max(0, event.participants_needed - queryset.count()),
        }

        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            paginated_response = self.get_paginated_response(serializer.data)
            paginated_response.data["stats"] = registration_stats
            return paginated_response

        serializer = self.get_serializer(queryset, many=True)
        return CustomResponse(
            data={"registrations": serializer.data, "stats": registration_stats},
            message=f"Registrations for event {event.title_en or event.title_ar} retrieved successfully.",
            status_code=status.HTTP_200_OK,
        )
