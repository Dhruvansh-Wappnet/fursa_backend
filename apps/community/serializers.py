from __future__ import annotations

import re
import unicodedata

import requests
from django.conf import settings
from rest_framework import serializers

from .models import ForbiddenWord
from .models import Post
from .models import PostImage
from .models import Reply
from .models import ReplyImage
from .models import Tag
from apps.opportunity.constants import LanguageChoices
from apps.opportunity.serializers import CustomUserSerializer


def normalize_arabic_text(text):
    """Normalize Arabic text by removing diacritics and standardizing characters."""
    if not text:
        return text
    # Remove Arabic diacritics (e.g., َ, ُ, ِ)
    text = "".join(
        c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c)
    )
    # Normalize Arabic characters (e.g., convert 'ى' to 'ي', 'أ/إ/آ' to 'ا')
    text = re.sub(r"[أإآ]", "ا", text)
    text = re.sub(r"ى", "ي", text)
    text = re.sub(r"ة", "ه", text)  # Optional: normalize 'ة' to 'ه'
    return text


def get_forbidden_words():
    """Retrieve forbidden words from database."""
    forbidden_words = list(
        ForbiddenWord.objects.filter(is_deleted=False).values("word_en", "word_ar")
    )
    # Normalize Arabic words for consistent matching
    for word in forbidden_words:
        if word["word_ar"]:
            word["word_ar_normalized"] = normalize_arabic_text(word["word_ar"])
    return forbidden_words


def filter_forbidden_words(text, language):
    """Filter forbidden words in the given text based on language."""
    if not text:
        return text

    forbidden_words = get_forbidden_words()
    result_text = text

    # Normalize input text for Arabic
    normalized_text = (
        normalize_arabic_text(text) if language == LanguageChoices.ARABIC else text
    )

    for word in forbidden_words:
        if language == LanguageChoices.ENGLISH and word["word_en"]:
            # English: Match whole words
            pattern = r"\b" + re.escape(word["word_en"]) + r"\b"
            result_text = re.sub(pattern, "****", result_text, flags=re.IGNORECASE)
        elif language == LanguageChoices.ARABIC and word["word_ar"]:
            # Arabic: Match normalized words
            pattern = r"\b" + re.escape(word["word_ar_normalized"]) + r"\b"
            matches = [
                (m.start(), m.end())
                for m in re.finditer(pattern, normalized_text, flags=re.IGNORECASE)
            ]
            for start, end in matches:
                result_text = result_text[:start] + "****" + result_text[end:]

    return result_text


def detect_forbidden_words(title_en, title_ar, idea_text_en, idea_text_ar):
    """Detect forbidden words in both English and Arabic titles and idea texts."""
    forbidden_words = get_forbidden_words()
    detected_words = []

    # Check forbidden words in English title and idea text
    if title_en:
        for word in forbidden_words:
            if word["word_en"] and re.search(
                r"\b" + re.escape(word["word_en"]) + r"\b", title_en, flags=re.IGNORECASE
            ):
                detected_words.append(word["word_en"])
    if idea_text_en:
        for word in forbidden_words:
            if word["word_en"] and re.search(
                r"\b" + re.escape(word["word_en"]) + r"\b", idea_text_en, flags=re.IGNORECASE
            ):
                detected_words.append(word["word_en"])

    # Check forbidden words in Arabic title and idea text
    if title_ar:
        normalized_title_ar = normalize_arabic_text(title_ar)
        for word in forbidden_words:
            if word["word_ar_normalized"] and re.search(
                r"\b" + re.escape(word["word_ar_normalized"]) + r"\b",
                normalized_title_ar,
                flags=re.IGNORECASE,
            ):
                detected_words.append(word["word_ar"])
    if idea_text_ar:
        normalized_idea_text_ar = normalize_arabic_text(idea_text_ar)
        for word in forbidden_words:
            if word["word_ar_normalized"] and re.search(
                r"\b" + re.escape(word["word_ar_normalized"]) + r"\b",
                normalized_idea_text_ar,
                flags=re.IGNORECASE,
            ):
                detected_words.append(word["word_ar"])

    return detected_words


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
    user = CustomUserSerializer(read_only=True)
    is_creator = serializers.SerializerMethodField()
    parent_is_deleted = serializers.SerializerMethodField()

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
            "is_creator",
            "is_displayed",  # Include the new field
            "parent_is_deleted",  # Include the new field
            "created_at",
            "updated_at",
            "is_deleted",
        ]
        read_only_fields = [
            "user",
            "created_at",
            "updated_at",
            "mentioned_users",
            "is_displayed",
        ]

    def get_is_creator(self, obj):
        user = self.context["request"].user
        if user.is_authenticated:
            return obj.user == user
        return False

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

    def get_parent_is_deleted(self, obj):
        if obj.parent:
            return obj.parent.is_deleted
        return None

    def validate(self, data):
        request = self.context.get("request")
        user = request.user

        if user.is_banned:
            raise serializers.ValidationError(
                {
                    "user": {
                        "en": "Your account has been suspended due to repeated non-attendance. Please contact support for assistance.",
                        "ar": "تم تعليق حسابك بسبب التغيب المتكرر. يرجى التواصل مع الدعم للحصول على المساعدة",
                    }
                }
            )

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

    def to_representation(self, instance):
        """Apply forbidden word filtering when serializing data."""
        representation = super().to_representation(instance)
        if representation.get("text_en"):
            representation["text_en"] = filter_forbidden_words(
                representation["text_en"], LanguageChoices.ENGLISH
            )
        if representation.get("text_ar"):
            representation["text_ar"] = filter_forbidden_words(
                representation["text_ar"], LanguageChoices.ARABIC
            )
        return representation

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

        existing_image_ids = self.context["request"].POST.getlist("existing_image_ids", [])

        # Delete images that are not in the existing_image_ids list
        instance.images.exclude(id__in=existing_image_ids).delete()

        if images_data is not None:
            for image in images_data:
                ReplyImage.objects.create(reply=instance, image=image)

        return instance


