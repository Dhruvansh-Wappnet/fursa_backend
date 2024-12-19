from __future__ import annotations

from django.contrib import admin

from .models import Notification


class NotificationAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "is_read",
        "created_at",
    )  # Display these fields in the list view
    list_filter = ("is_read", "created_at")
    search_fields = ("title", "message")
    filter_horizontal = ("users",)
    readonly_fields = (
        "created_at",
        "updated_at",
    )  # Set created_at and updated_at as readonly

    def mark_as_read(self, request, queryset):
        """Mark selected notifications as read."""
        queryset.update(is_read=True)

    mark_as_read.short_description = "Mark selected notifications as read"

    actions = [mark_as_read]  # Add the custom action to the admin


admin.site.register(Notification, NotificationAdmin)
