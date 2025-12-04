from __future__ import annotations

from rest_framework import serializers

from .models import UserNotification


class UserNotificationSerializer(serializers.ModelSerializer):
    title_en = serializers.CharField(source="notification.title_en")
    title_ar = serializers.CharField(source="notification.title_ar")

    message_en = serializers.CharField(source="notification.message_en")
    message_ar = serializers.CharField(source="notification.message_ar")

    class Meta:
        model = UserNotification
        fields = [
            "id",
            "title_en",
            "title_ar",
            "message_en",
            "message_ar",
            "is_read",
            "created_at",
            "is_deleted",
            "deleted_at",
        ]
        read_only_fields = [
            "id",
            "title_en",
            "title_ar",
            "message_en",
            "message_ar",
            "is_deleted",
            "deleted_at",
            "created_at",
        ]
