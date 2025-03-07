from rest_framework import serializers
from apps.notification.models import Notification, UserNotification


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ["id", "title", "message"]
        read_only_fields = ["id"]


class UserNotificationSerializer(serializers.ModelSerializer):
    notification = NotificationSerializer(read_only=True)

    class Meta:
        model = UserNotification
        fields = "__all__"


class UserNotificationUpdateSerializer(serializers.Serializer):
    notification_ids = serializers.ListField(
        child=serializers.IntegerField(), required=False
    )
    is_read = serializers.BooleanField(required=True)
    mark_all = serializers.BooleanField(required=False, default=False)
