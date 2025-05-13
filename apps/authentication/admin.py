from __future__ import annotations

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.forms import UserCreationForm
from django.utils.translation import gettext_lazy as _

from .models import CustomUser
from .models import generate_manual_id
from .models import UserTypeApproval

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
        "is_active",
        "is_staff",
        "is_superuser",
    )
    list_filter = ("user_type", "is_active", "is_staff", "is_superuser")
    search_fields = ("email", "username", "phone_number")
    ordering = ("email",)
    filter_horizontal = ("interests",)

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
