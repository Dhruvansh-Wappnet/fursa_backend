from __future__ import annotations

import re

from django.db import models
from django.db import transaction
from django.db.models import Q
from django.template.loader import render_to_string
from django.utils.dateparse import parse_date
from django.utils.html import strip_tags
from googletrans import Translator
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.permissions import IsAuthenticated

from .models import Like
from .models import Post
from .models import Reply
from .models import Tag
from .serializers import detect_forbidden_words
from .serializers import PostSerializer
from .serializers import ReplySerializer
from .serializers import TagSerializer
from apps.authentication.models import CustomUser as User
from apps.authentication.tasks import send_advanced_email_task
from apps.base.paginator import CustomPagination
from apps.base.response import CustomResponse
from apps.email_template.models import EmailTemplate
from apps.email_template.utils import render_email_template_string
from apps.email_template.utils import render_email_template_with_base
from apps.notification.models import Notification
from apps.notification.models import UserNotification
from apps.notification.utils import create_notification_for_users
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
        raise ValidationError(
            {
                "mention": {
                    "en": "Both English and Arabic texts cannot be empty.",
                    "ar": "لا يمكن أن تكون النصوص الإنجليزية والعربية فارغة.",
                }
            }
        )

    # Base title and message in the primary language
    if isinstance(related_obj, Post):
        title_source = "You were mentioned in a post"
        message_source = f"{creator.username} mentioned you in a post: {text_source}"
    elif isinstance(related_obj, Reply):
        title_source = "You were mentioned in a reply"
        message_source = f"{creator.username} mentioned you in a reply: {text_source}"
    else:
        raise ValidationError(
            {
                "mention": {
                    "en": "Invalid related object for mention notification.",
                    "ar": "كائن مرتبط غير صالح لإشعار الإشارة.",
                }
            }
        )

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
        UserNotification.objects.create(notification=notification, user=user)
        notified_users.append(user)

    return notified_users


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
            message_en="User suggestions retrieved successfully.",
            message_ar="تم استرجاع اقتراحات المستخدمين بنجاح.",
            status_code=200,
        )


