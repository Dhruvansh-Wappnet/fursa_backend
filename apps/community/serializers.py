from __future__ import annotations

from rest_framework import serializers

from .models import Post
from .models import PostMedia


class PostMediaSerializer(serializers.ModelSerializer):
    class Meta:
        model = PostMedia
        fields = ["id", "media_type", "file"]


class PostSerializer(serializers.ModelSerializer):
    media = PostMediaSerializer(many=True, read_only=True)
    user = serializers.HiddenField(default=serializers.CurrentUserDefault())

    class Meta:
        model = Post
        fields = [
            "id",
            "user",
            "title",
            "description",
            "is_idea",
            "organizing_support",
            "media",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["created_at", "updated_at"]
