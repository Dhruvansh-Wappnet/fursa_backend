from __future__ import annotations

from rest_framework import serializers

from .models import UserNotification


class UserNotificationSerializer(serializers.ModelSerializer):
    title = serializers.CharField(source="notification.title")
    message = serializers.CharField(source="notification.message")

    class Meta:
        model = UserNotification
        fields = [
            "id",
            "title",
            "message",
            "is_read",
            "created_at",
            "is_deleted",
            "deleted_at",
        ]
        read_only_fields = ["id", "title", "message", "is_deleted", "deleted_at", "created_at"]