class PostViewSet(viewsets.ModelViewSet):
    serializer_class = PostSerializer
    pagination_class = CustomPagination
    queryset = Post.objects.filter(is_deleted=False)

    def get_permissions(self):
        if self.action in ["list", "retrieve"]:
            return [AllowAny()]
        return [IsAuthenticated()]

    def get_queryset(self):
        queryset = self.queryset.filter(is_displayed=True)  # Filter by is_displayed
        queryset = queryset.prefetch_related(
            models.Prefetch(
                "replies", queryset=Reply.objects.filter(is_deleted=False, parent__isnull=True)
            )
        )

        # Basic filters from before
        title_en = self.request.query_params.get("title_en")
        title_ar = self.request.query_params.get("title_ar")
        start_date = self.request.query_params.get("start_date")
        end_date = self.request.query_params.get("end_date")

        # New filters
        user_filter = self.request.query_params.get("user")
        proposing_idea = self.request.query_params.get("proposing_idea")
        # needs_support = self.request.query_params.get("needs_support")
        is_funding_required = self.request.query_params.get("is_funding_required")
        search = self.request.query_params.get("search")
        post = self.request.query_params.get("post")

        # Get tag or tags from query parameters
        tags = self.request.query_params.getlist("tags")  # Handle array of tags from frontend
        if not tags:  # Fallback to single tag parameter if tags is not provided
            tag = self.request.query_params.get("tag")
            if tag:
                tags = [tag]

        # Apply existing filters
        if title_en:
            queryset = queryset.filter(title_en__icontains=title_en)
        if title_ar:
            queryset = queryset.filter(title_ar__icontains=title_ar)

        # Date filters
        filters = {}
        if start_date:
            parsed_start = parse_date(start_date)
            if parsed_start:
                filters["created_at__date__gte"] = parsed_start
        if end_date:
            parsed_end = parse_date(end_date)
            if parsed_end:
                filters["created_at__date__lte"] = parsed_end
        if filters:
            queryset = queryset.filter(**filters)

        # Filter by tags if provided (handles both single and multiple tags)
        if tags:
            query = Q()
            for tag in tags:
                query |= Q(tags__name__icontains=tag)
            queryset = queryset.filter(query).distinct()

        # Apply user filter across multiple fields
        if user_filter:
            queryset = queryset.filter(
                Q(user__username__icontains=user_filter)
                | Q(user__first_name__icontains=user_filter)
                | Q(user__last_name__icontains=user_filter)
                # |
                # # Also search for full name (first + last)
                # Q(user__first_name__icontains=user_filter.split()[0])
                # if " " in user_filter
                # else Q()
            )

        # Boolean filters - convert string to boolean
        if proposing_idea:
            proposing_idea_bool = proposing_idea.lower() == "true"
            queryset = queryset.filter(proposing_idea=proposing_idea_bool)

        # if needs_support:
        #     needs_support_bool = needs_support.lower() == "true"
        #     queryset = queryset.filter(needs_support=needs_support_bool)

        if is_funding_required:
            is_funding_required_bool = is_funding_required.lower() == "true"
            queryset = queryset.filter(is_funding_required=is_funding_required_bool)

        if post:
            queryset = queryset.filter(is_funding_required=False, proposing_idea=False)

        # Text search - search in title and idea text
        if search:
            queryset = queryset.filter(
                Q(title_en__icontains=search)
                | Q(title_ar__icontains=search)
                | Q(idea_text_en__icontains=search)
                | Q(idea_text_ar__icontains=search)
            )

        return queryset

    def perform_create(self, serializer):
        # Extract title and idea text from the request data
        title_en = self.request.data.get("title_en", "")
        title_ar = self.request.data.get("title_ar", "")
        idea_text_en = self.request.data.get("idea_text_en", "")
        idea_text_ar = self.request.data.get("idea_text_ar", "")

        # Detect forbidden words in both title and idea text
        detected_words = detect_forbidden_words(title_en, title_ar, idea_text_en, idea_text_ar)
        is_displayed = True  # Default to True unless forbidden words are detected
        if detected_words:
            is_displayed = False  # Set to False if forbidden words are detected
            # Notify user and admins
            user = self.request.user
            admins = User.objects.filter(is_staff=True, is_active=True)
            admin_emails = [admin.email for admin in admins]

            # Prepare notification and email content
            forbidden_words_str = ", ".join(detected_words)
            post_title = title_en or title_ar or "Untitled Post"
            notification_title_en = "Forbidden words detected in your post"
            notification_title_ar = "تم اكتشاف كلمات محظورة في منشورك"
            notification_message_en = f"The following forbidden words were detected in your post titled '{post_title}': {forbidden_words_str}. The post will not be displayed."
            notification_message_ar = f"تم اكتشاف الكلمات المحظورة التالية في منشورك بعنوان '{post_title}': {forbidden_words_str}. لن يتم عرض المنشور."

            # Create notifications
            create_notification_for_users(
                title_en=notification_title_en,
                title_ar=notification_title_ar,
                message_en=notification_message_en,
                message_ar=notification_message_ar,
                user_ids=[user.id] + [admin.id for admin in admins],
            )

            # Send emails to the user
            user_context = {
                "user": user,
                "detected_words": detected_words,
                "post_title": post_title,
            }

            try:
                template = EmailTemplate.objects.get(name="forbidden_words_user_email")
                user_subject = render_email_template_string(template.subject, user_context)
                user_html_message = render_email_template_with_base(
                    template.content, user_context
                )
                user_plain_message = strip_tags(user_html_message)
            except EmailTemplate.DoesNotExist:
                user_subject = "Forbidden Words Detected in Your Post"
                user_html_message = render_to_string(
                    "community/forbidden_words_user_email.html", user_context
                )
                user_plain_message = strip_tags(user_html_message)

            # Send the email
            send_advanced_email_task.delay(
                user_subject,
                user_plain_message,
                [user.email],
                html_message=user_html_message,
            )

            admin_context = {
                "user": user,
                "detected_words": detected_words,
                "post_title": post_title,
            }

            try:
                template = EmailTemplate.objects.get(name="forbidden_words_admin_email")
                admin_subject = render_email_template_string(template.subject, admin_context)
                admin_html_message = render_email_template_with_base(
                    template.content, admin_context
                )
                admin_plain_message = strip_tags(admin_html_message)
            except EmailTemplate.DoesNotExist:
                admin_subject = "Forbidden Words Detected in a User's Post"
                admin_html_message = render_to_string(
                    "community/forbidden_words_admin_email.html", admin_context
                )
                admin_plain_message = strip_tags(admin_html_message)

            # Send email to all admins
            send_advanced_email_task.delay(
                admin_subject,
                admin_plain_message,
                admin_emails,
                html_message=admin_html_message,
            )

        # Save the post with the appropriate `is_displayed` value
        instance = serializer.save(user=self.request.user, is_displayed=is_displayed)
        idea_text_en = self.request.data.get("idea_text_en", "")
        idea_text_ar = self.request.data.get("idea_text_ar", "")
        mentioned_users = extract_mentions(idea_text_en, idea_text_ar)
        create_notifications_for_mentions(
            idea_text_en, idea_text_ar, self.request.user, instance
        )
        return instance, mentioned_users

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        instance, mentioned_users = self.perform_create(serializer)
        response_data = serializer.data  # Already serialized
        response_data["mentioned_users"] = mentioned_users
        return CustomResponse(
            data=response_data,
            message_en="Post created successfully.",
            message_ar="تم إنشاء المنشور بنجاح.",
            status_code=201,
        )

    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        if instance.user != request.user:
            return CustomResponse(
                message_en="You do not have permission to update this post.",
                message_ar="ليس لديك إذن لتحديث هذا المنشور.",
                status_code=403,
            )

        serializer = self.get_serializer(instance, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)

        # Extract title and idea text from the request data, fallback to instance values if not provided
        title_en = request.data.get("title_en", instance.title_en or "")
        title_ar = request.data.get("title_ar", instance.title_ar or "")
        idea_text_en = request.data.get("idea_text_en", instance.idea_text_en or "")
        idea_text_ar = request.data.get("idea_text_ar", instance.idea_text_ar or "")

        # Detect forbidden words in both title and idea text
        detected_words = detect_forbidden_words(title_en, title_ar, idea_text_en, idea_text_ar)

        is_displayed = instance.is_displayed  # Preserve existing is_displayed value by default
        if detected_words:
            is_displayed = False  # Set to False if forbidden words are detected
            # Notify user and admins
            user = request.user
            admins = User.objects.filter(is_staff=True, is_active=True)
            admin_emails = [admin.email for admin in admins]

            # Prepare notification and email content
            forbidden_words_str = ", ".join(detected_words)
            post_title = title_en or title_ar or "Untitled Post"
            notification_title_en = "Forbidden words detected in your updated post"
            notification_title_ar = "تم اكتشاف كلمات محظورة في منشورك المحدث"
            notification_message_en = (
                f"The following forbidden words were detected in your updated post titled '{post_title}': "
                f"{forbidden_words_str}. The post will not be displayed."
            )
            notification_message_ar = (
                f"تم اكتشاف الكلمات المحظورة التالية في منشورك المحدث بعنوان '{post_title}': "
                f"{forbidden_words_str}. لن يتم عرض المنشور."
            )

            # Create notifications
            create_notification_for_users(
                title_en=notification_title_en,
                title_ar=notification_title_ar,
                message_en=notification_message_en,
                message_ar=notification_message_ar,
                user_ids=[user.id] + [admin.id for admin in admins],
            )

            # Send emails to the user
            user_context = {
                "user": user,
                "detected_words": detected_words,
                "post_title": post_title,
            }

            try:
                template = EmailTemplate.objects.get(name="forbidden_words_user_email")
                user_subject = render_email_template_string(template.subject, user_context)
                user_html_message = render_email_template_with_base(
                    template.content, user_context
                )
                user_plain_message = strip_tags(user_html_message)
            except EmailTemplate.DoesNotExist:
                user_subject = "Forbidden Words Detected in Your Post"
                user_html_message = render_to_string(
                    "community/forbidden_words_user_email.html", user_context
                )
                user_plain_message = strip_tags(user_html_message)

            # Send the email
            send_advanced_email_task.delay(
                user_subject,
                user_plain_message,
                [user.email],
                html_message=user_html_message,
            )

            # Send emails to admins
            admin_context = {
                "user": user,
                "detected_words": detected_words,
                "post_title": post_title,
            }

            try:
                template = EmailTemplate.objects.get(name="forbidden_words_admin_email")
                admin_subject = render_email_template_string(template.subject, admin_context)
                admin_html_message = render_email_template_with_base(
                    template.content, admin_context
                )
                admin_plain_message = strip_tags(admin_html_message)
            except EmailTemplate.DoesNotExist:
                admin_subject = "Forbidden Words Detected in a User's Post"
                admin_html_message = render_to_string(
                    "community/forbidden_words_admin_email.html", admin_context
                )
                admin_plain_message = strip_tags(admin_html_message)

            # Send email to all admins
            send_advanced_email_task.delay(
                admin_subject,
                admin_plain_message,
                admin_emails,
                html_message=admin_html_message,
            )

        # Update the post with the appropriate `is_displayed` value
        instance = serializer.save(is_displayed=is_displayed)

        # Handle mentions
        mentioned_users = extract_mentions(idea_text_en, idea_text_ar)
        create_notifications_for_mentions(idea_text_en, idea_text_ar, request.user, instance)

        response_data = serializer.data
        response_data["mentioned_users"] = mentioned_users
        return CustomResponse(
            data=response_data,
            message_en="Post updated successfully.",
            message_ar="تم تحديث المنشور بنجاح.",
            status_code=200,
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
            data=response_data,
            message_en="Posts retrieved successfully.",
            message_ar="تم استرجاع المنشورات بنجاح.",
            status_code=200,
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
            data=response_data,
            message_en="Post retrieved successfully.",
            message_ar="تم استرجاع المنشور بنجاح.",
            status_code=200,
        )

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        if instance.user != request.user:
            return CustomResponse(
                message_en="You do not have permission to delete this post.",
                message_ar="ليس لديك إذن لحذف هذا المنشور.",
                status_code=403,
            )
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
            message_en="Post deleted successfully.",
            message_ar="تم حذف المنشور بنجاح.",
            status_code=204,
        )

    @action(detail=True, methods=["post"], url_path="contact-creator")
    def contact_creator(self, request, pk=None):
        """
        Send a message to the post creator via email.
        """
        try:
            post = self.get_object()
            message = request.data.get("message")

            if not message:
                raise ValidationError(
                    {"message": {"en": "Message is required.", "ar": "الرسالة مطلوبة."}}
                )

            # Prepare email context
            context = {
                "post": post,
                "sender": request.user,
                "message": message,
            }

            # Try to load the dynamic email template
            try:
                template = EmailTemplate.objects.get(name="contact_post_creator_email")
                subject = render_email_template_string(template.subject, context)
                html_message = render_email_template_with_base(template.content, context)
                plain_message = strip_tags(html_message)
            except EmailTemplate.DoesNotExist:
                # Fallback to static template
                subject = f"Message regarding your post: {post.title_en or post.title_ar}"
                html_message = render_to_string(
                    "community/contact_post_creator_email.html", context
                )
                plain_message = strip_tags(html_message)

            # Send email using advanced Celery task
            send_advanced_email_task.delay(
                subject=subject,
                plain_message=plain_message,
                recipient_list=[post.user.email],
                reply_to=[request.user.email],  # Reply-To header
                html_message=html_message,
            )

            # Create notification for the post creator
            create_notification_for_users(
                title_en=f"New message regarding your post '{post.title_en}'",
                title_ar=f"رسالة جديدة بخصوص منشورك '{post.title_ar}'",
                message_en=f'{request.user.get_full_name()} has sent you a message regarding your post: "{message}"',
                message_ar=f'أرسل لك {request.user.get_full_name()} رسالة بخصوص منشورك: "{message}"',
                user_ids=[post.user.id],
            )

            return CustomResponse(
                data=None,
                message_en="Message sent successfully.",
                message_ar="تم إرسال الرسالة بنجاح.",
                status_code=200,
            )

        except ValidationError as e:
            return CustomResponse(
                data=None,
                message_en="Validation error occurred.",
                message_ar="حدث خطأ في التحقق.",
                status_code=400,
                errors=e.detail,
            )
        except Exception as e:
            return CustomResponse(
                data=None,
                message_en="An unexpected error occurred.",
                message_ar="حدث خطأ غير متوقع.",
                status_code=500,
                errors={"error": {"en": str(e), "ar": str(e)}},
            )

    @action(detail=False, methods=["get"])
    def by_tag(self, request):
        tag_name = request.query_params.get("tag")
        if not tag_name:
            return CustomResponse(
                message_en="Tag parameter is required",
                message_ar="مطلوب معلمة العلامة",
                status_code=400,
            )

        # Get the posts with the specified tag
        posts = self.get_queryset().filter(tags__name=tag_name)

        # Check if any posts were found with this tag
        if not posts.exists():
            return CustomResponse(
                data=[],
                message_en=f"No posts found with tag '{tag_name}'",
                message_ar=f"لم يتم العثور على منشورات بالعلامة '{tag_name}'",
                status_code=200,
            )

        # Paginate and serialize the posts
        page = self.paginate_queryset(posts)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = self.get_serializer(posts, many=True)
        return CustomResponse(
            data=serializer.data,
            message_en=f"Posts with tag '{tag_name}' retrieved successfully",
            message_ar=f"تم استرجاع المنشورات مع العلامة '{tag_name}' بنجاح",
            status_code=200,
        )

    @action(detail=False, methods=["get"])
    def all_tags(self, request):
        # Get all tags used in posts
        tags = Tag.objects.filter(posts__isnull=False).distinct()
        serializer = TagSerializer(tags, many=True)

        return CustomResponse(
            data=serializer.data,
            message_en="All tags retrieved successfully",
            message_ar="تم استرجاع جميع العلامات بنجاح",
            status_code=200,
        )


