from __future__ import annotations

from django.contrib import admin
from django.http import JsonResponse
from django.urls import path
from django.urls import reverse
from django.utils.html import format_html

from .constants import OrganizationStatusChoices
from .models import OrganizationDocument
from .models import OrganizationProfile
from apps.authentication.tasks import send_dynamic_email


class OrganizationDocumentInline(admin.TabularInline):
    """
    Inline admin for OrganizationDocument inside OrganizationProfile.
    """

    model = OrganizationDocument
    extra = 1
    readonly_fields = ("uploaded_at",)
    fields = ("document",)


# class OrganizationProfileAdminForm(forms.ModelForm):
#     """
#     Custom form to override the label of the 'field' field to 'Sector'.
#     """

#     class Meta:
#         model = OrganizationProfile
#         fields = "__all__"
#         labels = {
#             "field": "Sector",  # Rename 'field' to 'Sector' in the admin UI
#         }


@admin.register(OrganizationProfile)
class OrganizationProfileAdmin(admin.ModelAdmin):
    """
    Admin configuration for OrganizationProfile model with approve/reject functionality.
    """

    # form = OrganizationProfileAdminForm  # Use the custom form

    list_display = (
        "user",
        "company_name",
        "nickname",
        "_organizer_type",
        "organization_status",
        "action_buttons",
    )
    list_filter = ("_organizer_type", "organization_status")
    search_fields = (
        "user__email",
        "company_name",
        "nickname",
        "registration_number",
        "license_number",
    )
    ordering = ("company_name",)
    inlines = [OrganizationDocumentInline]

    fieldsets = (
        (
            "Basic Information",
            {"fields": ("user", "company_name", "sector", "nickname")},
        ),  # Keep 'field' as the model field name
        (
            "Registration Details",
            {
                "fields": (
                    "_organizer_type",
                    "registration_number",
                )
            },
        ),
        ("Approval Status", {"fields": ("organization_status", "rejection_reason")}),
    )

    def action_buttons(self, obj):
        if obj.organization_status == OrganizationStatusChoices.PENDING:
            approve_url = reverse("admin:approve_profile", args=[obj.id])
            reject_url = reverse("admin:reject_profile", args=[obj.id])
            return format_html(
                '<button type="button" class="verify" data-approve-url="{}" data-reject-url="{}">Verify</button>',
                approve_url,
                reject_url,
            )
        return format_html("<strong>{}</strong>", obj.organization_status.capitalize())

    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path(
                "approve/<int:profile_id>/",
                self.admin_site.admin_view(self.approve_profile),
                name="approve_profile",
            ),
            path(
                "reject/<int:profile_id>/",
                self.admin_site.admin_view(self.reject_profile),
                name="reject_profile",
            ),
        ]
        return custom_urls + urls

    def approve_profile(self, request, profile_id):
        """Approve organization profile"""
        profile = OrganizationProfile.objects.get(id=profile_id)
        profile.organization_status = OrganizationStatusChoices.APPROVED
        profile.rejection_reason = None
        profile.save()

        organization_name = profile.company_name or "organization profile"

        context = {
            "user": profile.user,
            "organization_name": organization_name,
        }

        # Only use dynamic email
        send_dynamic_email("organization_profile_approval", profile.user, context)

        return JsonResponse({"success": True, "message": "Profile approved successfully."})

    def reject_profile(self, request, profile_id):
        """Reject organization profile"""
        if request.method == "POST":
            rejection_reason = request.POST.get("reason", "").strip()
            if not rejection_reason:
                return JsonResponse({"error": "Rejection reason is required."}, status=400)

            profile = OrganizationProfile.objects.get(id=profile_id)
            profile.organization_status = OrganizationStatusChoices.REJECTED
            profile.rejection_reason = rejection_reason
            profile.save()

            organization_name = profile.company_name or "your organization profile"

            context = {
                "user": profile.user,
                "organization_name": organization_name,
                "rejection_reason": rejection_reason,
            }

            # Only use dynamic email
            send_dynamic_email("organization_profile_rejection", profile.user, context)

            return JsonResponse({"success": True, "message": "Profile rejected successfully."})

        return JsonResponse({"error": "Invalid request"}, status=400)

    def has_delete_permission(self, request, obj=None):
        # Disallow deletion from admin
        return False

    class Media:
        js = ("admin/js/approve_reject.js",)
