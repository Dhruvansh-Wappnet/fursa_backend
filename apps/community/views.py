from __future__ import annotations

import re

from django.db import models
from django.db import transaction
from django.db.models import Q
from django.utils.dateparse import parse_date
from googletrans import Translator
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound
from rest_framework.exceptions import ValidationError

from .models import Like
from .models import Post
from .models import Reply
from .serializers import PostSerializer
from .serializers import ReplySerializer
from apps.authentication.models import CustomUser as User
from apps.base.paginator import CustomPagination
from apps.base.response import CustomResponse
from apps.notification.models import Notification
from apps.notification.models import UserNotification
from apps.opportunity.constants import LanguageChoices

translator = Translator()


def extract_mentions(text_en, text_ar):
    text = text_en or text_ar or ""
    if not text:
        return []
    mentions = re.findall(r"@([a-zA-Z0-9_]+)", text)
    users = User.objects.filter(username__in=mentions).values("id", "username")
    return [{"id": user["id"], "username": user["username"]} for user in users]


def add_mentioned_users_to_replies(reply_data, reply_obj):
    reply_data["mentioned_users"] = extract_mentions(reply_obj.text_en, reply_obj.text_ar)
    for child_data in reply_data["child_replies"]:
        child_reply = Reply.objects.get(id=child_data["id"])
        add_mentioned_users_to_replies(child_data, child_reply)


def create_notifications_for_mentions(text_en, text_ar, creator, related_obj=None):
    mentioned_users = extract_mentions(text_en, text_ar)
    if not mentioned_users:
        return

    # Determine primary language based on which text is provided
    if text_en and not text_ar:
        primary_language = LanguageChoices.ENGLISH
        text_source = text_en
        target_lang = "ar"
    elif text_ar and not text_en:
        primary_language = LanguageChoices.ARABIC
        text_source = text_ar
        target_lang = "en"
    else:
        # If both are provided, default to English as primary (adjust as needed)
        primary_language = LanguageChoices.ENGLISH
        text_source = text_en or text_ar
        target_lang = "ar" if primary_language == LanguageChoices.ENGLISH else "en"

    # Base title and message in the primary language
    if isinstance(related_obj, Post):
        title_source = f"You were mentioned in a post by {creator.username}"
        message_source = (
            f"{creator.username} mentioned you in their post: '{text_source[:50]}...'"
        )
    elif isinstance(related_obj, Reply):
        title_source = f"You were mentioned in a reply by {creator.username}"
        message_source = (
            f"{creator.username} mentioned you in a reply: '{text_source[:50]}...'"
        )
    else:
        title_source = f"You were mentioned by {creator.username}"
        message_source = f"{creator.username} mentioned you: '{text_source[:50]}...'"

    # Translate to the target language
    title_target = translator.translate(
        title_source, src=primary_language, dest=target_lang
    ).text
    message_target = translator.translate(
        message_source, src=primary_language, dest=target_lang
    ).text

    # Set fields based on primary language
    if primary_language == LanguageChoices.ENGLISH:
        title_en, title_ar = title_source, title_target
        message_en, message_ar = message_source, message_target
    else:
        title_en, title_ar = title_target, title_source
        message_en, message_ar = message_target, message_source

    # Create the notification with dual-language fields
    notification = Notification.objects.create(
        title_en=title_en,
        title_ar=title_ar,
        message_en=message_en,
        message_ar=message_ar,
    )

    notified_users = []
    for user_data in mentioned_users:
        user = User.objects.get(id=user_data["id"])
        if user != creator:  # Avoid notifying the creator
            UserNotification.objects.create(user=user, notification=notification)
            notified_users.append({"id": user_data["id"], "username": user_data["username"]})

    return notified_users  # Optional: return for use in viewsets


