from __future__ import annotations

from django.contrib import admin

from .models import ContactAttachment
from .models import ContactFormSubmission


class ContactAttachmentInline(admin.StackedInline):
    """
    Inline display for attachments in Contact Form Submissions.
    """

    model = ContactAttachment
    extra = 1  # Extra empty forms for adding new attachments
    fields = ("file", "uploaded_at_display")
    readonly_fields = ("uploaded_at_display",)

    def uploaded_at_display(self, obj):
        return obj.created_at.strftime("%Y-%m-%d %H:%M:%S")

    uploaded_at_display.short_description = "Uploaded At"


class ContactFormSubmissionAdmin(admin.ModelAdmin):
    """
    Admin configuration for managing Contact Form Submissions.
    """

    list_display = ("user_display", "message_snippet", "created_at", "updated_at")
    list_filter = ("created_at", "updated_at")
    search_fields = ("user__email", "message")
    readonly_fields = ("created_at", "updated_at")
    inlines = [ContactAttachmentInline]

    def user_display(self, obj):
        return f"{obj.user.get_full_name()} ({obj.user.email})"

    user_display.short_description = "User"

    def message_snippet(self, obj):
        return obj.message[:75] + "..." if len(obj.message) > 75 else obj.message

    message_snippet.short_description = "Message Snippet"


admin.site.register(ContactFormSubmission, ContactFormSubmissionAdmin)