class TagSerializer(serializers.ModelSerializer):
    """
    Serializer for Tag model
    """

    class Meta:
        model = Tag
        fields = ["id", "name"]


class PostSerializer(serializers.ModelSerializer):
    images = serializers.ListField(
        child=serializers.ImageField(),
        write_only=True,
        required=False,
        allow_empty=True,
    )
    user = CustomUserSerializer(read_only=True)
    post_images = PostImageSerializer(many=True, read_only=True)
    replies = ReplySerializer(many=True, read_only=True)
    mentioned_users = serializers.ListField(
        child=serializers.DictField(), read_only=True, required=False
    )
    likes_count = serializers.SerializerMethodField()
    is_liked = serializers.SerializerMethodField()
    replies_count = serializers.SerializerMethodField()
    is_creator = serializers.SerializerMethodField()
    tags = TagSerializer(many=True, read_only=True)
    nickname = serializers.SerializerMethodField(read_only=True)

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
            "replies_count",
            "is_creator",
            "is_displayed",
            "tags",
            "created_at",
            "updated_at",
            "nickname",
        ]
        read_only_fields = [
            "user",
            "created_at",
            "updated_at",
            "mentioned_users",
            "is_displayed",
        ]

    def get_nickname(self, obj):
        """
        Return the volunteer's nickname if available, otherwise return None.
        """
        user = obj.user
        volunteer_profile = getattr(user, "volunteer_profile", None)
        if volunteer_profile and volunteer_profile.nickname:
            return volunteer_profile.nickname
        return None

    def get_is_creator(self, obj):
        user = self.context["request"].user
        if user.is_authenticated:
            return obj.user == user
        return False

    def get_replies_count(self, obj):
        return obj.replies.filter(is_deleted=False).count()

    def get_likes_count(self, obj):
        return obj.likes.filter(is_liked=True, is_deleted=False).count()

    def get_is_liked(self, obj):
        user = self.context["request"].user
        if user.is_authenticated:
            like = obj.likes.filter(user=user, is_deleted=False).first()
            return like.is_liked if like else False
        return None

    def validate(self, data):
        request = self.context.get("request")
        user = request.user

        if user.is_banned:
            raise serializers.ValidationError(
                {
                    "user": {
                        "en": "Your account has been suspended due to repeated non-attendance. Please contact support for assistance.",
                        "ar": "تم تعليق حسابك بسبب التغيب المتكرر. يرجى التواصل مع الدعم للحصول على المساعدة",
                    }
                }
            )

        # if not data.get("title_en") and not data.get("title_ar"):
        #     raise serializers.ValidationError(
        #         {
        #             "title": {
        #                 "en": "At least one title (English or Arabic) is required.",
        #                 "ar": "مطلوب عنوان واحد على الأقل (بالإنجليزية أو بالعربية).",
        #             }
        #         }
        #     )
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

    def to_representation(self, instance):
        """Apply forbidden word filtering when serializing data."""
        representation = super().to_representation(instance)
        if representation.get("title_en"):
            representation["title_en"] = filter_forbidden_words(
                representation["title_en"], LanguageChoices.ENGLISH
            )
        if representation.get("title_ar"):
            representation["title_ar"] = filter_forbidden_words(
                representation["title_ar"], LanguageChoices.ARABIC
            )
        if representation.get("idea_text_en"):
            representation["idea_text_en"] = filter_forbidden_words(
                representation["idea_text_en"], LanguageChoices.ENGLISH
            )
        if representation.get("idea_text_ar"):
            representation["idea_text_ar"] = filter_forbidden_words(
                representation["idea_text_ar"], LanguageChoices.ARABIC
            )
        return representation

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

        # Always check for content changes in either language
        content_updated = False
        primary_language = instance.primary_language

        # For handling tags properly, we need to check if any content field has changed
        if (
            "idea_text_en" in validated_data
            or "title_en" in validated_data
            or "idea_text_ar" in validated_data
            or "title_ar" in validated_data
        ):
            content_updated = True

        # We'll always force retranslation when content is updated to ensure tag consistency
        retranslate = (
            self.context["request"].query_params.get("retranslate", "false").lower() == "true"
            or content_updated
        )

        # If primary language content is updated, translate to other language
        if content_updated:
            # First, set up the translation data based on which fields are provided
            data_to_translate = {}

            # If we have English content, prioritize that for translation to Arabic
            if "idea_text_en" in validated_data:
                data_to_translate["idea_text_en"] = validated_data["idea_text_en"]
                # Force Arabic translation to be updated
                validated_data["idea_text_ar"] = None

            if "title_en" in validated_data:
                data_to_translate["title_en"] = validated_data["title_en"]
                # Force Arabic translation to be updated
                validated_data["title_ar"] = None

            # If we have Arabic content, prioritize that for translation to English
            if "idea_text_ar" in validated_data:
                data_to_translate["idea_text_ar"] = validated_data["idea_text_ar"]
                # Force English translation to be updated
                validated_data["idea_text_en"] = None

            if "title_ar" in validated_data:
                data_to_translate["title_ar"] = validated_data["title_ar"]
                # Force English translation to be updated
                validated_data["title_en"] = None

            # Set primary language in data for translation function
            data_to_translate["primary_language"] = primary_language

            # Translate data
            translated_data = translate_data(data_to_translate, source_lang=primary_language)

            # Update the validated_data with translations
            for key, value in translated_data.items():
                if key != "primary_language" and value is not None:
                    validated_data[key] = value
        elif retranslate:
            # If just retranslate flag is set without content changes
            validated_data = translate_data(validated_data, source_lang=primary_language)

        # Update instance attributes
        for attr, value in validated_data.items():
            setattr(instance, attr, value)

        # Save the instance to trigger the post_save signal that processes hashtags
        instance.save()

        existing_image_ids = self.context["request"].POST.getlist("existing_image_ids", [])

        # Delete images that are not in the existing_image_ids list
        instance.post_images.exclude(id__in=existing_image_ids).delete()

        if images_data is not None:
            for image in images_data:
                PostImage.objects.create(post=instance, image=image)
        return instance


class ForbiddenWordSerializer(serializers.ModelSerializer):
    class Meta:
        model = ForbiddenWord
        fields = ["id", "word_en", "word_ar", "created_at", "updated_at"]
        read_only_fields = ["created_at", "updated_at"]

    def validate(self, data):
        if not data.get("word_en") and not data.get("word_ar"):
            raise serializers.ValidationError(
                {
                    "word": {
                        "en": "At least one word (English or Arabic) is required.",
                        "ar": "مطلوب كلمة واحدة على الأقل (بالإنجليزية أو بالعربية).",
                    }
                }
            )
        return data


class TagSerializer(serializers.ModelSerializer):
    """
    Serializer for Tag model
    """

    class Meta:
        model = Tag
        fields = ["id", "name"]
