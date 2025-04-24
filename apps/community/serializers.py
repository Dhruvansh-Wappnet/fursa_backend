from __future__ import annotations

import requests
from django.conf import settings
from rest_framework import serializers

from .models import Post
from .models import PostImage
from .models import Reply
from .models import ReplyImage
from apps.opportunity.constants import LanguageChoices


def translate_data(data, source_lang=None):
    if source_lang is None:
        source_lang = data.get("primary_language", LanguageChoices.ENGLISH)

    is_post = "idea_text_en" in data or "idea_text_ar" in data
    if source_lang == LanguageChoices.ENGLISH:
        source, target = "en", "ar"
        title_source = data.get("title_en") if is_post else None
        text_source = data.get("idea_text_en" if is_post else "text_en")
    else:
        source, target = "ar", "en"
        title_source = data.get("title_ar") if is_post else None
        text_source = data.get("idea_text_ar" if is_post else "text_ar")

    translated_data = data.copy()

    def translate_text(text, source, target):
        if not text:
            return None
        try:
            response = requests.post(
                f"https://translation.googleapis.com/language/translate/v2?key={settings.GOOGLE_TRANSLATE_API_KEY}",
                headers={"Content-Type": "application/json"},
                json={"q": text, "source": source, "target": target, "format": "text"},
            )
            response.raise_for_status()
            return response.json()["data"]["translations"][0]["translatedText"]
        except Exception as e:  # noqa
            # Log error and return original text as fallback
            return text

    if source == LanguageChoices.ENGLISH:
        if is_post and title_source:
            translated_data["title_ar"] = translate_text(title_source, source, target)
        if text_source:
            translated_data["idea_text_ar" if is_post else "text_ar"] = translate_text(
                text_source, source, target
            )
    else:
        if is_post and title_source:
            translated_data["title_en"] = translate_text(title_source, source, target)
        if text_source:
            translated_data["idea_text_en" if is_post else "text_en"] = translate_text(
                text_source, source, target
            )
    return translated_data


class PostImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = PostImage
        fields = ["id", "image", "created_at"]


class ReplyImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = ReplyImage
        fields = ["id", "image", "created_at"]


class ReplySerializer(serializers.ModelSerializer):
    images = serializers.ListField(
        child=serializers.ImageField(),
        write_only=True,
        required=False,
        allow_empty=True,
    )
    reply_images = ReplyImageSerializer(many=True, read_only=True, source="images")
    child_replies = serializers.SerializerMethodField()
    mentioned_users = serializers.ListField(
        child=serializers.DictField(), read_only=True, required=False
    )
    likes_count = serializers.SerializerMethodField()
    is_liked = serializers.SerializerMethodField()

    class Meta:
        model = Reply
        fields = [
            "id",
            "text_en",
            "text_ar",
            "primary_language",
            "user",
            "post",
            "parent",
            "images",
            "reply_images",
            "child_replies",
            "mentioned_users",
            "likes_count",
            "is_liked",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["user", "created_at", "updated_at", "mentioned_users"]

    def get_child_replies(self, obj):
        active_child_replies = obj.child_replies.filter(is_deleted=False)
        return ReplySerializer(active_child_replies, many=True, context=self.context).data

    def get_likes_count(self, obj):
        return obj.likes.filter(is_liked=True, is_deleted=False).count()

    def get_is_liked(self, obj):
        user = self.context["request"].user
        if user.is_authenticated:
            like = obj.likes.filter(user=user, is_deleted=False).first()
            return like.is_liked if like else False
        return None

    def validate(self, data):
        if not data.get("text_en") and not data.get("text_ar") and not data.get("images"):
            raise serializers.ValidationError(
                {
                    "text": {
                        "en": "Either text or images must be provided.",
                        "ar": "يجب توفير النص أو الصور.",
                    }
                }
            )
        if "primary_language" not in data and not self.instance:
            raise serializers.ValidationError(
                {
                    "primary_language": {
                        "en": "This field is required.",
                        "ar": "هذه الخانة مطلوبة.",
                    }
                }
            )
        return data

    def create(self, validated_data):
        images_data = validated_data.pop("images", [])
        validated_data = translate_data(validated_data)
        validated_data["user"] = self.context["request"].user
        reply = Reply.objects.create(**validated_data)
        for image in images_data:
            ReplyImage.objects.create(reply=reply, image=image)
        return reply

    def update(self, instance, validated_data):
        images_data = validated_data.pop("images", None)
        retranslate = (
            self.context["request"].query_params.get("retranslate", "false").lower() == "true"
        )
        if retranslate:
            validated_data = translate_data(
                validated_data, source_lang=instance.primary_language
            )
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        if images_data is not None:
            instance.images.all().delete()
            for image in images_data:
                ReplyImage.objects.create(reply=instance, image=image)
        return instance


class PostSerializer(serializers.ModelSerializer):
    images = serializers.ListField(
        child=serializers.ImageField(),
        write_only=True,
        required=False,
        allow_empty=True,
    )
    post_images = PostImageSerializer(many=True, read_only=True)
    replies = ReplySerializer(many=True, read_only=True)
    mentioned_users = serializers.ListField(
        child=serializers.DictField(), read_only=True, required=False
    )
    likes_count = serializers.SerializerMethodField()
    is_liked = serializers.SerializerMethodField()

    class Meta:
        model = Post
        fields = [
            "id",
            "user",
            "title_en",
            "title_ar",
            "idea_text_en",
            "idea_text_ar",
            "primary_language",
            "images",
            "post_images",
            "proposing_idea",
            "needs_support",
            "is_funding_required",
            "replies",
            "mentioned_users",
            "likes_count",
            "is_liked",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["user", "created_at", "updated_at", "mentioned_users"]

    def get_likes_count(self, obj):
        return obj.likes.filter(is_liked=True, is_deleted=False).count()

    def get_is_liked(self, obj):
        user = self.context["request"].user
        if user.is_authenticated:
            like = obj.likes.filter(user=user, is_deleted=False).first()
            return like.is_liked if like else False
        return None

    def validate(self, data):
        if not data.get("title_en") and not data.get("title_ar"):
            raise serializers.ValidationError(
                {
                    "title": {
                        "en": "At least one title (English or Arabic) is required.",
                        "ar": "مطلوب عنوان واحد على الأقل (بالإنجليزية أو بالعربية).",
                    }
                }
            )
        if "primary_language" not in data and not self.instance:
            raise serializers.ValidationError(
                {
                    "primary_language": {
                        "en": "This field is required.",
                        "ar": "هذه الخانة مطلوبة.",
                    }
                }
            )
        return data

    def create(self, validated_data):
        images_data = validated_data.pop("images", [])
        validated_data = translate_data(validated_data)
        validated_data["user"] = self.context["request"].user
        post = Post.objects.create(**validated_data)
        for image in images_data:
            PostImage.objects.create(post=post, image=image)
        return post

    def update(self, instance, validated_data):
        images_data = validated_data.pop("images", None)
        retranslate = (
            self.context["request"].query_params.get("retranslate", "false").lower() == "true"
        )
        if retranslate:
            validated_data = translate_data(
                validated_data, source_lang=instance.primary_language
            )
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        if images_data is not None:
            instance.post_images.all().delete()
            for image in images_data:
                PostImage.objects.create(post=instance, image=image)
        return instance
