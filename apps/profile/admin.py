from __future__ import annotations

from django.contrib import admin

from .models import Achievement
from .models import Interest
from .models import Skill
from .models import Volunteer


@admin.register(Volunteer)
class VolunteerAdmin(admin.ModelAdmin):
    list_display = (
        "user_email",
        "volunteer_role",
        "total_volunteer_hours",
        "completed_workshops",
    )
    search_fields = (
        "user__email",
        "volunteer_role",
        # "achievements__title",
        # "skills__name",
        # "interests__name",
    )
    list_filter = ("volunteer_role", "achievements", "skills", "interests")
    ordering = ("user__email",)
    fieldsets = (
        (None, {"fields": ("user", "volunteer_role")}),
        ("Statistics", {"fields": ("total_volunteer_hours", "completed_workshops")}),
        ("Achievements", {"fields": ("achievements",)}),
        ("Skills", {"fields": ("skills",)}),
        ("Interests", {"fields": ("interests",)}),
    )
    autocomplete_fields = ["user", "achievements", "skills", "interests"]

    readonly_fields = ("achievements_detail", "skills_detail", "interests_detail")

    def user_email(self, obj):
        return obj.user.email

    user_email.short_description = "User Email"

    def achievements_display(self, obj):
        return ", ".join([achievement.title for achievement in obj.achievements.all()])

    achievements_display.short_description = "Achievements"

    def skills_display(self, obj):
        return ", ".join([skill.name for skill in obj.skills.all()])

    skills_display.short_description = "Skills"

    def interests_display(self, obj):
        return ", ".join([interest.name for interest in obj.interests.all()])

    interests_display.short_description = "Interests"

    # Detailed information methods to display in the form view
    def achievements_detail(self, obj):
        return "\n".join(
            [
                f"{achievement.title}: {achievement.description}"
                for achievement in obj.achievements.all()
            ]
        )

    achievements_detail.short_description = "Achievement Details"

    def skills_detail(self, obj):
        return "\n".join([f"{skill.name}: {skill.description}" for skill in obj.skills.all()])

    skills_detail.short_description = "Skill Details"

    def interests_detail(self, obj):
        return "\n".join(
            [f"{interest.name}: {interest.description}" for interest in obj.interests.all()]
        )

    interests_detail.short_description = "Interest Details"


@admin.register(Achievement)
class AchievementAdmin(admin.ModelAdmin):
    list_display = ("title", "description", "achieved_date", "created_at", "updated_at")
    search_fields = ("title", "description")
    list_filter = ("achieved_date", "created_at")
    ordering = ("-achieved_date", "title")
    fieldsets = (
        (None, {"fields": ("title", "description")}),
        ("Dates", {"fields": ("achieved_date",)}),
    )
    date_hierarchy = "achieved_date"


@admin.register(Skill)
class SkillAdmin(admin.ModelAdmin):
    list_display = ("name", "description", "created_at", "updated_at")
    search_fields = ("name", "description")
    ordering = ("name",)
    fieldsets = ((None, {"fields": ("name", "description")}),)


@admin.register(Interest)
class InterestAdmin(admin.ModelAdmin):
    list_display = ("name", "description", "created_at", "updated_at")
    search_fields = ("name", "description")
    ordering = ("name",)
    fieldsets = ((None, {"fields": ("name", "description")}),)