class ReplyViewSet(viewsets.ModelViewSet):
    serializer_class = ReplySerializer
    pagination_class = CustomPagination
    queryset = Reply.objects.filter(parent__isnull=True)

    def get_permissions(self):
        if self.action in ["list", "retrieve"]:
            return [AllowAny()]
        return [IsAuthenticated()]

    def get_queryset(self):
        queryset = self.queryset.filter(is_displayed=True)  # Filter by is_displayed
        post_id = self.request.query_params.get("post_id")
        if post_id:
            queryset = queryset.filter(post_id=post_id)

        # Prefetch child replies, including those with deleted parents
        queryset = queryset.prefetch_related(
            models.Prefetch("child_replies", queryset=Reply.objects.filter(is_deleted=False))
        )
        return queryset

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

        # Detect forbidden words in reply text
        detected_words = detect_forbidden_words(None, None, text_en, text_ar)
        is_displayed = True  # Default to True

        if detected_words:
            is_displayed = False  # Set to False if forbidden words are detected
            # Notify user and admins
            user = self.request.user
            admins = User.objects.filter(is_staff=True, is_active=True)
            admin_emails = [admin.email for admin in admins]

            # Prepare notification and email content
            forbidden_words_str = ", ".join(detected_words)
            reply_text = text_en or text_ar or "Untitled Reply"
            notification_title_en = "Forbidden words detected in your reply"
            notification_title_ar = "تم اكتشاف كلمات محظورة في ردك"
            notification_message_en = f"The following forbidden words were detected in your reply: {forbidden_words_str}. The reply will not be displayed."
            notification_message_ar = f"تم اكتشاف الكلمات المحظورة التالية في ردك: {forbidden_words_str}. لن يتم عرض الرد."

            # Create notifications
            create_notification_for_users(
                title_en=notification_title_en,
                title_ar=notification_title_ar,
                message_en=notification_message_en,
                message_ar=notification_message_ar,
                user_ids=[user.id] + [admin.id for admin in admins],
            )

            # Prepare context for both emails
            context = {
                "user": user,
                "detected_words": detected_words,
                "reply_text": reply_text,
            }

            # --- Send email to the user ---
            try:
                user_template = EmailTemplate.objects.get(
                    name="forbidden_words_reply_user_email"
                )
                user_subject = render_email_template_string(user_template.subject, context)
                user_html_message = render_email_template_with_base(
                    user_template.content, context
                )
                user_plain_message = strip_tags(user_html_message)
            except EmailTemplate.DoesNotExist:
                user_subject = "Forbidden Words Detected in Your Reply"
                user_html_message = render_to_string(
                    "community/forbidden_words_reply_user_email.html", context
                )
                user_plain_message = strip_tags(user_html_message)

            send_advanced_email_task.delay(
                user_subject,
                user_plain_message,
                [user.email],
                html_message=user_html_message,
            )

            # --- Send email to the admins ---
            try:
                admin_template = EmailTemplate.objects.get(
                    name="forbidden_words_reply_admin_email"
                )
                admin_subject = render_email_template_string(admin_template.subject, context)
                admin_html_message = render_email_template_with_base(
                    admin_template.content, context
                )
                admin_plain_message = strip_tags(admin_html_message)
            except EmailTemplate.DoesNotExist:
                admin_subject = "Forbidden Words Detected in a User's Reply"
                admin_html_message = render_to_string(
                    "community/forbidden_words_reply_admin_email.html", context
                )
                admin_plain_message = strip_tags(admin_html_message)

            send_advanced_email_task.delay(
                admin_subject,
                admin_plain_message,
                admin_emails,
                html_message=admin_html_message,
            )

        # Save the reply with the appropriate `is_displayed` value
        if parent_id:
            try:
                parent_reply = Reply.objects.get(id=parent_id, is_deleted=False)
                if parent_reply.post_id != int(post_id):
                    raise ValidationError(
                        {
                            "reply": {
                                "en": "Nested reply must belong to the same post as its parent.",
                                "ar": "يجب أن ينتمي الرد المتداخل إلى نفس المنشور مثل الأصل.",
                            }
                        }
                    )
            except Reply.DoesNotExist:
                raise NotFound(
                    {
                        "reply": {
                            "en": "Parent reply not found or has been deleted.",
                            "ar": "الرد الأصلي غير موجود أو تم حذفه.",
                        }
                    }
                )

        instance = serializer.save(user=self.request.user, is_displayed=is_displayed)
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
                message_en="Either text or images must be provided.",
                message_ar="يجب توفير النص أو الصور.",
                status_code=400,
            )
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        instance, mentioned_users = self.perform_create(serializer)
        response_data = serializer.data  # This is already serialized
        response_data["mentioned_users"] = mentioned_users
        return CustomResponse(
            data=response_data,
            message_en="Reply created successfully.",
            message_ar="تم إنشاء الرد بنجاح.",
            status_code=201,
        )

    def list(self, request, *args, **kwargs):
        queryset = self.get_queryset()
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            response_data = serializer.data
            for reply_data, reply in zip(response_data, page):
                self.add_all_nested_replies(reply_data, reply)
            return self.get_paginated_response(response_data)
        serializer = self.get_serializer(queryset, many=True)
        response_data = serializer.data
        for reply_data, reply in zip(response_data, queryset):
            self.add_all_nested_replies(reply_data, reply)
        return CustomResponse(
            data=response_data,
            message_en="Replies retrieved successfully.",
            message_ar="تم استرجاع الردود بنجاح.",
            status_code=200,
        )

    def add_all_nested_replies(self, reply_data, reply):
        """
        Recursively add all nested replies, even if the parent is deleted.
        """
        child_replies = Reply.objects.filter(parent=reply)  # Include all child replies
        reply_data["child_replies"] = ReplySerializer(
            child_replies, many=True, context={"request": self.request}  # Pass request context
        ).data
        for child_data, child_reply in zip(reply_data["child_replies"], child_replies):
            self.add_all_nested_replies(child_data, child_reply)

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        response_data = serializer.data
        add_mentioned_users_to_replies(response_data, instance)
        paginated_data = self.paginate_queryset([instance])
        if paginated_data is not None:
            serializer = self.get_serializer(paginated_data, many=True)
            paginated_response = serializer.data[0]
            self.add_all_nested_replies(paginated_response, instance)
            return self.get_paginated_response([paginated_response])
        return CustomResponse(
            data=response_data,
            message_en="Reply retrieved successfully.",
            message_ar="تم استرجاع الرد بنجاح.",
            status_code=200,
        )

    def update(self, request, *args, **kwargs):
        if (
            "text_en" not in request.data
            and "text_ar" not in request.data
            and "images" not in request.data
        ):
            return CustomResponse(
                message_en="Either text or images must be provided for update.",
                message_ar="يجب توفير النص أو الصور للتحديث.",
                status_code=400,
            )
        instance = self.get_object()
        if instance.user != request.user:
            return CustomResponse(
                message_en="You do not have permission to update this reply.",
                message_ar="ليس لديك إذن لتحديث هذا الرد.",
                status_code=403,
            )

        serializer = self.get_serializer(instance, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)

        # Extract text fields from the request data, fallback to instance values if not provided
        text_en = request.data.get("text_en", instance.text_en or "")
        text_ar = request.data.get("text_ar", instance.text_ar or "")

        # Detect forbidden words in reply text
        detected_words = detect_forbidden_words(None, None, text_en, text_ar)
        is_displayed = instance.is_displayed  # Preserve existing is_displayed value by default

        if detected_words:
            is_displayed = False  # Set to False if forbidden words are detected
            # Notify user and admins
            user = request.user
            admins = User.objects.filter(is_staff=True, is_active=True)
            admin_emails = [admin.email for admin in admins]

            # Prepare notification and email content
            forbidden_words_str = ", ".join(detected_words)
            reply_text = text_en or text_ar or "Untitled Reply"
            notification_title_en = "Forbidden words detected in your updated reply"
            notification_title_ar = "تم اكتشاف كلمات محظورة في ردك المحدث"
            notification_message_en = (
                f"The following forbidden words were detected in your updated reply: "
                f"{forbidden_words_str}. The reply will not be displayed."
            )
            notification_message_ar = (
                f"تم اكتشاف الكلمات المحظورة التالية في ردك المحدث: "
                f"{forbidden_words_str}. لن يتم عرض الرد."
            )

            # Create notifications
            create_notification_for_users(
                title_en=notification_title_en,
                title_ar=notification_title_ar,
                message_en=notification_message_en,
                message_ar=notification_message_ar,
                user_ids=[user.id] + [admin.id for admin in admins],
            )

            # Prepare context for both emails
            context = {
                "user": user,
                "detected_words": detected_words,
                "reply_text": reply_text,
            }

            # --- Send email to the user ---
            try:
                user_template = EmailTemplate.objects.get(
                    name="forbidden_words_reply_user_email"
                )
                user_subject = render_email_template_string(user_template.subject, context)
                user_html_message = render_email_template_with_base(
                    user_template.content, context
                )
                user_plain_message = strip_tags(user_html_message)
            except EmailTemplate.DoesNotExist:
                user_subject = "Forbidden Words Detected in Your Reply"
                user_html_message = render_to_string(
                    "community/forbidden_words_reply_user_email.html", context
                )
                user_plain_message = strip_tags(user_html_message)

            send_advanced_email_task.delay(
                user_subject,
                user_plain_message,
                [user.email],
                html_message=user_html_message,
            )

            # --- Send email to the admins ---
            try:
                admin_template = EmailTemplate.objects.get(
                    name="forbidden_words_reply_admin_email"
                )
                admin_subject = render_email_template_string(admin_template.subject, context)
                admin_html_message = render_email_template_with_base(
                    admin_template.content, context
                )
                admin_plain_message = strip_tags(admin_html_message)
            except EmailTemplate.DoesNotExist:
                admin_subject = "Forbidden Words Detected in a User's Reply"
                admin_html_message = render_to_string(
                    "community/forbidden_words_reply_admin_email.html", context
                )
                admin_plain_message = strip_tags(admin_html_message)

            send_advanced_email_task.delay(
                admin_subject,
                admin_plain_message,
                admin_emails,
                html_message=admin_html_message,
            )

        # Update the reply with the appropriate is_displayed value
        instance = serializer.save(is_displayed=is_displayed)

        # Handle mentions
        mentioned_users = extract_mentions(text_en, text_ar)
        create_notifications_for_mentions(text_en, text_ar, request.user, instance)

        response_data = serializer.data
        response_data["mentioned_users"] = mentioned_users
        for child_data in response_data["child_replies"]:
            child_reply = Reply.objects.get(id=child_data["id"])
            add_mentioned_users_to_replies(child_data, child_reply)
        return CustomResponse(
            data=response_data,
            message_en="Reply updated successfully.",
            message_ar="تم تحديث الرد بنجاح.",
            status_code=200,
        )

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        if instance.user != request.user:
            return CustomResponse(
                message_en="You do not have permission to delete this reply.",
                message_ar="ليس لديك إذن لحذف هذا الرد.",
                status_code=403,
            )
        # Mark the reply as deleted without affecting child replies
        instance.is_deleted = True
        instance.save()
        return CustomResponse(
            message_en="Reply deleted successfully.",
            message_ar="تم حذف الرد بنجاح.",
            status_code=204,
        )


