from __future__ import annotations

from django.contrib import admin

from .models import Impression
from .models import Post
from .models import PostMedia
from .models import Reply


class PostMediaInline(admin.TabularInline):
    model = PostMedia
    extra = 1
    # fk_name = "post"


class ReplyInline(admin.TabularInline):
    model = Reply
    extra = 1
    fk_name = "post"


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ("title", "user", "is_idea", "organizing_support", "created_at")
    search_fields = ("title", "description", "user__email")
    list_filter = ("is_idea", "organizing_support", "created_at")
    ordering = ("-created_at",)
    inlines = [ReplyInline, PostMediaInline]
    actions = ["mark_as_idea", "mark_as_not_idea"]

    def mark_as_idea(self, request, queryset):
        queryset.update(is_idea=True)

    def mark_as_not_idea(self, request, queryset):
        queryset.update(is_idea=False)

    mark_as_idea.short_description = "Mark selected posts as Ideas"
    mark_as_not_idea.short_description = "Mark selected posts as Not Ideas"


@admin.register(Reply)
class ReplyAdmin(admin.ModelAdmin):
    list_display = ("post", "user", "content", "created_at")
    search_fields = ("content", "user__email")
    list_filter = ("created_at",)
    ordering = ("-created_at",)
    inlines = [PostMediaInline]


@admin.register(PostMedia)
class PostMediaAdmin(admin.ModelAdmin):
    list_display = ("media_type", "file", "get_post_title", "get_reply_content")
    search_fields = ("file",)
    list_filter = ("media_type",)
    ordering = ("-created_at",)

    def get_post_title(self, obj):
        return obj.post.title if obj.post else "No Post"

    def get_reply_content(self, obj):
        return obj.reply.content if obj.reply else "No Reply"

    get_post_title.short_description = "Post Title"
    get_reply_content.short_description = "Reply Content"


@admin.register(Impression)
class ImpressionAdmin(admin.ModelAdmin):
    list_display = (
        "get_impression_details",
        "impression_type",
        "user",
        "is_active",
        "created_at",
    )
    search_fields = ("user__email", "impression_type", "post__title")
    list_filter = ("impression_type", "is_active", "created_at")
    ordering = ("-created_at",)

    def get_impression_details(self, obj):
        if obj.reply:
            return f"{obj.impression_type.capitalize()} on Reply: {obj.reply.content}"
        return f"{obj.impression_type.capitalize()} on Post: {obj.post.title}"

    get_impression_details.short_description = "Impression Details"
