from __future__ import annotations

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.forms import UserCreationForm
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.template.defaultfilters import strip_tags
from django.template.loader import render_to_string
from django.urls import path
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _

from .models import CustomUser
from .models import generate_manual_id
from .models import UserTypeApproval
from .tasks import send_email_task as send_mail_task
from apps.email_template.models import EmailTemplate
from apps.email_template.utils import render_email_template_string
from apps.email_template.utils import render_email_template_with_base
from apps.notification.utils import create_notification_for_users  # Import the function


# from .models import Interest


class CustomUserCreationForm(UserCreationForm):
    class Meta:
        model = CustomUser
        fields = ("email", "username", "password1", "password2")

    def save(self, commit=True):
        user = super().save(commit=False)
        if not user.manual_id:
            user.manual_id = generate_manual_id()
        if commit:
            user.save()
        return user


@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    """
    Admin configuration for CustomUser model.
    """

    model = CustomUser
    list_display = (
        "email",
        "username",
        "phone_number",
        "user_type",
        "is_banned",  # Added field
        "ban_unban_button",  # Added custom button
        "is_active",
        "is_staff",
        "is_superuser",
    )
    list_filter = (
        "user_type",
        "is_banned",
        "is_active",
        "is_staff",
        "is_superuser",
    )  # Added filter
    search_fields = ("email", "username", "phone_number")
    ordering = ("email",)
    filter_horizontal = ("interests",)
    actions = ["ban_user", "unban_user"]  # Added actions

    fieldsets = (
        (
            _("Personal Info"),
            {
                "fields": (
                    "email",
                    "username",
                    "dob",
                    "birth_year",
                    "phone_number",
                    "profile_pic",
                )
            },
        ),
        (
            _("Social Media"),
            {"fields": ("is_social_login", "social_media_id", "social_media_provider")},
        ),
        (
            _("Links"),
            {
                "fields": (
                    "instagram_link",
                    "whatsapp_link",
                    "linkedin_link",
                    "facebook_link",
                    "twitter_link",
                )
            },
        ),
        (
            _("Permissions"),
            {
                "fields": (
                    "is_active",
                    "is_staff",
                    "is_superuser",
                    "groups",
                    "user_permissions",
                )
            },
        ),
        (_("User Type & _Interests"), {"fields": ("user_type", "_interests")}),
        (_("Authentication"), {"fields": ("password",)}),
    )
    add_form = CustomUserCreationForm
    add_fieldsets = (
        (
            _("Create User"),
            {
                "classes": ("wide",),
                "fields": ("email", "username", "password1", "password2"),
            },
        ),
    )

    def get_readonly_fields(self, request, obj=None):
        """
        Make `email` read-only after creation to prevent accidental changes.
        """
        if obj:  # Editing an existing object
            return ("email",)
        return ()

    def ban_unban_button(self, obj):
        """
        Display Ban/Unban button based on the user's `is_banned` status.
        """
        if obj.is_banned:
            return format_html(
                '<button class="unban-user" data-unban-url="/admin/authentication/customuser/{}/unban/">Unban</button>',
                obj.id,
            )
        else:
            return format_html(
                '<button class="ban-user" data-ban-url="/admin/authentication/customuser/{}/ban/">Ban</button>',
                obj.id,
            )

    ban_unban_button.short_description = "Actions"
    ban_unban_button.allow_tags = True

    def ban_user(self, request, queryset):
        """
        Custom action to ban selected users.
        """
        queryset.update(is_banned=True)
        # Logic to send ban notification email can be added here

    def unban_user(self, request, queryset):
        """
        Custom action to unban selected users.
        """
        queryset.update(is_banned=False)
        # Logic to send unban notification email can be added here

    ban_user.short_description = "Ban selected users"
    unban_user.short_description = "Unban selected users"

    def get_urls(self):
        """
        Add custom URLs for ban and unban actions.
        """
        urls = super().get_urls()
        custom_urls = [
            path(
                "<int:user_id>/ban/",
                self.admin_site.admin_view(self.ban_user_view),
                name="customuser-ban",
            ),
            path(
                "<int:user_id>/unban/",
                self.admin_site.admin_view(self.unban_user_view),
                name="customuser-unban",
            ),
        ]
        return custom_urls + urls

    def ban_user_view(self, request, user_id):
        """
        Handle the ban action for a user with dynamic email template support and fallback.
        """
        user = get_object_or_404(CustomUser, pk=user_id)

        if request.method != "POST":
            return JsonResponse({"error": "Invalid request method."}, status=405)

        reason = request.POST.get("reason", "").strip()
        if not reason:
            return JsonResponse({"error": "Reason is required."}, status=400)

        # Mark the user as banned
        user.is_banned = True
        user.save()

        # Email context
        context = {"user": user, "reason": reason}

        try:
            # Attempt to fetch dynamic email template
            template = EmailTemplate.objects.get(
                name="user_ban_notification_by_admin", language="en"
            )
            subject = render_email_template_string(template.subject, context)
            html_message = render_email_template_with_base(template.content, context)
            plain_message = strip_tags(html_message)
        except EmailTemplate.DoesNotExist:
            # Fallback to static default
            subject = "Account Banned"
            html_message = render_to_string(
                "community/user_ban_notification_by_admin.html", context
            )
            plain_message = strip_tags(html_message)

        # Send email via Celery task
        send_mail_task.delay(
            subject=subject,
            plain_message=plain_message,
            recipient_list=[user.email],
            html_message=html_message,
        )

        # Create platform notification
        create_notification_for_users(
            title_en="Account Banned",
            title_ar="تم حظر الحساب",
            message_en=f"Your account has been banned. <br> Reason: {reason}",
            message_ar=f"تم حظر حسابك. <br> السبب: {reason}",
            user_ids=[user.id],
        )

        return JsonResponse({"success": True})

    def unban_user_view(self, request, user_id):
        """
        Handle the unban action for a user with dynamic email template support.
        """
        user = get_object_or_404(CustomUser, pk=user_id)

        if request.method != "POST":
            return JsonResponse({"error": "Invalid request method."}, status=405)

        user.is_banned = False
        user.save()

        # Context for email template
        context = {
            "user": user,
        }

        try:
            # Try to fetch the dynamic email template
            template = EmailTemplate.objects.get(name="user_unban_email", language="en")
            subject = render_email_template_string(template.subject, context)
            html_message = render_email_template_with_base(template.content, context)
            plain_message = strip_tags(html_message)
        except EmailTemplate.DoesNotExist:
            # Fallback to default subject & template
            subject = "Account Unbanned"
            html_message = render_to_string("community/user_unban_email.html", context)
            plain_message = strip_tags(html_message)

        # Send email
        send_mail_task.delay(
            subject=subject,
            plain_message=plain_message,
            recipient_list=[user.email],
            html_message=html_message,
        )

        # Create notification for the user
        create_notification_for_users(
            title_en="Account Unbanned",
            title_ar="تم إلغاء حظر الحساب",
            message_en="Your account has been unbanned. You can now access the platform again.",
            message_ar="تم إلغاء حظر حسابك. يمكنك الآن الوصول إلى المنصة مرة أخرى.",
            user_ids=[user.id],
        )

        return JsonResponse({"success": True})

    class Media:
        """
        Include custom JavaScript for the admin panel.
        """

        js = ("admin/js/ban_unban_user.js",)  # Path to the JavaScript file


# @admin.register(Interest)
# class InterestAdmin(admin.ModelAdmin):
#     """
#     Admin configuration for Interest model.
#     """

#     list_display = ("name_en", "name_ar")
#     search_fields = ("name_en", "name_ar")


@admin.register(UserTypeApproval)
class UserTypeApprovalAdmin(admin.ModelAdmin):
    """
    Admin configuration for UserTypeApproval model.
    """

    list_display = ("user_type", "requires_approval")
    list_filter = ("requires_approval",)
    search_fields = ("user_type",)
