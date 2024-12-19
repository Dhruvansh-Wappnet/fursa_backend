from __future__ import annotations

from rest_framework import serializers

from .models import Notification
from apps.authentication.models import CustomUser as User


class NotificationSerializer(serializers.ModelSerializer):
    user_ids = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(), many=True, write_only=True, required=False
    )

    class Meta:
        model = Notification
        fields = [
            "id",
            "user_ids",
            "title",
            "message",
            "is_read",
            "created_at",
            "updated_at",
            "is_deleted",
            "deleted_at",
        ]
        read_only_fields = ["id", "created_at", "is_deleted", "deleted_at"]

    def create(self, validated_data):
        user_ids = validated_data.pop("user_ids", [])
        notification = Notification.objects.create(**validated_data)
        notification.users.set(user_ids)
        return notification


class BulkUpdateDeleteSerializer(serializers.Serializer):
    ids = serializers.ListField(child=serializers.IntegerField(), required=True)
    is_read = serializers.BooleanField(required=False, default=True)
