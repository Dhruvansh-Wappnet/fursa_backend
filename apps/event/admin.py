from __future__ import annotations

from django.contrib import admin

from .models import Event


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "event_type",
        "event_status",
        "created_by",
        "start_datetime",
        "end_datetime",
        "location",
        "max_attendees",
        "registration_deadline",
    )
    search_fields = ("title", "description", "event_type", "event_status")
    list_filter = ("event_type", "event_status")
    readonly_fields = ("created_by",)
    filter_horizontal = ("tags", "sponsors")

    def get_queryset(self, request):
        # Limit the queryset to the events created by the logged-in user
        queryset = super().get_queryset(request)
        if request.user.is_authenticated:
            return queryset.filter(created_by=request.user)
        return queryset
