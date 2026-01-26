from __future__ import annotations

from collections import OrderedDict

from django import forms
from django.contrib import admin
from django.contrib.admin import SimpleListFilter
from django.contrib.auth.models import Group
from django.db import models
from django.http import HttpResponseRedirect
from django.urls import reverse
from django.utils.html import format_html
from rest_framework.authtoken.models import TokenProxy

from .models import BannerImage
from .models import ChoiceType
from .models import Config
from .models import MasterChoice
from .models import UserRoleLicenseRequirement
from apps.volunteerprofile.models import Badge

# Register your models here.
# admin.site.register(ChoiceType)

# Custom MasterChoice admin to restrict to specific types and add collapsible sections


INTEREST_TYPES = [
    ("user_interest", "User Interest", "fas fa-user"),
    ("event_interest", "Event Interest", "fas fa-calendar-alt"),
    (
        "learnserve_opportunity_interest",
        "Learn & Share Opportunity Interest",
        "fas fa-graduation-cap",
    ),
    (
        "volunteer_opportunity_interest",
        "Volunteer Opportunity Interest",
        "fas fa-hands-helping",
    ),
]


# MasterChoice fields: id, choice_type (FK), value_en, value_ar, created_at, updated_at, is_deleted, deleted_at


class ChoiceTypeInterestFilter(admin.SimpleListFilter):
    title = "Tag Type"
    parameter_name = "tag_type"

    def queryset(self, request, queryset):
        value = self.value()
        if value:
            # Map back to actual choice_type names for filtering
            mapping = {
                "Volunteer Opportunity Tags": "volunteer_opportunity_interest",
                "User Tags": "user_interest",
                "Event Tags": "event_interest",
                "Learn & Share Opportunity Tags": "learnserve_opportunity_interest",
            }
            actual_type = mapping.get(value, value)
            return queryset.filter(choice_type__name=actual_type)
        return queryset

    def lookups(self, request, model_admin):
        mapping = {
            "volunteer_opportunity_interest": "Volunteer Opportunity Tags",
            "user_interest": "User Tags",
            "event_interest": "Event Tags",
            "learnserve_opportunity_interest": "Learn & Share Opportunity Tags",
        }
        return [(v, mapping[k]) for k, v in mapping.items()]

    def lookups(self, request, model_admin):
        ordered = [
            ("user_interest", "User Tags"),
            ("volunteer_opportunity_interest", "Volunteer Opportunity Tags"),
            ("learnserve_opportunity_interest", "Learn & Share Opportunity Tags"),
            ("event_interest", "Event Tags"),
        ]
        return ordered

    def queryset(self, request, queryset):
        value = self.value()
        if value:
            return queryset.filter(choice_type__name=value)
        return queryset


class GroupedModelMultipleChoiceField(forms.ModelMultipleChoiceField):
    def __init__(self, *args, group_choices=None, **kwargs):
        self._group_choices = group_choices
        super().__init__(*args, **kwargs)

    def _get_choices(self):
        if hasattr(self, "_group_choices") and self._group_choices:
            return self._group_choices
        return super()._get_choices()

    choices = property(_get_choices, forms.ChoiceField._set_choices)


class MasterChoiceAdminForm(forms.ModelForm):
    class Meta:
        model = MasterChoice
        fields = "__all__"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # Define the groups and their corresponding choice types
        # We load ALL groups here to ensure they exist in the HTML for JS filtering
        groups = [
            ("User Tags", "user_interest"),
            ("Volunteer Opportunity Tags", "volunteer_opportunity_interest"),
            ("Learn & Share Opportunity Tags", "learnserve_opportunity_interest"),
            ("Event Tags", "event_interest"),
        ]
        label = "Related Tags"

        # Construct grouped choices
        grouped_choices = []
        all_ids = []

        for group_label, type_name in groups:
            # Fetch tags for this group
            tags = MasterChoice.objects.filter(choice_type__name=type_name).order_by(
                "value_en"
            )

            # Create list of (id, label) tuples
            choices = [(tag.id, tag.value_en) for tag in tags]

            # Add to grouped choices if there are any tags
            if choices:
                grouped_choices.append((group_label, choices))
                all_ids.extend([c[0] for c in choices])

        # Override the field with our custom grouped field
        if "related_tags" in self.fields:
            self.fields["related_tags"] = GroupedModelMultipleChoiceField(
                queryset=MasterChoice.objects.filter(id__in=all_ids),
                group_choices=grouped_choices,
                required=False,
                label=label,
                widget=forms.SelectMultiple(
                    attrs={"style": "width: 100%; min-height: 300px;"}
                ),
            )

    def clean(self):
        cleaned_data = super().clean()
        choice_type = cleaned_data.get("choice_type")
        related_tags = cleaned_data.get("related_tags")

        if choice_type and choice_type.name == "user_interest":
            if not related_tags:
                self.add_error(
                    "related_tags", "At least one related tag is required for User tags."
                )
        return cleaned_data


