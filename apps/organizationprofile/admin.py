from __future__ import annotations

from django.contrib import admin

from .models import OrganizationDocument
from .models import OrganizationProfile


class OrganizationDocumentInline(admin.TabularInline):
    """
    Inline admin for OrganizationDocument inside OrganizationProfile.
    """

    model = OrganizationDocument
    extra = 1  # Allows adding new documents directly from OrganizationProfile
    readonly_fields = ("uploaded_at",)  # Uploaded time should not be editable
    fields = ("document",)  # Only show the document field


@admin.register(OrganizationProfile)
class OrganizationProfileAdmin(admin.ModelAdmin):
    """
    Admin configuration for OrganizationProfile model.
    """

    list_display = (
        "user",
        "company_name",
        "organizer_type",
        "registration_type",
        "organization_status",
    )
    list_filter = ("organizer_type", "registration_type", "organization_status")
    search_fields = ("user__email", "company_name", "registration_number", "license_number")
    ordering = ("company_name",)
    inlines = [OrganizationDocumentInline]

    fieldsets = (
        ("Basic Information", {"fields": ("user", "company_name", "field")}),
        (
            "Registration Details",
            {
                "fields": (
                    "organizer_type",
                    "registration_type",
                    "registration_number",
                    "license_number",
                )
            },
        ),
        ("Approval Status", {"fields": ("organization_status", "rejection_reason")}),
    )


# @admin.register(OrganizationDocument)
# class OrganizationDocumentAdmin(admin.ModelAdmin):
#     """
#     Admin configuration for OrganizationDocument model.
#     """
#     list_display = ("organizer_profile", "document", "uploaded_at")
#     search_fields = ("organizer_profile__company_name",)
#     readonly_fields = ("uploaded_at",)
