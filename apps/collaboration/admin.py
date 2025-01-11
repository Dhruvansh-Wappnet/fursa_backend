from __future__ import annotations

from django.contrib import admin
from django.urls import reverse  # noqa
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _

from apps.collaboration.models import Organization
from apps.collaboration.models import Role
from apps.collaboration.models import Task
from apps.event.models import Opportunity
from apps.profile.models import VolunteerRegistration  # noqa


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
    readonly_fields = ("creator",)  # "total_opportunities", "volunteer_list_html"
    inlines = [OpportunityInline]

    fieldsets = (
        (None, {"fields": ("name", "org_type", "creator")}),
        ("Contact Information", {"fields": ("email", "phone_number", "website")}),
        (
            "Address Information",
            {"fields": ("address", "country", "state", "city", "postal_code")},
        ),
        ("Additional Information", {"fields": ("about",)}),
        # ("Statistics", {"fields": ("total_opportunities", "volunteer_list_html")}),
    )

    # def total_opportunities(self, obj):
    #     """Count the total organized events by the organization."""
    #     return Opportunity.objects.filter(organizer=obj).count()

    # total_opportunities.short_description = "Total Organized Events"

    # def volunteer_count(self, obj):
    #     """Count unique volunteers registered for the organization's events."""
    #     return (
    #         VolunteerRegistration.objects.filter(opportunity__organizer=obj)
    #         .values("volunteer")
    #         .distinct()
    #         .count()
    #     )

    # volunteer_count.short_description = "Total Volunteers"

    # def volunteer_list_html(self, obj):
    #     """Display list of volunteers as an HTML formatted
    #        list with links to their details."""
    #     volunteers = (
    #         VolunteerRegistration.objects.filter(opportunity__organizer=obj)
    #         .select_related("volunteer")
    #         .values_list(
    #             "volunteer__id",
    #             "volunteer__user__first_name",
    #             "volunteer__user__last_name",
    #         )
    #         .distinct()
    #     )

    #     # Generate the HTML list with links to volunteer's admin detail page
    #     volunteer_links = [
    #         format_html(
    #             "<li><a href='{}'>{} {}</a></li>",
    #             reverse("admin:collaboration_volunteer_change", args=[volunteer_id]),
    #             volunteer_first_name,
    #             volunteer_last_name,
    #         )
    #         for volunteer_id, volunteer_first_name, volunteer_last_name in volunteers
    #     ]

    #     return format_html("<ul>{}</ul>", "".join(volunteer_links))

    # volunteer_list_html.short_description = "Registered Volunteers"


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
