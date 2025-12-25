# from __future__ import annotations
# from django.contrib import admin
# from django.utils.html import format_html
# from .models import VolunteerProfile
# @admin.register(VolunteerProfile)
# class VolunteerProfileAdmin(admin.ModelAdmin):
#     """
#     Admin configuration for the VolunteerProfile model.
#     """
#     list_display = (
#         "user",
#         "nickname",
#         "organization",
#         "gender",
#         "is_public",
#         "is_verified",
#         "qr_code_preview",
#     )
#     list_filter = ("gender", "is_public", "is_verified", "organization")
#     search_fields = (
# "user__email", "user__username", "nickname", "organization__company_name"
#     )
#     readonly_fields = ("uuid", "qr_code_preview")  # QR Code should not be editable
#     fieldsets = (
#         (
#             "Basic Information",
#             {"fields": ("user", "organization", "nickname", "gender", "uuid")},
#         ),
#         ("Profile Details", {"fields": ("occupation", "experience", "health_concerns")}),
#         ("Verification & Privacy", {"fields": ("is_public", "is_verified")}),
#         ("QR Code", {"fields": ("qr_code_preview",)}),
#     )
#     def qr_code_preview(self, obj):
#         """Display QR code image preview in the admin panel."""
#         if obj.qr_code:
#             return format_html('<img src="{}" width="100" height="100" />', obj.qr_code.url)
#         return "No QR Code"
#     qr_code_preview.short_description = "QR Code Preview"
from __future__ import annotations

from django import forms
from django.contrib import admin
from django.utils.html import format_html

from .models import VolunteerProfile

# from .models import Badge


class VolunteerProfileAdminForm(forms.ModelForm):
    """
    Custom form to handle the 'Clear' action for qr_code field with explicit intent.
    """

    clear_qr_code = forms.BooleanField(
        required=False,
        initial=False,
        widget=forms.HiddenInput(),  # Hidden field to track intent
    )

    class Meta:
        model = VolunteerProfile
        fields = "__all__"

    def clean(self):
        cleaned_data = super().clean()
        # If qr_code is cleared and was previously set, set the clear_qr_code flag
        if "qr_code" in self.changed_data and not cleaned_data.get("qr_code"):
            cleaned_data["clear_qr_code"] = True
        return cleaned_data


# @admin.register(Badge)
# class BadgeAdmin(admin.ModelAdmin):
#     list_display = ("name", "min_hours", "max_hours", "priority")
#     list_filter = ("min_hours",)
#     search_fields = ("name", "description")
#     ordering = ("-priority", "-min_hours")


@admin.register(VolunteerProfile)
class VolunteerProfileAdmin(admin.ModelAdmin):
    """
    Admin configuration for the VolunteerProfile model.
    """

    form = VolunteerProfileAdminForm  # Use custom form

    list_display = (
        "user",
        "nickname",
        "organization",
        "_gender",
        "is_public",
        "is_verified",
        "qr_code_preview",
        "current_rank",
        "current_year_hours",
        "total_volunteer_hours",
    )
    list_filter = ("_gender", "is_public", "is_verified", "organization", "current_badge")
    search_fields = (
        "user__email",
        "user__username",
        "nickname",
        "organization__company_name",
        "occupation",
    )
    readonly_fields = (
        "uuid",
        "qr_code_preview",
        "user_civil_id",
    )  # Keep uuid and preview read-only
    raw_id_fields = ("user", "organization", "current_badge")

    fieldsets = (
        (
            "Basic Information",
            {
                "fields": (
                    "user",
                    "organization",
                    "nickname",
                    "_gender",
                    "uuid",
                    "user_civil_id",
                )
            },
        ),
        ("Profile Details", {"fields": ("occupation", "experience", "health_concerns")}),
        ("Verification & Privacy", {"fields": ("is_public", "is_verified")}),
        ("QR Code", {"fields": ("qr_code", "qr_code_preview")}),  # qr_code is editable
    )

    def user_civil_id(self, obj):
        return obj.user.civil_id if obj.user else "-"

    user_civil_id.short_description = "Civil ID"

    def qr_code_preview(self, obj):
        """Display QR code image preview in the admin panel."""
        if obj.qr_code:
            return format_html('<img src="{}" width="100" height="100" />', obj.qr_code.url)
        return "No QR Code"

    qr_code_preview.short_description = "QR Code Preview"

    def save_model(self, request, obj, form, change):
        """
        Override save_model to enforce clearing the qr_code field.
        """
        clear_qr_code = form.cleaned_data.get("clear_qr_code", False)

        if change and clear_qr_code:
            # Step 1: Delete the existing file and set qr_code to None
            if obj.qr_code:
                obj.qr_code.delete(save=False)  # Delete the file from storage
                obj.qr_code = None
            # Step 2: Save other fields to persist any changes (excluding qr_code)
            other_fields = [
                field.name
                for field in obj._meta.concrete_fields
                if field.name not in ["qr_code", "id"]
            ]
            obj.save(update_fields=other_fields)
            # Step 3: Force qr_code to None with a direct database update
            VolunteerProfile.objects.filter(pk=obj.pk).update(qr_code=None)
        else:
            # Normal save behavior, including potential QR code regeneration
            super().save_model(request, obj, form, change)

    def has_delete_permission(self, request, obj=...):
        return False
