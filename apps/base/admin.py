from __future__ import annotations

from django import forms
from django.contrib import admin
from django.contrib.admin import SimpleListFilter
from django.contrib.auth.models import Group
from django.http import HttpResponseRedirect
from django.urls import reverse
from django.utils.html import format_html
from rest_framework.authtoken.models import TokenProxy

from .models import BannerImage
from .models import Config
from .models import UserRoleLicenseRequirement
from apps.volunteerprofile.models import Badge

# from .models import ChoiceType
# from .models import MasterChoice

# Register your models here.
# admin.site.register(ChoiceType)
# admin.site.register(MasterChoice)


class BannerImageAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "image_preview", "banner_url", "created_at")
    readonly_fields = ("image_preview",)
    fields = (
        "name",
        "image",
        "banner_url",
    )

    def image_preview(self, obj):
        if obj.image:
            return format_html(
                '<img src="{}" style="max-width: 300px; height: auto; margin: 10px 0;" id="image_preview_tag" />',
                obj.image.url,
            )
        return "No Image"

    image_preview.short_description = "Image Preview"

    class Media:
        js = ("admin/js/admin_image_preview.js",)


admin.site.register(BannerImage, BannerImageAdmin)

admin.site.unregister(TokenProxy)


# Celery Beat Models (if installed)
try:
    from django_celery_beat.admin import (
        PeriodicTask,
        IntervalSchedule,
        CrontabSchedule,
        SolarSchedule,
        ClockedSchedule,
    )

    admin.site.unregister(PeriodicTask)
    admin.site.unregister(IntervalSchedule)
    admin.site.unregister(CrontabSchedule)
    admin.site.unregister(SolarSchedule)
    admin.site.unregister(ClockedSchedule)
except admin.sites.NotRegistered:
    pass

# Celery Results Model (if installed)
try:
    from django_celery_results.admin import TaskResult, GroupResult

    admin.site.unregister(TaskResult)
    admin.site.unregister(GroupResult)
except (ImportError, admin.sites.NotRegistered):
    pass

# Unregister Django's built-in Group model
try:
    admin.site.unregister(Group)
except admin.sites.NotRegistered:
    pass

# Unregister DRF Token model
try:
    admin.site.unregister(TokenProxy)
except admin.sites.NotRegistered:
    pass


class ConfigAdminForm(forms.ModelForm):
    """Custom form for Config admin."""

    class Meta:
        model = Config
        fields = "__all__"


@admin.register(Config)
class ConfigAdmin(admin.ModelAdmin):
    form = ConfigAdminForm
    exclude = ("deleted_at", "is_deleted")

    fieldsets = (
        (
            "Achievement Cycle Configuration",
            {
                "fields": (
                    "cycle_type",
                    "cycle_scope",
                    "cycle_year",
                    "cycle_index",
                ),
                "description": (
                    "Configure fixed calendar cycles for achievement rankings. "
                    "The system automatically determines the current cycle based on today's date. "
                    "Use 'custom' scope to specify a particular cycle."
                ),
            },
        ),
        (
            "Volunteer Ban Settings",
            {
                "fields": (
                    "number_of_opportunities",
                    "time_duration",
                    "time_unit",
                ),
                "description": "Configure automatic ban/unban settings for volunteers.",
            },
        ),
        (
            "Attendance Settings",
            {
                "fields": ("manual_attendance_threshold",),
                "description": "Configure attendance-related thresholds.",
            },
        ),
    )

    def has_add_permission(self, request):
        # Prevent adding more than one Config instance
        return not Config.objects.exists()

    def changelist_view(self, request, extra_context=None):
        # Redirect to the change page if a Config instance exists
        config = Config.objects.first()
        if config:
            return HttpResponseRedirect(reverse("admin:base_config_change", args=[config.id]))
        return super().changelist_view(request, extra_context)

    def delete_model(self, request, obj):
        # Optionally prevent deletion
        pass

    def has_delete_permission(self, request, obj=None):
        # Disallow deletion from admin
        return False

    # Attach JavaScript properly
    class Media:
        css = {"all": ("admin/css/config_cycle_toggle.css",)}
        js = ("admin/js/config_cycle_toggle.js",)


class BadgeAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "min_hours", "max_hours", "description_short")
    search_fields = ("name", "description")
    ordering = ("-min_hours",)

    def description_short(self, obj):
        return obj.description[:50] + ("..." if len(obj.description) > 50 else "")

    description_short.short_description = "Description"

    def has_delete_permission(self, request, obj=None):
        # Allow deletion
        return False


admin.site.register(Badge, BadgeAdmin)


class UserRoleLicenseRequirementAdminForm(forms.ModelForm):
    class Meta:
        model = UserRoleLicenseRequirement
        fields = "__all__"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        choices = list(self.fields["user_role"].choices)
        self.fields["user_role"].choices = [
            (val, "Entity" if val == "organization" else label) for val, label in choices
        ]


class UserRoleFilter(SimpleListFilter):
    title = "User Role"
    parameter_name = "user_role"

    def lookups(self, request, model_admin):
        return [
            (val, "Entity" if val == "organization" else label)
            for val, label in UserRoleLicenseRequirement.USER_ROLE_CHOICES
        ]

    def queryset(self, request, queryset):
        value = self.value()
        if value:
            return queryset.filter(user_role=value)
        return queryset


@admin.register(UserRoleLicenseRequirement)
class UserRoleLicenseRequirementAdmin(admin.ModelAdmin):
    form = UserRoleLicenseRequirementAdminForm

    list_display = ("id", "user_role_label", "license_required", "created_at", "updated_at")
    list_filter = ("license_required", UserRoleFilter)
    search_fields = ("user_role",)
    ordering = ("user_role",)

    fieldsets = (
        (
            "User Role Configuration",
            {
                "fields": ("user_role", "license_required"),
                "description": (
                    "Configure whether license images are required for this user role when creating opportunities"
                ),
            },
        ),
    )

    def user_role_label(self, obj):
        return "Entity" if obj.user_role == "organization" else obj.get_user_role_display()

    user_role_label.short_description = "User Role"

    def has_delete_permission(self, request, obj=None):
        # Allow deletion
        return False
