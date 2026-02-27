from __future__ import annotations

from django import forms
from django.contrib import admin
from django.http import JsonResponse
from django.template.loader import render_to_string
from django.urls import path
from django.urls import reverse
from django.utils.html import format_html
from django.utils.html import strip_tags
from django.views.decorators.csrf import csrf_exempt

from .models import Sponsor
from apps.authentication.tasks import send_email_task
from apps.base.models import MasterChoice
from apps.email_template.models import EmailTemplate
from apps.email_template.utils import render_email_template_string
from apps.email_template.utils import render_email_template_with_base
from apps.organizationprofile.constants import OrganizationStatusChoices


class SponsorAdminForm(forms.ModelForm):
    """Custom form to remove icons from ForeignKey fields."""

    _sponsor_type = forms.ModelChoiceField(
        queryset=MasterChoice.objects.filter(choice_type__name="sponsor_type"),
        required=True,
        label="Sponsor type",
    )
    _org_type = forms.ModelChoiceField(
        queryset=MasterChoice.objects.filter(choice_type__name="org_type"),
        required=False,
        label="Entity Type",
    )
    _type_of_support = forms.ModelChoiceField(
        queryset=MasterChoice.objects.filter(choice_type__name="type_of_support"),
        required=True,
        label="Type of support",
    )

    class Meta:
        model = Sponsor
        fields = "__all__"


class SponsorAdmin(admin.ModelAdmin):
    form = SponsorAdminForm
    list_display = ("id", "org_name", "approval_status", "action_buttons")
    exclude = (
        "why_interested",
        "resources_expected",
    )
    readonly_fields = ("created_at", "updated_at")

    def action_buttons(self, obj):
        if obj.approval_status == OrganizationStatusChoices.PENDING:
            approve_url = reverse("admin:approve_sponsor", args=[obj.id])
            reject_url = reverse("admin:reject_sponsor", args=[obj.id])
            return format_html(
                '<button type="button" class="verify" data-approve-url="{}" data-reject-url="{}">Verify</button>',
                approve_url,
                reject_url,
            )
        return format_html("<strong>{}</strong>", obj.approval_status.capitalize())

    action_buttons.short_description = "Actions"

    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path(
                "approve/<int:sponsor_id>/",
                self.admin_site.admin_view(self.approve_sponsor),
                name="approve_sponsor",
            ),
            path(
                "reject/<int:sponsor_id>/",
                self.admin_site.admin_view(self.reject_sponsor),
                name="reject_sponsor",
            ),
        ]
        return custom_urls + urls

    def approve_sponsor(self, request, sponsor_id):
        """Approve sponsor"""
        sponsor = Sponsor.objects.get(id=sponsor_id)
        sponsor.approval_status = OrganizationStatusChoices.APPROVED
        sponsor.save()

        preferred_language = sponsor.preferred_language or "en"

        try:
            # Try to fetch dynamic template
            template = EmailTemplate.objects.get(
                name="sponsor_approval_email", language=preferred_language
            )

            context = {"sponsor": sponsor}
            subject = render_email_template_string(template.subject, context)
            html_message = render_email_template_with_base(
                template.content, context, language=preferred_language
            )
            plain_message = strip_tags(html_message)

        except EmailTemplate.DoesNotExist:
            # Fallback to hardcoded
            subject = "Sponsorship Approved"
            html_message = render_to_string(
                "sponsors/sponsor_approval_email.html",
                {
                    "sponsor": sponsor,
                    "language": preferred_language,
                    "is_rtl": preferred_language == "ar",
                },
            )
            plain_message = f"Dear {sponsor.person_name},\n\nYour sponsorship application has been approved.\n\nThank you for your support!"

        send_email_task.delay(
            subject=subject,
            plain_message=plain_message,
            recipient_list=[sponsor.email],
            html_message=html_message,
        )

        return JsonResponse({"success": True, "message": "Sponsor approved successfully."})

    @csrf_exempt
    def reject_sponsor(self, request, sponsor_id):
        """Reject sponsor"""
        if request.method == "POST":
            rejection_reason = request.POST.get("reason", "").strip()
            if not rejection_reason:
                return JsonResponse({"error": "Rejection reason is required."}, status=400)

            sponsor = Sponsor.objects.get(id=sponsor_id)
            sponsor.approval_status = OrganizationStatusChoices.REJECTED
            sponsor.save()

            preferred_language = sponsor.preferred_language or "en"

            try:
                template = EmailTemplate.objects.get(
                    name="sponsor_rejection_email", language=preferred_language
                )
                context = {"sponsor": sponsor, "rejection_reason": rejection_reason}
                subject = render_email_template_string(template.subject, context)
                html_message = render_email_template_with_base(
                    template.content, context, language=preferred_language
                )
                plain_message = strip_tags(html_message)

            except EmailTemplate.DoesNotExist:
                subject = "Sponsorship Rejected"
                html_message = render_to_string(
                    "sponsors/sponsor_rejection_email.html",
                    {
                        "sponsor": sponsor,
                        "rejection_reason": rejection_reason,
                        "language": preferred_language,
                        "is_rtl": preferred_language == "ar",
                    },
                )
                plain_message = f"Dear {sponsor.person_name},\n\nYour sponsorship application has been rejected.\n\nReason: {rejection_reason}\n\nIf you have any questions, please contact us."

            send_email_task.delay(
                subject=subject,
                plain_message=plain_message,
                recipient_list=[sponsor.email],
                html_message=html_message,
            )

            return JsonResponse({"success": True, "message": "Sponsor rejected successfully."})

        return JsonResponse({"error": "Invalid request method."}, status=405)

    class Media:
        js = (
            "admin/js/approve_reject_opportunity.js",
            "admin/js/sponsor_filter.js",
        )


admin.site.register(Sponsor, SponsorAdmin)
