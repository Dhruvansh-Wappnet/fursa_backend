from __future__ import annotations

from django import forms
from django.contrib import admin
from django.contrib.admin import SimpleListFilter
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.forms import UserCreationForm
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.urls import path
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _

from .models import CustomUser
from .models import generate_manual_id
from .models import UserTypeApproval
from .tasks import send_dynamic_email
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


class CustomUserAdminForm(forms.ModelForm):
    class Meta:
        model = CustomUser
        fields = "__all__"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if "user_type" in self.fields:
            choices = list(self.fields["user_type"].choices)
            self.fields["user_type"].choices = [
                (val, "Entity" if str(label).lower() == "organization" else label)
                for val, label in choices
            ]


class CustomUserTypeFilter(SimpleListFilter):
    title = "User Type"
    parameter_name = "user_type"

    def lookups(self, request, model_admin):
        return [
            (val, "Entity" if str(label).lower() == "organization" else label)
            for val, label in CustomUser._meta.get_field("user_type").choices
        ]

    def queryset(self, request, queryset):
        v = self.value()
        if v:
            return queryset.filter(user_type=v)
        return queryset


@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    """
    Admin configuration for CustomUser model.
    """

    model = CustomUser
    form = CustomUserAdminForm
    list_display = (
        "email_link",
        "get_nickname",
        "phone_number",
        "user_type_label",
        "is_banned",  # Added field
        "ban_unban_button",  # Added custom button
        "is_active",
        "is_staff",
        "is_superuser",
        "created_at",
    )
    list_display_links = ("email_link",)
    list_filter = (
        CustomUserTypeFilter,
        "is_banned",
        "is_active",
        "is_staff",
        "is_superuser",
    )  # Added filter
    search_fields = ("email", "username", "phone_number")
    ordering = ("-created_at",)
    filter_horizontal = ("interests",)
    # actions = ["ban_user", "unban_user"]  # Added actions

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
                    "civil_id",
                )
            },
        ),
        (
            _("Emergency Contact"),
            {
                "fields": (
                    "emergency_contact_name",
                    "emergency_contact_phone",
                    "emergency_contact_country_code",
                    "emergency_contact_civil_id",
                    "emergency_contact_relationship",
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

    readonly_fields = ["password"]

    def get_queryset(self, request):
        """
        Override to exclude deleted users from the admin list.
        """
        qs = super().get_queryset(request)
        return qs.filter(is_deleted=False)

    def get_nickname(self, obj):
        """Return the nickname from the user's profile, falling back to username."""
        try:
            if hasattr(obj, "volunteer_profile") and getattr(obj, "volunteer_profile"):
                if obj.volunteer_profile.nickname:
                    return obj.volunteer_profile.nickname
            elif hasattr(obj, "organizer_profile") and getattr(obj, "organizer_profile"):
                if obj.organizer_profile.nickname:
                    return obj.organizer_profile.nickname
        except Exception:
            pass
        return "-"

    get_nickname.short_description = "Username"

    def email_link(self, obj):
        """Render email as a link to the specific profile change page (volunteer or organization)."""
        try:
            # Prefer volunteer profile if exists
            if hasattr(obj, "volunteer_profile") and getattr(obj, "volunteer_profile"):
                profile = obj.volunteer_profile
                url = f"/admin/volunteerprofile/volunteerprofile/{profile.id}/change/"
            elif hasattr(obj, "organizer_profile") and getattr(obj, "organizer_profile"):
                profile = obj.organizer_profile
                url = f"/admin/organizationprofile/organizationprofile/{profile.id}/change/"
            else:
                # Fallback to user change page
                url = f"/admin/authentication/customuser/{obj.id}/change/"
        except Exception:
            url = f"/admin/authentication/customuser/{obj.id}/change/"

        return format_html('<a href="{}">{}</a>', url, obj.email)

    email_link.short_description = "Email"

    def get_readonly_fields(self, request, obj=None):
        """
        Make `email` and `password` read-only after creation to prevent accidental changes.
        """
        if obj:  # Editing an existing object
            # Prevent admin from changing user_type after creation (affects flow)
            # and show a custom readonly display (`user_type_display`) so label can be 'Entity'
            return ("email", "user_type_display", "password")
        return ("password",)  # Password is always readonly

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

    def user_type_label(self, obj):
        """Display user type with special handling for Volunteer Team."""
        try:
            label = obj.get_user_type_display()
        except Exception:
            label = obj.user_type

        # If user type is Organization, check if it's a Volunteer Team
        if str(label).lower() == "organization":
            if hasattr(obj, "organizer_profile") and obj.organizer_profile:
                organizer_type = obj.organizer_profile._organizer_type
                if (
                    organizer_type
                    and organizer_type.value_en
                    and organizer_type.value_en.lower() == "volunteer team"
                ):
                    return "Volunteer Team"
            return "Entity"
        return label

    user_type_label.short_description = "User Type"

    def get_form(self, request, obj=None, **kwargs):
        """Ensure change/add forms show 'Entity' in the `user_type` choices."""
        form = super().get_form(request, obj, **kwargs)
        try:
            if "user_type" in form.base_fields:
                choices = list(form.base_fields["user_type"].choices)
                form.base_fields["user_type"].choices = [
                    (val, "Entity" if str(label).lower() == "organization" else label)
                    for val, label in choices
                ]
        except Exception:
            pass
        return form

    def user_type(self, obj):
        """Readonly display for `user_type` field in change view showing 'Entity' or 'Volunteer Team'."""
        try:
            label = obj.get_user_type_display()
        except Exception:
            label = obj.user_type

        # If user type is Organization, check if it's a Volunteer Team
        if str(label).lower() == "organization":
            if hasattr(obj, "organizer_profile") and obj.organizer_profile:
                organizer_type = obj.organizer_profile._organizer_type
                if (
                    organizer_type
                    and organizer_type.value_en
                    and organizer_type.value_en.lower() == "volunteer team"
                ):
                    return "Volunteer Team"
            return "Entity"
        return label

    user_type.short_description = "User Type"

    def user_type_display(self, obj):
        """Readonly method used in change view to display 'Entity' or 'Volunteer Team' instead of 'Organization'."""
        try:
            label = obj.get_user_type_display()
        except Exception:
            label = obj.user_type

        # If user type is Organization, check if it's a Volunteer Team
        if str(label).lower() == "organization":
            if hasattr(obj, "organizer_profile") and obj.organizer_profile:
                organizer_type = obj.organizer_profile._organizer_type
                if (
                    organizer_type
                    and organizer_type.value_en
                    and organizer_type.value_en.lower() == "volunteer team"
                ):
                    return "Volunteer Team"
            return "Entity"
        return label

    user_type_display.short_description = "User Type"

    def get_fieldsets(self, request, obj=None):
        """Replace `user_type` with `user_type_display` in fieldsets for change view.

        This ensures the readonly display method is used when editing an existing user.
        """
        fieldsets = list(self.fieldsets)
        if obj:
            new_fieldsets = []
            for title, opts in fieldsets:
                fields = list(opts.get("fields", ()))
                if "user_type" in fields:
                    fields = ["user_type_display" if f == "user_type" else f for f in fields]
                    new_opts = dict(opts)
                    new_opts["fields"] = tuple(fields)
                    new_fieldsets.append((title, new_opts))
                else:
                    new_fieldsets.append((title, opts))
            return tuple(new_fieldsets)
        return tuple(fieldsets)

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

        send_dynamic_email(
            template_name="user_ban_notification_by_admin",
            user=user,
            context=context,
        )

        # Create platform notification
        # NOTIFICATION_KEY: ACCOUNT_BANNED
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

        send_dynamic_email(
            template_name="user_unban_email",
            user=user,
            context=context,
        )

        # Create notification for the user
        # NOTIFICATION_KEY: ACCOUNT_UNBANNED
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


class UserTypeApprovalAdminForm(forms.ModelForm):
    class Meta:
        model = UserTypeApproval
        fields = "__all__"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        choices = list(self.fields["user_type"].choices)
        self.fields["user_type"].choices = [
            (val, "Entity" if str(label).lower() == "organization" else label)
            for val, label in choices
        ]


class UserTypeFilter(SimpleListFilter):
    title = "User Type"
    parameter_name = "user_type"

    def lookups(self, request, model_admin):
        return [
            (val, "Entity" if str(label).lower() == "organization" else label)
            for val, label in UserTypeApproval.USER_TYPE_CHOICES
        ]

    def queryset(self, request, queryset):
        value = self.value()
        if value:
            return queryset.filter(user_type=value)
        return queryset


@admin.register(UserTypeApproval)
class UserTypeApprovalAdmin(admin.ModelAdmin):
    form = UserTypeApprovalAdminForm

    list_display = ("user_type_label", "requires_approval")
    list_filter = ("requires_approval", UserTypeFilter)
    search_fields = ("user_type",)

    def user_type_label(self, obj):
        choices_map = dict(UserTypeApproval.USER_TYPE_CHOICES)
        label = choices_map.get(obj.user_type, obj.user_type)
        return "Entity" if str(label).lower() == "organization" else label

    user_type_label.short_description = "User Type"

    def has_delete_permission(self, request, obj=None):
        # Disallow deletion from admin
        return False
