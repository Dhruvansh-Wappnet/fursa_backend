from __future__ import annotations

from django.utils.timezone import now
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework import generics
from rest_framework import status

from .models import UserNotification
from .serializers import UserNotificationSerializer
from apps.base.paginator import CustomPagination
from apps.base.response import CustomResponse


class UserNotificationListView(generics.ListAPIView):
    """List all notifications for the authenticated user with filtering and unread count."""

    serializer_class = UserNotificationSerializer
    pagination_class = CustomPagination

    def get_queryset(self):
        """Filter notifications based on user and `is_deleted` status."""
        user = self.request.user
        is_read_filter = self.request.query_params.get("is_read", None)

        queryset = UserNotification.objects.filter(user=user, is_deleted=False)

        if is_read_filter == "false":
            queryset = queryset.filter(is_read=False)
        elif is_read_filter == "true":
            queryset = queryset.filter(is_read=True)

        return queryset.order_by("-created_at")

    @swagger_auto_schema(
        manual_parameters=[
            openapi.Parameter(
                name="is_read",
                in_=openapi.IN_QUERY,
                description="Filter notifications by read status ('true' or 'false')",
                type=openapi.TYPE_STRING,
                enum=["true", "false"],
            ),
            openapi.Parameter(
                name="page",
                in_=openapi.IN_QUERY,
                description="Page number for pagination (optional)",
                type=openapi.TYPE_INTEGER,
                required=False,
            ),
            openapi.Parameter(
                name="limit",
                in_=openapi.IN_QUERY,
                description="Number of notifications per page (optional)",
                type=openapi.TYPE_INTEGER,
                required=False,
            ),
        ],
    )
    def get(self, request, *args, **kwargs):
        return self.list(request, *args, **kwargs)

    def list(self, request, *args, **kwargs):
        """Return notifications with unread count, handling pagination properly."""
        queryset = self.get_queryset()
        unread_count = UserNotification.objects.filter(
            user=request.user, is_read=False, is_deleted=False
        ).count()

        # Check if pagination parameters are provided
        page_param = self.request.query_params.get("page", None)
        limit_param = self.request.query_params.get("limit", None)

        if page_param is not None or limit_param is not None:
            # Apply pagination if either page or limit is provided
            page = self.paginate_queryset(queryset)
            if page is not None:
                data = self.get_serializer(page, many=True).data
                response = self.get_paginated_response(data)
            else:
                data = self.get_serializer(queryset, many=True).data
                response = CustomResponse(
                    data=data,
                    message_en="Data retrieved successfully",
                    message_ar="تم استرجاع البيانات بنجاح",
                    status_code=200,
                )
        else:
            # Return all results without pagination
            data = self.get_serializer(queryset, many=True).data
            response = CustomResponse(
                data=data,
                message_en="Data retrieved successfully",
                message_ar="تم استرجاع البيانات بنجاح",
                status_code=200,
            )

        response.data["unread_count"] = unread_count
        return response


