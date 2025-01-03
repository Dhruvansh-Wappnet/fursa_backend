from __future__ import annotations

from django.contrib import admin

from .models import Post
from .models import PostMedia


class PostMediaInline(admin.TabularInline):
    model = PostMedia
    extra = 1  # Number of empty forms displayed for adding new media
    fields = ("media_type", "file")  # Fields to show in the inline admin
    readonly_fields = ("media_type",)  # If you want media_type to be read-only
    show_change_link = True  # Adds a link to edit media


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "user",
        "is_idea",
        "organizing_support",
        "created_at",
        "updated_at",
    )
    list_filter = ("is_idea", "organizing_support", "created_at")
    search_fields = ("title", "user__username", "description")
    inlines = [PostMediaInline]  # Add the inline for PostMedia
    fieldsets = (
        (
            None,
            {
                "fields": (
                    "user",
                    "title",
                    "description",
                    "is_idea",
                    "organizing_support",
                ),
            },
        ),
    )
    ordering = ("-created_at",)


@admin.register(PostMedia)
class PostMediaAdmin(admin.ModelAdmin):
    list_display = ("post", "media_type", "file", "created_at", "updated_at")
    list_filter = ("media_type", "created_at")
    search_fields = ("post__title",)
    autocomplete_fields = ("post",)
