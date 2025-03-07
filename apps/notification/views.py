from rest_framework import status, viewsets
from rest_framework.decorators import action
from apps.notification.models import Notification, UserNotification
from apps.authentication.models import CustomUser as User
from apps.notification.serializers import (
    NotificationSerializer,
    UserNotificationSerializer,
    UserNotificationUpdateSerializer,
)
from apps.base.response import CustomResponse
from apps.base.paginator import CustomPagination


class NotificationViewSet(viewsets.ModelViewSet):
    """
    CRUD operations for Notifications.
    """
    queryset = Notification.objects.all()
    serializer_class = NotificationSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        if serializer.is_valid():
            # Get the authenticated user from the request
            user = request.user

            # Create a notification
            notification = serializer.save()

            # Create a UserNotification only for the authenticated user
            UserNotification.objects.create(user=user, notification=notification)

            return CustomResponse(
                data=serializer.data,
                message="Notification created successfully for the authenticated user.",
                status_code=status.HTTP_201_CREATED,
            )

        return CustomResponse(
            errors=serializer.errors,
            message="Failed to create notification.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )




class UserNotificationViewSet(viewsets.ModelViewSet):
    """
    CRUD operations for User Notifications.
    """
    serializer_class = UserNotificationSerializer
    pagination_class = CustomPagination

    def get_queryset(self):
        return UserNotification.objects.filter(user=self.request.user).order_by("-created_at")

    def list(self, request, *args, **kwargs):
        queryset = self.get_queryset()
        page = self.paginate_queryset(queryset)
        serializer = self.get_serializer(page, many=True)

        unread_count = queryset.filter(is_read=False).count()
        response_data = {
            "notifications": serializer.data,
            "unread_count": unread_count,
        }

        return self.get_paginated_response(response_data)

    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return CustomResponse(
                data=serializer.data,
                message="User notification updated successfully.",
                status_code=status.HTTP_200_OK,
            )
        return CustomResponse(
            errors=serializer.errors,
            message="Failed to update user notification.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        instance.delete()
        return CustomResponse(
            message="User notification deleted successfully.",
            status_code=status.HTTP_204_NO_CONTENT,
        )

    @action(detail=False, methods=["PATCH"], url_path="mark-read")
    def mark_read(self, request):
        """
        Bulk update the 'is_read' status of notifications.
        Accepts either a list of notification IDs or the 'mark_all' flag.
        """
        serializer = UserNotificationUpdateSerializer(data=request.data)
        if not serializer.is_valid():
            return CustomResponse(
                errors=serializer.errors,
                message="Invalid data provided.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        notification_ids = serializer.validated_data.get("notification_ids", [])
        is_read = serializer.validated_data["is_read"]
        mark_all = serializer.validated_data.get("mark_all", False)

        user_notifications = UserNotification.objects.filter(user=request.user)

        if mark_all:
            user_notifications.update(is_read=is_read)
        elif notification_ids:
            user_notifications.filter(id__in=notification_ids).update(is_read=is_read)
        else:
            return CustomResponse(
                message="Provide either 'notification_ids' or set 'mark_all' to True.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        unread_count = user_notifications.filter(is_read=False).count()
        return CustomResponse(
            message="Notifications updated successfully.",
            data={"unread_count": unread_count},
            status_code=status.HTTP_200_OK,
        )