class MarkNotificationReadView(generics.UpdateAPIView):
    """Mark notifications as read (specific IDs or all)."""

    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "notification_ids": openapi.Schema(
                    type=openapi.TYPE_ARRAY,
                    items=openapi.Items(type=openapi.TYPE_INTEGER),
                    description="List of notification IDs to mark as read",
                ),
                "mark_all": openapi.Schema(
                    type=openapi.TYPE_BOOLEAN,
                    description="If true, mark all notifications as read",
                ),
                "is_read": openapi.Schema(
                    type=openapi.TYPE_BOOLEAN,
                    description="Mark notifications as read (true) or unread (false)",
                ),
            },
            required=[],  # Allow either field, but validate in the method
        )
    )
    def patch(self, request, *args, **kwargs):
        """Mark notifications as read for given IDs or all."""
        notification_ids = request.data.get("notification_ids", [])
        mark_all = request.data.get("mark_all", False)
        is_read = request.data.get("is_read", None)

        if is_read is None:
            return CustomResponse(
                message_en="The 'is_read' field must be provided.",
                message_ar="يجب تقديم الحقل 'is_read'.",
                status_code=status.HTTP_400_BAD_REQUEST,
                errors_en="The 'is_read' field must be provided.",
                errors_ar="يجب تقديم الحقل 'is_read'.",
            )

        if not notification_ids and not mark_all:
            return CustomResponse(
                message_en="Either 'notification_ids' or 'mark_all' must be provided.",
                message_ar="يجب تقديم 'notification_ids' أو 'mark_all'.",
                status_code=status.HTTP_400_BAD_REQUEST,
                errors_en="Either 'notification_ids' or 'mark_all' must be provided.",
                errors_ar="يجب تقديم 'notification_ids' أو 'mark_all'.",
            )

        if notification_ids and mark_all:
            return CustomResponse(
                message_en=(
                    "Only one of 'notification_ids' or 'mark_all' should be provided, not both."
                ),
                message_ar=("يجب تقديم 'notification_ids' أو 'mark_all' فقط، وليس كلاهما."),
                status_code=status.HTTP_400_BAD_REQUEST,
                errors_en="Pass either 'notification_ids' or 'mark_all', not both.",
                errors_ar="قدم 'notification_ids' أو 'mark_all' فقط، وليس كلاهما.",
            )

        user_notifications = UserNotification.objects.filter(
            user=request.user, is_deleted=False
        )

        if mark_all:
            user_notifications.update(is_read=is_read)
        elif notification_ids:
            user_notifications.filter(id__in=notification_ids).update(is_read=is_read)

        if is_read:
            message_en = "Notifications marked as read."
            message_ar = "تم وضع علامة مقروءة على الإشعارات."
        else:
            message_en = "Notifications marked as unread."
            message_ar = "تم وضع علامة غير مقروءة على الإشعارات."

        return CustomResponse(
            message_en=message_en,
            message_ar=message_ar,
            status_code=status.HTTP_200_OK,
        )


class DeleteNotificationView(generics.DestroyAPIView):
    """Soft delete notifications (specific IDs or all)."""

    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "notification_ids": openapi.Schema(
                    type=openapi.TYPE_ARRAY,
                    items=openapi.Items(type=openapi.TYPE_INTEGER),
                    description="List of notification IDs to delete",
                ),
                "delete_all": openapi.Schema(
                    type=openapi.TYPE_BOOLEAN,
                    description="If true, delete all notifications",
                ),
            },
            required=[],
        )
    )
    def delete(self, request, *args, **kwargs):
        """Soft delete notifications for given IDs or all."""
        notification_ids = request.data.get("notification_ids", [])
        delete_all = request.data.get("delete_all", False)

        if not notification_ids and not delete_all:
            return CustomResponse(
                message_en="Either 'notification_ids' or 'delete_all' must be provided.",
                message_ar="يجب تقديم 'notification_ids' أو 'delete_all'.",
                status_code=status.HTTP_400_BAD_REQUEST,
                errors_en="Either 'notification_ids' or 'delete_all' must be provided.",
                errors_ar="يجب تقديم 'notification_ids' أو 'delete_all'.",
            )

        if notification_ids and delete_all:
            return CustomResponse(
                message_en=(
                    "Only one of 'notification_ids' or 'delete_all' should be provided, not both."
                ),
                message_ar=("يجب تقديم 'notification_ids' أو 'delete_all' فقط، وليس كلاهما."),
                status_code=status.HTTP_400_BAD_REQUEST,
                errors_en="Pass either 'notification_ids' or 'delete_all', not both.",
                errors_ar="قدم 'notification_ids' أو 'delete_all' فقط، وليس كلاهما.",
            )

        user_notifications = UserNotification.objects.filter(
            user=request.user, is_deleted=False
        )

        if delete_all:
            user_notifications.update(is_deleted=True, deleted_at=now())
        elif notification_ids:
            user_notifications.filter(id__in=notification_ids).update(
                is_deleted=True, deleted_at=now()
            )

        return CustomResponse(
            message_en="Notifications deleted successfully.",
            message_ar="تم حذف الإشعارات بنجاح.",
            status_code=status.HTTP_200_OK,
        )
