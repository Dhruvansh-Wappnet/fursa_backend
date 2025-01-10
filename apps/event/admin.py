from __future__ import annotations

from django.contrib import admin
from django.utils.safestring import mark_safe

from .models import Opportunity
from .models import OpportunityImage
from .models import Workshop
from .models import WorkshopImage
from .models import WorkshopInstructor


class TagInline(admin.TabularInline):
    model = Opportunity.tags.through  # Explicitly reference the through model
    extra = 1
    fields = ("tag",)  # We only need the field to reference the tag
    verbose_name = "Tag"
    verbose_name_plural = "Tags"

    def tag(self, obj):
        return obj.tag.name  # Access the 'name' field of the related 'Tag' model

    tag.short_description = "Tag Name"

    def description(self, obj):
        return obj.tag.description  # Access the 'description' field of the related 'Tag' model

    description.short_description = "Tag Description"


class SponsorInline(admin.TabularInline):
    model = Opportunity.sponsors.through  # Explicitly reference the through model
    extra = 1
    fields = ("sponsor",)  # We only need the field to reference the sponsor
    verbose_name = "Sponsor"
    verbose_name_plural = "Sponsors"

    def sponsor(self, obj):
        return obj.sponsor.name  # Access the 'name' field of the related 'Sponsor' model

    sponsor.short_description = "Sponsor Name"

    def description(self, obj):
        return (
            obj.sponsor.description
        )  # Access the 'description' field of the related 'Sponsor' model

    description.short_description = "Sponsor Description"

    def logo(self, obj):
        if obj.sponsor.logo:
            return mark_safe(
                f'<img src="{obj.sponsor.logo.url}" width="100" />'
            )  # Display logo as an image thumbnail
        return "No logo"

    logo.short_description = "Sponsor Logo"

    def website(self, obj):
        return obj.sponsor.website  # Access the 'website' field of the related 'Sponsor' model

    website.short_description = "Sponsor Website"


class OpportunityImageInline(admin.StackedInline):
    model = OpportunityImage
    extra = 1
    fields = ("image_thumbnail", "title", "image")
    readonly_fields = ("image_thumbnail",)
    verbose_name = "Image"
    verbose_name_plural = "Images"

    def image_thumbnail(self, obj):
        if obj.image:
            return mark_safe(f'<img src="{obj.image.url}" width="100" />')
        return "No image"

    image_thumbnail.short_description = "Image Thumbnail"


class OpportunityAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "event_type",
        "event_status",
        "start_datetime",
        "end_datetime",
        "location",
        "is_published",
        "high_visibility",
        "publish_datetime",
    )
    search_fields = ("title", "event_type", "event_status", "location")
    list_filter = ("event_type", "event_status", "is_published", "high_visibility")
    readonly_fields = ("organizer",)
    fields = (
        "organizer",
        "title",
        "description",
        "event_type",
        "event_status",
        "start_datetime",
        "end_datetime",
        "location",
        # "qr_code",
        "max_attendees",
        "min_attendees",
        "registration_deadline",
        "event_instructions",
        # "tags",
        # "sponsors",
        "skills_required",
        "pre_plan",
        "volunteering_time",
        "volunteers_needed",
        "causes",
        "is_published",
        "publish_datetime",
        "high_visibility",
    )

    inlines = [OpportunityImageInline, TagInline, SponsorInline]

    def save_model(self, request, obj, form, change):
        obj.save()

    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        return queryset.prefetch_related("opportunity_images")


admin.site.register(Opportunity, OpportunityAdmin)


class TagInline(admin.TabularInline):
    model = Workshop.tags.through  # Explicitly reference the through model
    extra = 1
    fields = ("tag",)  # We only need the field to reference the tag
    verbose_name = "Tag"
    verbose_name_plural = "Tags"

    def tag(self, obj):
        return obj.tag.name  # Access the 'name' field of the related 'Tag' model

    tag.short_description = "Tag Name"

    def description(self, obj):
        return obj.tag.description  # Access the 'description' field of the related 'Tag' model

    description.short_description = "Tag Description"


class SponsorInline(admin.TabularInline):
    model = Workshop.sponsors.through  # Explicitly reference the through model
    extra = 1
    fields = ("sponsor",)  # We only need the field to reference the sponsor
    verbose_name = "Sponsor"
    verbose_name_plural = "Sponsors"

    def sponsor(self, obj):
        return obj.sponsor.name  # Access the 'name' field of the related 'Sponsor' model

    sponsor.short_description = "Sponsor Name"

    def description(self, obj):
        return (
            obj.sponsor.description
        )  # Access the 'description' field of the related 'Sponsor' model

    description.short_description = "Sponsor Description"

    def logo(self, obj):
        if obj.sponsor.logo:
            return mark_safe(
                f'<img src="{obj.sponsor.logo.url}" width="100" />'
            )  # Display logo as an image thumbnail
        return "No logo"

    logo.short_description = "Sponsor Logo"

    def website(self, obj):
        return obj.sponsor.website  # Access the 'website' field of the related 'Sponsor' model

    website.short_description = "Sponsor Website"


class WorkshopImageInline(admin.StackedInline):
    model = WorkshopImage
    extra = 1
    fields = ("image_thumbnail", "title", "image", "file")
    readonly_fields = ("image_thumbnail",)
    verbose_name = "Image/File"
    verbose_name_plural = "Images/Files"

    def image_thumbnail(self, obj):
        if obj.image:
            return mark_safe(f'<img src="{obj.image.url}" width="100" />')
        return "No image"

    image_thumbnail.short_description = "Image Thumbnail"


class WorkshopInstructorInline(admin.StackedInline):
    model = WorkshopInstructor
    extra = 1
    fields = ("profile_picture_thumbnail", "name", "qualifications", "profile_picture")
    readonly_fields = ("profile_picture_thumbnail",)
    verbose_name = "Instructor"
    verbose_name_plural = "Instructors"

    def profile_picture_thumbnail(self, obj):
        if obj.profile_picture:
            return mark_safe(f'<img src="{obj.profile_picture.url}" width="100" />')
        return "No picture"

    profile_picture_thumbnail.short_description = "Instructor Profile Picture"


class WorkshopAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "workshop_type",
        "workshop_format",
        "event_status",
        "start_datetime",
        "end_datetime",
        "location",
        "is_published",
        "publish_datetime",
    )
    search_fields = ("title", "workshop_type", "workshop_format", "location")
    list_filter = ("workshop_type", "workshop_format", "is_published")
    readonly_fields = ("organizer",)
    fields = (
        "organizer",
        "title",
        "description",
        "workshop_type",
        "workshop_format",
        "event_status",
        "start_datetime",
        "end_datetime",
        "location",
        # "qr_code",
        "max_attendees",
        "min_attendees",
        "registration_deadline",
        "event_instructions",
        # "tags",
        # "sponsors",
        "is_published",
        "publish_datetime",
        "insurance_price",
        "prerequisites_health_conditions",
        "files_upload",
    )

    inlines = [WorkshopInstructorInline, WorkshopImageInline, TagInline, SponsorInline]

    def save_model(self, request, obj, form, change):
        obj.save()

    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        return queryset.prefetch_related("workshop_instructors", "workshop_images")


admin.site.register(Workshop, WorkshopAdmin)
