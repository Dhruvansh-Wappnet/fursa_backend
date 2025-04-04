# faq/admin.py
from __future__ import annotations

from django.contrib import admin

from .models import FAQ


@admin.register(FAQ)
class FAQAdmin(admin.ModelAdmin):
    list_display = (
        "question_en",
        "question_ar",
        "is_deleted",
        "created_at",
        "updated_at",
        "deleted_at",
    )
    list_filter = ("is_deleted",)
    search_fields = ("question_en", "question_ar", "answer_en", "answer_ar")
    fields = (
        "question_en",
        "question_ar",
        "answer_en",
        "answer_ar",
        "is_deleted",
        "deleted_at",
    )
    ordering = ("-created_at",)
