from __future__ import annotations

from django.contrib import admin
from django.utils.html import format_html

from .models import ContactAttachment
from .models import ContactFormSubmission


# Custom admin for ContactAttachment to show file details
class ContactAttachmentAdmin(admin.ModelAdmin):
    list_display = ("file_name", "contact_form", "created_at")
    search_fields = (
        "file",
        "contact_form__user__email",
    )  # Allow search by file name and user's email

    def file_name(self, obj):
        return format_html('<a href="{}">{}</a>', obj.file.url, obj.file.name)

    file_name.admin_order_field = "file"
    file_name.short_description = "File"


# Custom admin for ContactFormSubmission to show user email and message
class ContactFormSubmissionAdmin(admin.ModelAdmin):
    list_display = ("user_email", "message", "created_at")
    search_fields = (
        "user__email",
        "message",
    )  # Allow search by user's email and message content
    list_filter = ("created_at",)

    def user_email(self, obj):
        return obj.user.email

    user_email.admin_order_field = "user__email"
    user_email.short_description = "User Email"


# Register the models with the customized admin views
admin.site.register(ContactFormSubmission, ContactFormSubmissionAdmin)
admin.site.register(ContactAttachment, ContactAttachmentAdmin)
