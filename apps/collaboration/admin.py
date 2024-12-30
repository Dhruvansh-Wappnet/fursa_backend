from __future__ import annotations

from django.contrib import admin
from django.urls import reverse
from django.utils.html import format_html

from apps.collaboration.models import Organization


@admin.register(Organization)
class OrganizationAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "org_type",
        "email",
        "phone_number",
        "country",
        "state",
        "city",
    )
    list_filter = ("org_type",)
    search_fields = (
        "name",
        "email",
        "phone_number",
        "address",
        "country",
        "state",
        "city",
        "postal_code",
    )
    ordering = ("name",)
    fieldsets = (
        (None, {"fields": ("name", "org_type", "creator")}),
        ("Contact Information", {"fields": ("email", "phone_number", "website")}),
        (
            "Address Information",
            {"fields": ("address", "country", "state", "city", "postal_code")},
        ),
        ("Additional Information", {"fields": ("about",)}),
    )
    readonly_fields = ("creator",)
