from __future__ import annotations

from django.contrib import admin
from django.utils.html import format_html

from .models import Sponsor
from .models import Tag


@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    list_display = ["id", "name", "description"]
    search_fields = ["name"]
    list_filter = ["name"]


@admin.register(Sponsor)
class SponsorAdmin(admin.ModelAdmin):
    list_display = ["id", "name", "description", "website", "logo_display"]
    search_fields = ["name", "website"]
    list_filter = ["name", "website"]
    fields = ("name", "description", "website", "logo_display")
    readonly_fields = ["logo_display"]

    def logo_display(self, obj):
        if obj.logo:
            return format_html(f'<img src="{obj.logo.url}" width="100" height="100" />')
        return "No QR Code"

    logo_display.short_description = "Logo"

    # def logo_display(self, obj):
    #     """Method to display the logo image in the admin"""
    #     if obj.logo:
    #         return mark_safe(
    #             f'<img src="{obj.logo.url}" width="50" height="50" />'
    #         )  # Customize size as needed
    #     return "No logo"

    # logo_display.short_description = "Logo"