class LikeViewSet(viewsets.ViewSet):
    @action(detail=False, methods=["post"], url_path="toggle")
    def toggle_like(self, request):
        # Ensure user is authenticated
        if not request.user.is_authenticated:
            return CustomResponse(
                message_en="Authentication required to like/dislike.",
                message_ar="المصادقة مطلوبة للإعجاب/عدم الإعجاب.",
                status_code=401,
            )

        post_id = request.data.get("post_id")
        reply_id = request.data.get("reply_id")
        user = request.user

        # Validation: Ensure exactly one of post_id or reply_id is provided
        if not post_id and not reply_id:
            return CustomResponse(
                message_en="Either post_id or reply_id must be provided.",
                message_ar="يجب توفير إما post_id أو reply_id.",
                status_code=400,
            )
        if post_id and reply_id:
            return CustomResponse(
                message_en="Only one of post_id or reply_id should be provided.",
                message_ar="يجب توفير واحد فقط من post_id أو reply_id.",
                status_code=400,
            )

        # Determine target object (Post or Reply)
        if post_id:
            try:
                target = Post.objects.get(id=post_id, is_deleted=False)
                like_kwargs = {"post": target, "reply": None}
                target_type = "post"
            except Post.DoesNotExist:
                return CustomResponse(
                    message_en="Post not found or has been deleted.",
                    message_ar="المنشور غير موجود أو تم حذفه.",
                    status_code=404,
                )
        else:
            try:
                target = Reply.objects.get(id=reply_id, is_deleted=False)
                like_kwargs = {"reply": target, "post": None}
                target_type = "reply"
            except Reply.DoesNotExist:
                return CustomResponse(
                    message_en="Reply not found or has been deleted.",
                    message_ar="الرد غير موجود أو تم حذفه.",
                    status_code=404,
                )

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
            message_en=f"{target_type.capitalize()} {action} successfully.",
            message_ar=f"تم {action} {target_type} بنجاح.",
            status_code=200,
        )
