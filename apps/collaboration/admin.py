from __future__ import annotations

from django.contrib import admin
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _

from apps.collaboration.models import Organization
from apps.collaboration.models import Role
from apps.collaboration.models import Task
from apps.event.models import Opportunity


class OpportunityInline(admin.StackedInline):
    """
    Inline display for opportunities organized by an organization.
    """

    model = Opportunity
    extra = 1
    fields = (
        "title",
        "event_type",
        "event_status",
        "start_datetime",
        "end_datetime",
        "location",
        "volunteers_needed",
        "is_published",
        "high_visibility",
    )
    readonly_fields = ("publish_datetime",)
    show_change_link = True
    verbose_name = "Organized Event"
    verbose_name_plural = "Organized Events"


@admin.register(Organization)
class OrganizationAdmin(admin.ModelAdmin):
    """
    Admin configuration for managing Organizations.
    """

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
    inlines = [OpportunityInline]


# Inline for Task associated with a Role
class TaskInline(admin.StackedInline):
    model = Task.roles.through  # This represents the many-to-many relationship
    extra = 1  # Number of empty rows to display in the inline form
    verbose_name = _("Task")
    verbose_name_plural = _("Tasks")


# Admin for Role Model
@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ("name", "whatsapp_number", "whatsapp_group_link", "instructions")
    search_fields = ("name", "instructions", "whatsapp_number")
    list_filter = ("whatsapp_number",)
    inlines = [TaskInline]
    fieldsets = (
        (
            None,
            {
                "fields": (
                    "name",
                    "instructions",
                    "whatsapp_number",
                    "whatsapp_group_link",
                )
            },
        ),
    )
    ordering = ("name",)
    filter_horizontal = (
        "tasks",
    )  # To manage many-to-many relationship in a user-friendly way


class TaskAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "task_status",
        "task_priority",
        "deadline",
        # "display_roles",
    )
    search_fields = ("title", "description")
    list_filter = ("task_status", "task_priority")
    raw_id_fields = ("roles",)  # Use raw_id_fields for roles to speed up large selections
    date_hierarchy = "deadline"
    ordering = ("-deadline",)

    fieldsets = (
        (
            None,
            {
                "fields": (
                    "title",
                    "description",
                    "task_status",
                    "task_priority",
                    "deadline",
                )
            },
        ),
        # (
        #     "Roles",
        #     {
        #         "fields": ("roles",),
        #         "description": "",
        #     },
        # ),
    )

    # Method to display the roles in fieldsets as readonly
    def display_roles(self, obj):
        # Display role names and instructions for each role
        roles_info = ", ".join(
            [f"{role.name} ({role.instructions})" for role in obj.roles.all()]
        )
        return format_html(roles_info)

    display_roles.short_description = "Roles Details"

    # Make the roles field readonly in the form
    def get_readonly_fields(self, request, obj=None):
        return ["roles", "display_roles"]


# Register the admin class
admin.site.register(Task, TaskAdmin)
