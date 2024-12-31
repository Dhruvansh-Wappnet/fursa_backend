from __future__ import annotations

from django.contrib import admin

from apps.achievement.models import Achievement


# Register your models here.
class AchievementAdmin(admin.ModelAdmin):
    list_display = ("title", "description", "achieved_date")
    search_fields = ("title", "description")
    list_filter = ("achieved_date",)
    ordering = ("-achieved_date",)


admin.site.register(Achievement, AchievementAdmin)
