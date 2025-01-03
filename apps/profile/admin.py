# from __future__ import annotations
# from django.contrib import admin
# from .models import Volunteer
# @admin.register(Volunteer)
# class VolunteerAdmin(admin.ModelAdmin):
#     list_display = (
#         "user_email",
#         "volunteer_role",
#         "total_volunteer_hours",
#         "attended_workshops",
#     )
#     search_fields = (
#         "user__email",
#         "volunteer_role",
#     )
#     list_filter = ("volunteer_role",)
#     ordering = ("user__email",)
#     fieldsets = (
#         (None, {"fields": ("user", "volunteer_role")}),
#         ("Statistics", {"fields": ("total_volunteer_hours", "attended_workshops")}),
#         # ("Achievements", {"fields": ("achievements",)}),
#         # ("Skills", {"fields": ("skills",)}),
#         # ("Interests", {"fields": ("interests",)}),
#     )
#     autocomplete_fields = [
#         "user",
#     ]
#     # readonly_fields = ("achievements_detail", "skills_detail", "interests_detail")
#     def user_email(self, obj):
#         return obj.user.email
#     user_email.short_description = "User Email"
#     # def achievements_display(self, obj):
#     #     return ", ".join([achievement.title for achievement in obj.achievements.all()])
#     # achievements_display.short_description = "Achievements"
#     # def skills_display(self, obj):
#     #     return ", ".join([skill.name for skill in obj.skills.all()])
#     # skills_display.short_description = "Skills"
#     # def interests_display(self, obj):
#     #     return ", ".join([interest.name for interest in obj.interests.all()])
#     # interests_display.short_description = "Interests"
#     # # Detailed information methods to display in the form view
#     # def achievements_detail(self, obj):
#     #     return "\n".join(
#     #         [
#     #             f"{achievement.title}: {achievement.description}"
#     #             for achievement in obj.achievements.all()
#     #         ]
#     #     )
#     # achievements_detail.short_description = "Achievement Details"
#     # def skills_detail(self, obj):
#     #     return "\n".join(
#     #         [f"{skill.name}: {skill.description}" for skill in obj.skills.all()]
#     #     )
#     # skills_detail.short_description = "Skill Details"
#     # def interests_detail(self, obj):
#     #     return "\n".join(
#     #         [
#     #             f"{interest.name}: {interest.description}"
#     #             for interest in obj.interests.all()
#     #         ]
#     #     )
#     # interests_detail.short_description = "Interest Details"
from __future__ import annotations

from django.contrib import admin
from django.utils.html import format_html

from .models import Volunteer
from .models import VolunteerAchievement
from .models import VolunteerRegistration
from .models import VolunteerYearlyHour


class VolunteerAdmin(admin.ModelAdmin):
    list_display = (
        "user_email",
        "volunteer_role",
        "nickname",
        "gender",
        "total_volunteer_hours",
        "attended_workshops",
        "total_opportunities_participated",
        "total_offered_services",
        "occupation",
        "experience_field",
    )
    list_filter = ("gender", "occupation", "experience_field")
    search_fields = ("user__email", "nickname", "volunteer_role")
    readonly_fields = ("user_email", "qr_code_display")

    def user_email(self, obj):
        return obj.user.email

    user_email.short_description = "User Email"

    def qr_code_display(self, obj):
        if obj.qr_code:
            return format_html('<img src="{}" width="100" height="100" />', obj.qr_code.url)
        return "No QR Code"

    qr_code_display.short_description = "QR Code"

    def save_model(self, request, obj, form, change):
        # Custom save logic can be added here if needed
        super().save_model(request, obj, form, change)


class VolunteerRegistrationAdmin(admin.ModelAdmin):
    list_display = ("volunteer_email", "opportunity_title", "role")
    search_fields = ("volunteer__user__email", "opportunity__title")
    list_filter = ("opportunity", "role")
    raw_id_fields = ("volunteer", "opportunity", "role")

    def volunteer_email(self, obj):
        return obj.volunteer.user.email

    volunteer_email.short_description = "Volunteer Email"

    def opportunity_title(self, obj):
        return obj.opportunity.title if obj.opportunity else None

    opportunity_title.short_description = "Opportunity Title"

    # def workshop_title(self, obj):
    #     return obj.workshop.title if obj.workshop else None

    # workshop_title.short_description = "Workshop Title"


class VolunteerAchievementAdmin(admin.ModelAdmin):
    list_display = ("volunteer_email", "achievement_title", "date_achieved")
    search_fields = ("volunteer__user__email", "achievement__title")
    list_filter = ("achievement__achieved_date",)

    def volunteer_email(self, obj):
        return obj.volunteer.user.email

    volunteer_email.short_description = "Volunteer Email"

    def achievement_title(self, obj):
        return obj.achievement.title

    achievement_title.short_description = "Achievement Title"

    def date_achieved(self, obj):
        return obj.achievement.achieved_date

    date_achieved.short_description = "Date Achieved"


@admin.register(VolunteerYearlyHour)
class VolunteerYearlyHourAdmin(admin.ModelAdmin):
    list_display = ("volunteer", "year", "hours_worked")
    list_filter = ("year",)
    search_fields = ("volunteer__user__email",)
    ordering = ("year", "volunteer__user__email")
    autocomplete_fields = ("volunteer",)

    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        return queryset.select_related("volunteer", "volunteer__user")

    def volunteer_email(self, obj):
        return obj.volunteer.user.email

    volunteer_email.short_description = "Volunteer Email"


# Register models in the admin site

admin.site.register(Volunteer, VolunteerAdmin)
admin.site.register(VolunteerRegistration, VolunteerRegistrationAdmin)
admin.site.register(VolunteerAchievement, VolunteerAchievementAdmin)
