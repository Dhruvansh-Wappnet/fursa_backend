from __future__ import annotations

from django.contrib import admin
from django.utils.html import format_html

from .models import VolunteerProfile


@admin.register(VolunteerProfile)
class VolunteerProfileAdmin(admin.ModelAdmin):
    """
    Admin configuration for the VolunteerProfile model.
    """

    list_display = (
        "user",
        "nickname",
        "organization",
        "gender",
        "is_public",
        "is_verified",
        "qr_code_preview",
    )
    list_filter = ("gender", "is_public", "is_verified", "organization")
    search_fields = ("user__email", "user__username", "nickname", "organization__company_name")
    readonly_fields = ("uuid", "qr_code_preview")  # QR Code should not be editable

    fieldsets = (
        (
            "Basic Information",
            {"fields": ("user", "organization", "nickname", "gender", "uuid")},
        ),
        ("Profile Details", {"fields": ("occupation", "experience", "health_concerns")}),
        ("Verification & Privacy", {"fields": ("is_public", "is_verified")}),
        ("QR Code", {"fields": ("qr_code_preview",)}),
    )

    def qr_code_preview(self, obj):
        """Display QR code image preview in the admin panel."""
        if obj.qr_code:
            return format_html('<img src="{}" width="100" height="100" />', obj.qr_code.url)
        return "No QR Code"

    qr_code_preview.short_description = "QR Code Preview"
