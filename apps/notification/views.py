from __future__ import annotations

from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet

from .models import Notification
from .serializers import BulkUpdateDeleteSerializer
from .serializers import NotificationSerializer
from apps.base.paginator import CustomPageNumberPagination


class NotificationViewSet(ModelViewSet):
    queryset = Notification.objects.all()
    serializer_class = NotificationSerializer
    pagination_class = CustomPageNumberPagination

    def get_queryset(self):
        """Retrieve notifications for the authenticated user."""
        user = self.request.user
        queryset = Notification.objects.filter(users=user)

        # Filter based on the 'is_read' query parameter
        is_read = self.request.query_params.get("is_read")
        if is_read is not None:
            queryset = queryset.filter(is_read=is_read.lower() == "true")

        return queryset

    @swagger_auto_schema(
        manual_parameters=[
            openapi.Parameter(
                "is_read",
                openapi.IN_QUERY,
                description="Filter notifications by read status. Use 'true' for read and 'false' for unread.",
                type=openapi.TYPE_BOOLEAN,
            )
        ]
    )
    def list(self, request, *args, **kwargs):
        """
        Retrieve a list of notifications for the authenticated user.
        Also includes the count of unread notifications (where is_read=False).
        """
        notifications = self.get_queryset()
        unread_count = notifications.filter(is_read=False).count()

        # Get the paginated response for notifications
        page = self.paginate_queryset(notifications)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(
                {
                    "notifications": serializer.data,
                    "unread_count": unread_count,
                }
            )

        # If not paginated, return the response directly
        serializer = self.get_serializer(notifications, many=True)
        return Response(
            {
                "notifications": serializer.data,
                "unread_count": unread_count,
            }
        )

    @swagger_auto_schema(
        operation_description="Mark notifications as read/unread in bulk",
        request_body=BulkUpdateDeleteSerializer,
    )
    @action(detail=False, methods=["patch"], url_path="read-unread")
    def bulk_read(self, request):
        """Mark notifications as read/unread in bulk."""
        notification_ids = request.data.get("ids", [])
        is_read = request.data.get("is_read", True)

        if not notification_ids:
            return Response({"error": "Notification IDs are required."}, status=400)

        # Ensure that the notifications belong to the authenticated user
        notifications = Notification.objects.filter(
            id__in=notification_ids, users=request.user
        )

        if notifications.count() != len(notification_ids):
            return Response(
                {"error": "Some notifications do not belong to this user."}, status=403
            )

        notifications.update(is_read=is_read)
        return Response({"message": "Notifications updated successfully."}, status=200)

    @swagger_auto_schema(
        operation_description="Delete notifications in bulk",
        request_body=BulkUpdateDeleteSerializer,
    )
    @action(detail=False, methods=["delete"], url_path="delete")
    def bulk_delete(self, request):
        """Delete notifications in bulk."""
        notification_ids = request.data.get("ids", [])

        if not notification_ids:
            return Response({"error": "Notification IDs are required."}, status=400)

        # Ensure that the notifications belong to the authenticated user
        notifications = Notification.objects.filter(
            id__in=notification_ids, users=request.user
        )

        if notifications.count() != len(notification_ids):
            return Response(
                {"error": "Some notifications do not belong to this user."}, status=403
            )

        notifications.delete()
        return Response({"message": "Notifications deleted successfully."}, status=200)
