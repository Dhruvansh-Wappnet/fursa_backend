from __future__ import annotations

from django.contrib import admin
from django.urls import reverse
from django.utils.html import format_html

from apps.collaboration.models import Organization
from apps.collaboration.models import Task
from apps.collaboration.models import Team
from apps.collaboration.models import TeamMember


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


class TeamMemberInline(admin.TabularInline):
    model = TeamMember
    extra = 1
    autocomplete_fields = ["user"]
    fields = ["user", "role"]
    show_change_link = True


@admin.register(Team)
class TeamAdmin(admin.ModelAdmin):
    list_display = [
        "name",
        "organization_link",
        "leader_link",
        "member_count",
        "created_at",
        # "is_active",
    ]
    list_filter = ["organization", "created_at"]
    search_fields = ["name", "description", "organization__name", "leader__email"]
    autocomplete_fields = ["organization", "leader"]
    readonly_fields = ["created_at", "updated_at"]
    inlines = [TeamMemberInline]

    fieldsets = (
        ("Basic Information", {"fields": ("name", "organization", "description")}),
        ("Leadership", {"fields": ("leader",)}),
        (
            "Status & Timestamps",
            {
                "fields": ("created_at", "updated_at"),
                "classes": ("collapse",),
            },
        ),
    )

    def organization_link(self, obj):
        if obj.organization:
            url = reverse(
                "admin:collaboration_organization_change", args=[obj.organization.id]
            )
            return format_html('<a href="{}">{}</a>', url, obj.organization.name)
        return "-"

    organization_link.short_description = "Organization"
    organization_link.admin_order_field = "organization__name"

    def leader_link(self, obj):
        if obj.leader:
            url = reverse("admin:authentication_customuser_change", args=[obj.leader.id])
            return format_html('<a href="{}">{}</a>', url, obj.leader.email)
        return "-"

    leader_link.short_description = "Leader"
    leader_link.admin_order_field = "leader__email"

    def member_count(self, obj):
        return obj.members.count()

    member_count.short_description = "Members"

    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        queryset = queryset.prefetch_related("members")
        queryset = queryset.select_related("organization", "leader")
        return queryset


@admin.register(TeamMember)
class TeamMemberAdmin(admin.ModelAdmin):
    list_display = [
        "user_email",
        "team_name",
        "role",
        "organization_name",
        "created_at",
        # "is_active",
    ]
    list_filter = ["team__organization", "role", "created_at"]
    search_fields = ["user__email", "team__name", "role", "team__organization__name"]
    autocomplete_fields = ["user", "team"]
    readonly_fields = ["created_at", "updated_at"]

    fieldsets = (
        ("Membership Information", {"fields": ("user", "team", "role")}),
        (
            "Status & Timestamps",
            {
                "fields": ("created_at", "updated_at"),
                "classes": ("collapse",),
            },
        ),
    )

    def user_email(self, obj):
        return obj.user.email

    user_email.short_description = "User Email"
    user_email.admin_order_field = "user__email"

    def team_name(self, obj):
        return obj.team.name

    team_name.short_description = "Team"
    team_name.admin_order_field = "team__name"

    def organization_name(self, obj):
        return obj.team.organization.name

    organization_name.short_description = "Organization"
    organization_name.admin_order_field = "team__organization__name"

    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        queryset = queryset.select_related("user", "team", "team__organization")
        return queryset


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = [
        "title",
        "status",
        "priority",
        "assignee",
        "team",
        "due_date",
        "created_by",
    ]
    list_filter = ["status", "priority", "team", "created_at"]
    search_fields = ["title", "description", "assignee__username", "team__name"]
    raw_id_fields = ["assignee", "team", "created_by"]
    date_hierarchy = "created_at"
    readonly_fields = ["created_at", "updated_at"]