class MentionSuggestionsViewSet(viewsets.ViewSet):
    pagination_class = CustomPagination

    def list(self, request):
        query = request.query_params.get("q", "")
        if query.startswith("@"):
            query = query[1:]

        if query:
            users = User.objects.filter(username__istartswith=query).values("id", "username")
        else:
            users = User.objects.all().values("id", "username")

        suggestions = [{"id": user["id"], "username": user["username"]} for user in users]
        paginated_suggestions = self.paginate_queryset(suggestions)
        if paginated_suggestions is not None:
            return self.get_paginated_response(paginated_suggestions)
        return CustomResponse(
            data=suggestions,
            message="User suggestions retrieved successfully",
            status_code=200,
        )


class PostViewSet(viewsets.ModelViewSet):
    serializer_class = PostSerializer
    pagination_class = CustomPagination
    queryset = Post.objects.filter(is_deleted=False)

    def get_queryset(self):
        queryset = self.queryset.prefetch_related(
            models.Prefetch(
                "replies", queryset=Reply.objects.filter(is_deleted=False, parent__isnull=True)
            )
        )
        title_en = self.request.query_params.get("title_en")
        title_ar = self.request.query_params.get("title_ar")
        start_date = self.request.query_params.get("start_date")
        end_date = self.request.query_params.get("end_date")
        if title_en:
            queryset = queryset.filter(title_en__icontains=title_en)
        if title_ar:
            queryset = queryset.filter(title_ar__icontains=title_ar)
        if start_date:
            start_date = parse_date(start_date)
            if start_date:
                queryset = queryset.filter(created_at__date__gte=start_date)
        if end_date:
            end_date = parse_date(end_date)
            if end_date:
                queryset = queryset.filter(created_at__date__lte=end_date)
        return queryset

    def perform_create(self, serializer):
        text_en = self.request.data.get("idea_text_en", "")
        text_ar = self.request.data.get("idea_text_ar", "")
        instance = serializer.save(user=self.request.user)
        mentioned_users = extract_mentions(text_en, text_ar)
        create_notifications_for_mentions(text_en, text_ar, self.request.user, instance)
        return instance, mentioned_users

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        instance, mentioned_users = self.perform_create(serializer)
        response_data = serializer.data  # Already serialized
        response_data["mentioned_users"] = mentioned_users
        return CustomResponse(
            data=response_data, message="Post created successfully", status_code=201
        )

    def list(self, request, *args, **kwargs):
        queryset = self.get_queryset()
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            response_data = serializer.data
            for post_data, post in zip(response_data, page):
                post_data["mentioned_users"] = extract_mentions(
                    post.idea_text_en, post.idea_text_ar
                )
                for reply_data in post_data["replies"]:
                    reply = Reply.objects.get(id=reply_data["id"])
                    add_mentioned_users_to_replies(reply_data, reply)
            return self.get_paginated_response(response_data)
        serializer = self.get_serializer(queryset, many=True)
        response_data = serializer.data
        for post_data, post in zip(response_data, queryset):
            post_data["mentioned_users"] = extract_mentions(
                post.idea_text_en, post.idea_text_ar
            )
            for reply_data in post_data["replies"]:
                reply = Reply.objects.get(id=reply_data["id"])
                add_mentioned_users_to_replies(reply_data, reply)
        return CustomResponse(
            data=response_data, message="Posts retrieved successfully", status_code=200
        )

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        response_data = serializer.data
        response_data["mentioned_users"] = extract_mentions(
            instance.idea_text_en, instance.idea_text_ar
        )
        for reply_data in response_data["replies"]:
            reply = Reply.objects.get(id=reply_data["id"])
            add_mentioned_users_to_replies(reply_data, reply)
        paginated_data = self.paginate_queryset([instance])
        if paginated_data is not None:
            serializer = self.get_serializer(paginated_data, many=True)
            paginated_response = serializer.data[0]
            paginated_response["mentioned_users"] = response_data["mentioned_users"]
            for reply_data in paginated_response["replies"]:
                reply = Reply.objects.get(id=reply_data["id"])
                add_mentioned_users_to_replies(reply_data, reply)
            return self.get_paginated_response([paginated_response])
        return CustomResponse(
            data=response_data, message="Post retrieved successfully", status_code=200
        )

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        instance.is_deleted = True
        instance.save()

        def soft_delete_replies(reply_queryset):
            for reply in reply_queryset:
                reply.is_deleted = True
                reply.save()
                child_replies = Reply.objects.filter(parent=reply, is_deleted=False)
                soft_delete_replies(child_replies)

        top_level_replies = Reply.objects.filter(
            post=instance, parent__isnull=True, is_deleted=False
        )
        soft_delete_replies(top_level_replies)
        return CustomResponse(
            message="Post and all its replies deleted successfully", status_code=204
        )


