from __future__ import annotations

from django.contrib import admin
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.urls import path
from django.utils.html import format_html

from .models import UserNotification


class UserNotificationAdmin(admin.ModelAdmin):
    list_display = (
        "user_email",
        "notification_title_en",
        "notification_title_ar",
        "notification_message_en",
        "notification_message_ar",
        "read_checkbox",
        "created_at",
    )
    search_fields = (
        "user__email",
        "notification__title_en",
        "notification__title_ar",
        "notification__message_en",
        "notification__message_ar",
    )
    list_filter = ("is_read",)
    list_display_links = None

    def user_email(self, obj):
        return obj.user.email

    user_email.short_description = "User Email"

    def notification_title_en(self, obj):
        return obj.notification.title_en

    notification_title_en.short_description = "Title (EN)"

    def notification_title_ar(self, obj):
        return obj.notification.title_ar

    notification_title_ar.short_description = "Title (AR)"

    def notification_message_en(self, obj):
        return obj.notification.message_en

    notification_message_en.short_description = "Message (EN)"

    def notification_message_ar(self, obj):
        return obj.notification.message_ar

    notification_message_ar.short_description = "Message (AR)"

    def read_checkbox(self, obj):
        return format_html(
            '<input type="checkbox" class="mark-as-read" data-id="{}" {}>',
            obj.id,
            "checked" if obj.is_read else "",
        )

    read_checkbox.short_description = "Read"

    def get_queryset(self, request):
        qs = super().get_queryset(request).select_related("user", "notification")
        return qs.filter(user=request.user)

    def has_add_permission(self, request):
        return False

    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path(
                "unread-count/",
                self.admin_site.admin_view(self.unread_notification_count),
                name="unread-notification-count",
            ),
            path(
                "<int:pk>/mark-read/",
                self.admin_site.admin_view(self.mark_as_read_toggle),
                name="usernotification-mark-read",
            ),
        ]
        return custom_urls + urls

    def unread_notification_count(self, request):
        count = UserNotification.objects.filter(user=request.user, is_read=False).count()
        return JsonResponse({"unread_count": count})

    def mark_as_read_toggle(self, request, pk):
        if request.method == "POST":
            obj = get_object_or_404(UserNotification, pk=pk, user=request.user)
            import json

            data = json.loads(request.body)
            is_read = data.get("is_read")
            obj.is_read = bool(is_read)
            obj.save()
            return JsonResponse({"status": "success"})
        return JsonResponse({"error": "Invalid request"}, status=400)


admin.site.register(UserNotification, UserNotificationAdmin)
