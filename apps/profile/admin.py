from __future__ import annotations

from django.contrib import admin
from django.utils.html import format_html

from .models import Volunteer
from .models import VolunteerAchievement
from .models import VolunteerRegistration
from .models import VolunteerYearlyHour


class VolunteerAchievementInline(admin.StackedInline):
    """
    Inline for displaying Volunteer Achievements in Volunteer Admin.
    """

    model = VolunteerAchievement
    extra = 1
    autocomplete_fields = ["achievement"]
    readonly_fields = ["volunteer"]
    verbose_name = "Achievement"
    verbose_name_plural = "Achievements"


class VolunteerYearlyHourInline(admin.StackedInline):
    """
    Inline for displaying Yearly Volunteer Hours in Volunteer Admin.
    """

    model = VolunteerYearlyHour
    extra = 1
    readonly_fields = ["volunteer"]
    verbose_name = "Yearly Volunteer Hour"
    verbose_name_plural = "Yearly Volunteer Hours"


class VolunteerRegistrationInline(admin.StackedInline):
    """
    Inline for displaying Volunteer Registrations in Volunteer Admin.
    """

    model = VolunteerRegistration
    extra = 1
    autocomplete_fields = ["opportunity", "workshop", "role"]
    readonly_fields = ["attendance_time", "volunteer"]
    verbose_name = "Registration"
    verbose_name_plural = "Registrations"


@admin.register(Volunteer)
class VolunteerAdmin(admin.ModelAdmin):
    """
    Admin configuration for Volunteer model.
    """

    list_display = (
        "get_full_name",
        "user",
        "volunteer_role",
        # "total_volunteer_hours",
        # "attended_workshops",
        # "total_opportunities_participated",
        "qr_code_display",
    )
    search_fields = ["user__email", "user__first_name", "user__last_name"]
    list_filter = ["volunteer_role", "gender"]
    readonly_fields = ["user", "qr_code_display"]
    fieldsets = (
        (None, {"fields": ("user", "volunteer_role", "qr_code_display")}),
        ("Personal Info", {"fields": ("nickname", "fursa_badge", "gender")}),
        (
            "Activities on Platform",
            {
                "fields": (
                    "attended_workshops",
                    "total_opportunities_participated",
                    "total_offered_services",
                )
            },
        ),
        (
            "Background Info",
            {
                "fields": (
                    "occupation",
                    "experience_field",
                    "interest",
                    "causes",
                    "health_concerns",
                )
            },
        ),
        ("Skills", {"fields": ("skill",)}),
    )
    inlines = [
        VolunteerAchievementInline,
        VolunteerYearlyHourInline,
        VolunteerRegistrationInline,
    ]

    def get_full_name(self, obj):
        return f"{obj.user.first_name} {obj.user.last_name}"

    get_full_name.short_description = "Name"

    def qr_code_display(self, obj):
        if obj.qr_code:
            return format_html('<img src="{}" width="100" height="100" />', obj.qr_code.url)
        return "No QR Code"

    qr_code_display.short_description = "QR Code"