class ReplyViewSet(viewsets.ModelViewSet):
    serializer_class = ReplySerializer
    pagination_class = CustomPagination
    queryset = Reply.objects.filter(parent__isnull=True, is_deleted=False)

    def get_queryset(self):
        queryset = self.queryset
        post_id = self.request.query_params.get("post_id")
        if post_id:
            queryset = queryset.filter(post_id=post_id)
        return queryset.prefetch_related(
            models.Prefetch("child_replies", queryset=Reply.objects.filter(is_deleted=False))
        )

    def get_object(self):
        pk = self.kwargs.get("pk")
        if pk is not None:
            try:
                return Reply.objects.get(pk=pk, is_deleted=False)
            except Reply.DoesNotExist:
                raise NotFound("Reply not found or has been deleted")
        return super().get_object()

    def perform_create(self, serializer):
        text_en = self.request.data.get("text_en", "")
        text_ar = self.request.data.get("text_ar", "")
        post_id = self.request.data.get("post")
        parent_id = self.request.data.get("parent")

        if parent_id:
            try:
                parent_reply = Reply.objects.get(id=parent_id, is_deleted=False)
                if parent_reply.post_id != int(post_id):
                    raise ValidationError(
                        "Nested reply must belong to the same post as its parent."
                    )
            except Reply.DoesNotExist:
                raise NotFound("Parent reply not found or has been deleted")

        instance = serializer.save(user=self.request.user)
        mentioned_users = extract_mentions(text_en, text_ar)
        create_notifications_for_mentions(text_en, text_ar, self.request.user, instance)
        return instance, mentioned_users

    def create(self, request, *args, **kwargs):
        if not (
            request.data.get("text_en")
            or request.data.get("text_ar")
            or request.data.get("images")
        ):
            return CustomResponse(
                message="Either text or images must be provided",
                status_code=400,
            )
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        instance, mentioned_users = self.perform_create(serializer)
        response_data = serializer.data  # This is already serialized
        response_data["mentioned_users"] = mentioned_users
        return CustomResponse(
            data=response_data, message="Reply created successfully", status_code=201
        )

    def list(self, request, *args, **kwargs):
        queryset = self.get_queryset()
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            response_data = serializer.data
            for reply_data, reply in zip(response_data, page):
                add_mentioned_users_to_replies(reply_data, reply)
            return self.get_paginated_response(response_data)
        serializer = self.get_serializer(queryset, many=True)
        response_data = serializer.data
        for reply_data, reply in zip(response_data, queryset):
            add_mentioned_users_to_replies(reply_data, reply)
        return CustomResponse(
            data=response_data, message="Replies retrieved successfully", status_code=200
        )

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        response_data = serializer.data
        add_mentioned_users_to_replies(response_data, instance)
        paginated_data = self.paginate_queryset([instance])
        if paginated_data is not None:
            serializer = self.get_serializer(paginated_data, many=True)
            paginated_response = serializer.data[0]
            add_mentioned_users_to_replies(paginated_response, instance)
            return self.get_paginated_response([paginated_response])
        return CustomResponse(
            data=response_data, message="Reply retrieved successfully", status_code=200
        )

    def update(self, request, *args, **kwargs):
        if (
            "text_en" not in request.data
            and "text_ar" not in request.data
            and "images" not in request.data
        ):
            return CustomResponse(
                message="Either text or images must be provided for update",
                status_code=400,
            )
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        response_data = serializer.data
        text_en = request.data.get("text_en", instance.text_en)
        text_ar = request.data.get("text_ar", instance.text_ar)
        response_data["mentioned_users"] = extract_mentions(text_en, text_ar)
        for child_data in response_data["child_replies"]:
            child_reply = Reply.objects.get(id=child_data["id"])
            add_mentioned_users_to_replies(child_data, child_reply)
        return CustomResponse(data=response_data, message="Reply updated successfully")

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        instance.is_deleted = True
        instance.save()

        def soft_delete_child_replies(reply):
            child_replies = Reply.objects.filter(parent=reply, is_deleted=False)
            for child in child_replies:
                child.is_deleted = True
                child.save()
                soft_delete_child_replies(child)

        soft_delete_child_replies(instance)
        return CustomResponse(
            message="Reply and its child replies deleted successfully", status_code=204
        )


