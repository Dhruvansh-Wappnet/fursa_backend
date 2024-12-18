from django.contrib import admin
from apps.volunteerprofile.models import Volunteer


@admin.register(Volunteer)
class VolunteerAdmin(admin.ModelAdmin):
    list_display = (
        "user_email",
        "volunteer_role",
        "total_volunteer_hours",
        "completed_workshops",
    )
    search_fields = ("user__email", "volunteer_role")
    list_filter = ("volunteer_role",)
    ordering = ("user__email",)
    fieldsets = (
        (None, {"fields": ("user", "volunteer_role")}),
        ("Statistics", {"fields": ("total_volunteer_hours", "completed_workshops")}),
    )
    readonly_fields = ("user",)

    def user_email(self, obj):
        return obj.user.email

    user_email.short_description = "User Email"
