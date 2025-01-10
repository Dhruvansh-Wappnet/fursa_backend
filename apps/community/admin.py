from __future__ import annotations

from django.contrib import admin
from django.utils.html import format_html

from .models import Impression
from .models import Post
from .models import PostMedia
from .models import Reply


class PostMediaInline(admin.StackedInline):
    """
    Inline display for Post Media attachments.
    """

    model = PostMedia
    extra = 1
    fields = ("media_type", "file", "media_preview", "created_at")
    readonly_fields = ("media_preview", "created_at")
    verbose_name = "Attachment"
    verbose_name_plural = "Attachments"

    def media_preview(self, obj):
        if obj.file and obj.media_type == "image":
            return format_html(f'<img src="{obj.file.url}" width="100" height="100" />')
        return "No Preview Available"

    media_preview.short_description = "Media Preview"


class ReplyInline(admin.StackedInline):
    """
    Inline display for Replies to a Post.
    """

    model = Reply
    extra = 1
    fields = ("user", "content", "reply_to", "created_at")
    readonly_fields = ("created_at",)
    verbose_name = "Reply"
    verbose_name_plural = "Replies"


class ImpressionInline(admin.StackedInline):
    """
    Inline display for Impressions on Posts.
    """

    model = Impression
    extra = 0
    fields = ("user", "impression_type", "is_active", "created_at")
    readonly_fields = ("created_at",)
    verbose_name = "Impression"
    verbose_name_plural = "Impressions"


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    """
    Admin configuration for managing Posts.
    """

    list_display = (
        "title",
        "user_display",
        "is_idea",
        "organizing_support",
        "created_at",
    )
    list_filter = ("is_idea", "organizing_support", "created_at", "updated_at")
    search_fields = ("title", "description", "user__email")
    readonly_fields = ("created_at", "updated_at")
    inlines = [ReplyInline, PostMediaInline, ImpressionInline]

    def user_display(self, obj):
        return f"{obj.user.get_full_name()} ({obj.user.email})"

    user_display.short_description = "User"
