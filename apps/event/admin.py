from __future__ import annotations

from django.contrib import admin
from django.utils.html import format_html

from .models import Opportunity
from .models import OpportunityImage


class OpportunityImageInline(admin.TabularInline):
    model = OpportunityImage
    extra = 1
    fields = (
        # "title",
        "image_preview",
    )  # Use custom method to display the image as a preview
    readonly_fields = ("title", "image_preview")  # Make the image preview readonly

    def image_preview(self, obj):
        # Display the image in admin with a fixed size
        return format_html('<img src="{}" width="100" height="100" />', obj.image.url)

    image_preview.short_description = "Image Preview"


class OpportunityAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "organizer",
        "event_status",
        "start_datetime",
        "end_datetime",
        "volunteers_needed",
        "is_published",
        "publish_datetime",
        "display_tags",
        "display_sponsors",
    )
    list_filter = (
        "event_status",
        "is_published",
        "organizer",
        "event_type",
        "start_datetime",
        "end_datetime",
    )
    search_fields = ("title", "organizer__name", "skills_required", "causes")
    raw_id_fields = ("organizer",)
    inlines = [OpportunityImageInline]
    fieldsets = (
        (
            None,
            {
                "fields": (
                    "title",
                    "description",
                    "event_type",
                    "event_status",
                    "start_datetime",
                    "end_datetime",
                    "location",
                    "qr_code",
                    "max_attendees",
                    "min_attendees",
                    "registration_deadline",
                    "event_instructions",
                )
            },
        ),
        ("Tags & Sponsors", {"fields": ("tags", "sponsors")}),
        (
            "Publish Info",
            {"fields": ("is_published", "publish_datetime", "high_visibility")},
        ),
        (
            "Additional Details",
            {
                "fields": (
                    "skills_required",
                    "pre_plan",
                    "volunteering_time",
                    "volunteers_needed",
                    "causes",
                )
            },
        ),
    )

    def display_tags(self, obj):
        return format_html(", ".join([tag.name for tag in obj.tags.all()]))

    display_tags.short_description = "Tags"

    def display_sponsors(self, obj):
        return format_html(", ".join([sponsor.name for sponsor in obj.sponsors.all()]))

    display_sponsors.short_description = "Sponsors"


class OpportunityImageAdmin(admin.ModelAdmin):
    list_display = ("opportunity", "title", "image_preview")
    search_fields = ("title",)
    list_filter = ("opportunity",)

    def image_preview(self, obj):
        return format_html('<img src="{}" width="100" height="100"/>', obj.image.url)

    image_preview.short_description = "Image Preview"


# Register models in the admin site
admin.site.register(Opportunity, OpportunityAdmin)
admin.site.register(OpportunityImage, OpportunityImageAdmin)
