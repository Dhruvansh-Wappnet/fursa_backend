from __future__ import annotations

from django.db import IntegrityError
from rest_framework import serializers
from rest_framework.exceptions import ValidationError

from .constants import ImpressionType as it
from .models import Impression
from .models import Post
from .models import PostMedia
from .models import Reply
from apps.collaboration.serializers import UserBasicSerializer


class PostMediaSerializer(serializers.ModelSerializer):
    class Meta:
        model = PostMedia
        fields = ["id", "media_type", "file"]


class PostSerializer(serializers.ModelSerializer):
    media = PostMediaSerializer(many=True, read_only=True)
    uploaded_media = serializers.ListField(
        child=serializers.FileField(),
        write_only=True,
        required=False,
    )
    uploaded_media_types = serializers.ListField(
        child=serializers.ChoiceField(choices=PostMedia._meta.get_field("media_type").choices),
        write_only=True,
        required=False,
    )
    user = UserBasicSerializer(read_only=True, required=False)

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
            "uploaded_media",
            "uploaded_media_types",
        ]
        read_only_fields = ["user"]

    def create(self, validated_data):
        uploaded_media = validated_data.pop("uploaded_media", [])
        uploaded_media_types = validated_data.pop("uploaded_media_types", [])
        post = Post.objects.create(**validated_data)

        for file, media_type in zip(uploaded_media, uploaded_media_types):
            PostMedia.objects.create(post=post, file=file, media_type=media_type)

        return post

    def update(self, instance, validated_data):
        uploaded_media = validated_data.pop("uploaded_media", [])
        uploaded_media_types = validated_data.pop("uploaded_media_types", [])

        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()

        for file, media_type in zip(uploaded_media, uploaded_media_types):
            PostMedia.objects.create(post=instance, file=file, media_type=media_type)

        return instance


class ReplySerializer(serializers.ModelSerializer):
    reply_to = serializers.SlugRelatedField(
        slug_field="id", queryset=Reply.objects.all(), required=False
    )
    nested_replies = serializers.SerializerMethodField()
    reply_count = serializers.SerializerMethodField()
    post_reply_count = serializers.SerializerMethodField()
    media = PostMediaSerializer(many=True, required=False)
    uploaded_media = serializers.ListField(
        child=serializers.FileField(),
        write_only=True,
        required=False,
    )
    uploaded_media_types = serializers.ListField(
        child=serializers.ChoiceField(choices=PostMedia._meta.get_field("media_type").choices),
        write_only=True,
        required=False,
    )

    class Meta:
        model = Reply
        fields = [
            "id",
            "post",
            "user",
            "reply_to",
            "content",
            "created_at",
            "nested_replies",
            "reply_count",
            "post_reply_count",
            "media",
            "uploaded_media",
            "uploaded_media_types",
        ]
        read_only_fields = ["id", "created_at"]

    def get_nested_replies(self, obj):
        # Recursively retrieve all replies to this reply
        replies = Reply.objects.filter(reply_to=obj)
        return ReplySerializer(replies, many=True).data

    def get_reply_count(self, obj):
        # Count the number of replies to this reply
        return Reply.objects.filter(reply_to=obj).count()

    def get_post_reply_count(self, obj):
        # Count the number of replies to the post (not the reply-to relationship)
        return Reply.objects.filter(post=obj.post).count()

    def to_representation(self, instance):
        representation = super().to_representation(instance)

        # Remove unnecessary fields
        representation.pop("user", None)

        # Include serialized details for Post and User
        if instance.post:
            representation["post"] = PostSerializer(instance.post).data
        if instance.user:
            representation["author"] = UserBasicSerializer(instance.user).data

        # Add the 'id' of the reply_to if it exists
        if instance.reply_to:
            representation["reply_to"] = {
                "id": instance.reply_to.id,
                "content": instance.reply_to.content,
            }

        # Include media for the reply
        media = PostMedia.objects.filter(reply=instance)
        if media.exists():
            representation["media"] = PostMediaSerializer(media, many=True).data

        return representation

    def create(self, validated_data):
        uploaded_media = validated_data.pop("uploaded_media", [])
        uploaded_media_types = validated_data.pop("uploaded_media_types", [])
        reply = Reply.objects.create(**validated_data)

        # Handle uploaded media for the reply
        for file, media_type in zip(uploaded_media, uploaded_media_types):
            PostMedia.objects.create(reply=reply, file=file, media_type=media_type)

        return reply

    def update(self, instance, validated_data):
        uploaded_media = validated_data.pop("uploaded_media", [])
        uploaded_media_types = validated_data.pop("uploaded_media_types", [])

        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()

        # Handle uploaded media for the reply
        for file, media_type in zip(uploaded_media, uploaded_media_types):
            PostMedia.objects.create(reply=instance, file=file, media_type=media_type)

        return instance


class PostImpressionSerializer(serializers.ModelSerializer):
    reply = serializers.PrimaryKeyRelatedField(
        queryset=Reply.objects.all(), required=False, allow_null=True
    )

    class Meta:
        model = Impression
        fields = [
            "id",
            "post",
            "reply",
            "user",
            "impression_type",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "user", "created_at", "updated_at"]

    def create(self, validated_data):
        """
        Custom create method to handle unique constraint validation errors.
        """
        try:
            return super().create(validated_data)
        except IntegrityError as e:
            if "unique_user_impression_post_and_reply" in str(e):
                raise ValidationError(
                    {
                        "detail": (
                            "A user can only have one impression type for the same "
                            "post and reply combination."
                        )
                    }
                )
            elif "unique_user_impression_post_only" in str(e):
                raise ValidationError(
                    {
                        "detail": (
                            "A user can only have one impression type for the same post "
                            "when no reply is present."
                        )
                    }
                )
            else:
                raise ValidationError(
                    {"detail": "An error occurred while creating the impression."}
                )

    def validate(self, data):
        """
        Custom validation to ensure `post` is always present and handle optional `reply`.
        """
        post = data.get("post")
        reply = data.get("reply")

        # Ensure `post` is always present
        if not post:
            raise serializers.ValidationError({"post": "This field is required."})

        # Additional check: If `reply` is provided, ensure it belongs to the same `post`
        if reply and reply.post_id != post.id:
            raise serializers.ValidationError(
                {"reply": "This reply does not belong to the specified post."}
            )

        return data

    def to_representation(self, instance):
        representation = super().to_representation(instance)

        if instance.post:
            representation["post"] = PostSerializer(instance.post).data
        if instance.reply:
            representation["reply"] = ReplySerializer(instance.reply).data
        if instance.user:
            representation["user"] = UserBasicSerializer(instance.user).data

        # Add count of likes for the post or reply
        if instance.post:
            likes_count = Impression.objects.filter(
                post=instance.post, impression_type=it.LIKE, is_active=True
            ).count()
            representation["post_likes_count"] = likes_count
        if instance.reply:
            likes_count = Impression.objects.filter(
                post=instance.post,
                reply=instance.reply,
                impression_type=it.LIKE,
                is_active=True,
            ).count()
            representation["reply_likes_count"] = likes_count

        return representation
