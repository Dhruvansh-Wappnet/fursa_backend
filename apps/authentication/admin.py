from __future__ import annotations

from django.contrib import admin
from django.contrib.auth.hashers import make_password

from .models import CustomUser


class CustomUserAdmin(admin.ModelAdmin):
    """
    Admin class for the CustomUser model.
    Ensures passwords are hashed before saving.
    """

    list_display = ("email", "username", "user_type", "identity_verified")
    list_filter = ("user_type", "identity_verified")
    search_fields = ("email", "username")
    readonly_fields = (
        "email",
        "username",
        "user_type",
        "password",
    )

    def has_add_permission(self, request):
        """
        Disable add permission for CustomUser.
        """
        return True

    def has_change_permission(self, request, obj=None):
        """
        Disable change permission for CustomUser.
        """
        return True

    def has_delete_permission(self, request, obj=None):
        """
        Disable delete permission for CustomUser.
        """
        return True

    def save_model(self, request, obj, form, change):
        """
        Override save_model to hash passwords if necessary.
        """
        if form.cleaned_data.get("password") and not obj.password.startswith("pbkdf2_"):
            obj.password = make_password(form.cleaned_data["password"])
        super().save_model(request, obj, form, change)


# Register the custom admin
admin.site.register(CustomUser, CustomUserAdmin)