class LikeViewSet(viewsets.ViewSet):
    @action(detail=False, methods=["post"], url_path="toggle")
    def toggle_like(self, request):
        # Ensure user is authenticated
        if not request.user.is_authenticated:
            return CustomResponse(
                message="Authentication required to like/dislike",
                status_code=401,
            )

        post_id = request.data.get("post_id")
        reply_id = request.data.get("reply_id")
        user = request.user

        # Validation: Ensure exactly one of post_id or reply_id is provided
        if not post_id and not reply_id:
            return CustomResponse(
                message="Either post_id or reply_id must be provided",
                status_code=400,
            )
        if post_id and reply_id:
            return CustomResponse(
                message="Only one of post_id or reply_id should be provided",
                status_code=400,
            )

        # Determine target object (Post or Reply)
        if post_id:
            try:
                target = Post.objects.get(id=post_id, is_deleted=False)
                like_kwargs = {"post": target, "reply": None}
                target_type = "post"
            except Post.DoesNotExist:
                raise NotFound("Post not found or has been deleted")
        else:
            try:
                target = Reply.objects.get(id=reply_id, is_deleted=False)
                like_kwargs = {"reply": target, "post": None}
                target_type = "reply"
            except Reply.DoesNotExist:
                raise NotFound("Reply not found or has been deleted")

        # Perform like toggle in a transaction for atomicity
        with transaction.atomic():
            # Check for an existing like (active or soft-deleted)
            existing_like = Like.objects.filter(
                user=user,
                post=like_kwargs.get("post"),
                reply=like_kwargs.get("reply"),
            ).first()

            if existing_like:
                # If soft-deleted, restore and toggle
                if existing_like.is_deleted:
                    existing_like.is_deleted = False
                    existing_like.is_liked = True  # Treat as a new like
                    existing_like.save()
                    action = "liked"
                else:
                    # Toggle existing like
                    existing_like.is_liked = not existing_like.is_liked
                    existing_like.save()
                    action = "liked" if existing_like.is_liked else "disliked"
            else:
                # Create a new like
                existing_like = Like.objects.create(
                    user=user,
                    post=like_kwargs.get("post"),
                    reply=like_kwargs.get("reply"),
                    is_liked=True,
                )
                action = "liked"

            # Calculate likes count (only active likes)
            likes_count = Like.objects.filter(
                Q(post=target) if target_type == "post" else Q(reply=target),
                is_liked=True,
                is_deleted=False,
            ).count()

            # Current user's like status
            is_liked = existing_like.is_liked

        return CustomResponse(
            data={"likes_count": likes_count, "is_liked": is_liked},
            message=f"{target_type.capitalize()} {action} successfully",
            status_code=200,
        )
