from __future__ import annotations

from django.contrib import admin

from .models import UserNotification


class UserNotificationAdmin(admin.ModelAdmin):
    list_display = (
        "user_email",
        "notification_title_en",
        "notification_title_ar",
        "notification_message_en",
        "notification_message_ar",
        "is_read",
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

    # Define custom methods to display fields from related models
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

    # Filter the queryset to show only the logged-in user's notifications
    def get_queryset(self, request):
        qs = super().get_queryset(request)
        return qs.filter(user=request.user)

    # Optionally, disable adding UserNotifications directly if needed
    def has_add_permission(self, request):
        return False  # Prevents adding new UserNotifications from admin


# Register only UserNotification, not Notification
admin.site.register(UserNotification, UserNotificationAdmin)
