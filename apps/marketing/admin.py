from __future__ import annotations

from django.contrib import admin

from .models import Sponsor
from .models import Tag


@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    list_display = ["id", "name", "description"]
    search_fields = ["name"]
    list_filter = ["name"]


@admin.register(Sponsor)
class SponsorAdmin(admin.ModelAdmin):
    list_display = ["id", "name", "description", "website"]
    search_fields = ["name", "website"]
    list_filter = ["name", "website"]
