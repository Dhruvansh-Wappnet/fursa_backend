from __future__ import annotations

from django.contrib import admin

from .models import ForbiddenWord


# Register your models here.
@admin.register(ForbiddenWord)
class ForbiddenWordAdmin(admin.ModelAdmin):
    list_display = ("word_en", "word_ar", "created_at", "updated_at")
    search_fields = ("word_en", "word_ar")
    list_filter = ("created_at", "updated_at")
    ordering = ("-created_at",)
