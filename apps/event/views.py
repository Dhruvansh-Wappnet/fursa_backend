from __future__ import annotations

from rest_framework import status
from rest_framework import viewsets
from rest_framework.authentication import TokenAuthentication
from rest_framework.permissions import IsAuthenticated

from .models import Event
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