class MasterChoiceAdmin(admin.ModelAdmin):
    form = MasterChoiceAdminForm
    list_display = ("id", "tag_type_label", "value_en", "value_ar", "created_at", "updated_at")
    change_form_template = "admin/base/masterchoice/change_form.html"

    def render_change_form(
        self, request, context, add=False, change=False, form_url="", obj=None
    ):
        # Pass choice type mapping to template for JS
        context = context or {}
        context["choice_type_map"] = {ct.id: ct.name for ct in ChoiceType.objects.all()}
        if obj and obj.choice_type:
            context["initial_choice_type"] = obj.choice_type.id
        return super().render_change_form(request, context, add, change, form_url, obj)

    def tag_type_label(self, obj):
        if not obj or not obj.choice_type:
            return ""
        mapping = {
            "volunteer_opportunity_interest": "Volunteer Opportunity Tags",
            "user_interest": "User Tags",
            "event_interest": "Event Tags",
            "learnserve_opportunity_interest": "Learn & Share Opportunity Tags",
        }
        return mapping.get(obj.choice_type.name, obj.choice_type.name)

    tag_type_label.short_description = "Tag Type"
    list_filter = (ChoiceTypeInterestFilter,)
    search_fields = ("value_en", "value_ar")
    ordering = ("choice_type", "value_en")
    readonly_fields = ("choice_type_display",)

    def choice_type_display(self, obj):
        if not obj or not obj.choice_type:
            return ""
        mapping = {
            "volunteer_opportunity_interest": "Volunteer Opportunity Tags",
            "user_interest": "User Tags",
            "event_interest": "Event Tags",
            "learnserve_opportunity_interest": "Learn & Share Opportunity Tags",
        }
        return mapping.get(obj.choice_type.name, obj.choice_type.name)

    choice_type_display.short_description = "Tag Type"
    list_filter = (ChoiceTypeInterestFilter,)
    search_fields = ("value_en", "value_ar")
    ordering = ("choice_type", "value_en")
    readonly_fields = ("choice_type_display",)

    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        allowed_types = [
            "user_interest",
            "volunteer_opportunity_interest",
            "learnserve_opportunity_interest",
            "event_interest",
        ]
        mapping = {
            "user_interest": "User Tags",
            "volunteer_opportunity_interest": "Volunteer Opportunity Tags",
            "learnserve_opportunity_interest": "Learn & Share Opportunity Tags",
            "event_interest": "Event Tags",
        }
        if "choice_type" in form.base_fields:
            queryset = form.base_fields["choice_type"].queryset.filter(name__in=allowed_types)
            queryset = queryset.order_by(
                models.Case(
                    *[
                        models.When(name=key, then=pos)
                        for pos, key in enumerate(allowed_types)
                    ],
                    default=len(allowed_types),
                    output_field=models.IntegerField(),
                )
            )
            form.base_fields["choice_type"].queryset = queryset
            form.base_fields["choice_type"].label_from_instance = lambda obj: mapping.get(
                obj.name, obj.name
            )
            form.base_fields["choice_type"].widget.can_add_related = False
            form.base_fields["choice_type"].widget.can_change_related = False
            form.base_fields["choice_type"].widget.can_view_related = False
            form.base_fields["choice_type"].label = "Tag Type"
        return form

    def get_fields(self, request, obj=None):
        if obj:
            return ("choice_type_display", "value_en", "value_ar", "related_tags")
        else:
            return ("choice_type", "value_en", "value_ar", "related_tags")

    def add_view(self, request, form_url="", extra_context=None):
        extra_context = extra_context or {}
        extra_context["add"] = True
        extra_context["title"] = "Add Tag"
        return super().add_view(request, form_url, extra_context=extra_context)

    # Remove customized fieldsets and revert to default (or simple fields list)
    fieldsets = None

    # Remove filter_horizontal as we are using a custom widget with optgroups which doesn't support it
    filter_horizontal = ()

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        allowed_types = [t[0] for t in INTEREST_TYPES]
        return qs.filter(choice_type__name__in=allowed_types)

    def changelist_view(self, request, extra_context=None):
        response = super().changelist_view(request, extra_context)
        if hasattr(response, "context_data") and "cl" in response.context_data:
            cl = response.context_data["cl"]
            grouped_choices = OrderedDict()
            for type_key, type_title, icon in INTEREST_TYPES:
                grouped_choices[type_key] = {"title": type_title, "icon": icon, "choices": []}
            for obj in cl.result_list:
                for type_key, type_title, icon in INTEREST_TYPES:
                    if getattr(obj.choice_type, "name", None) == type_key:
                        grouped_choices[type_key]["choices"].append(obj)
                        break
            # Sort choices by value_en then value_ar
            for group in grouped_choices.values():
                group["choices"].sort(key=lambda x: (x.value_en, x.value_ar))
            response.context_data["grouped_choices"] = grouped_choices
            response.context_data["show_grouped"] = True
        return response

    class Media:
        js = ("admin/js/masterchoice_grouped.js",)
        css = {"all": ("admin/css/masterchoice_grouped.css",)}


admin.site.register(MasterChoice, MasterChoiceAdmin)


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
