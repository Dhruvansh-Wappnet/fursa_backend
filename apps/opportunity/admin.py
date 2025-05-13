from __future__ import annotations

from django.contrib import admin
from django.http import JsonResponse
from django.template.loader import render_to_string
from django.urls import path
from django.urls import reverse
from django.utils.html import format_html
from django.views.decorators.csrf import csrf_exempt

from .models import LearnServeOpportunity
from .models import VolunteerOpportunity
from apps.authentication.tasks import send_email_task  # Import the email task
from apps.notification.utils import create_notification_for_users
from apps.organizationprofile.constants import OrganizationStatusChoices


class VolunteerOpportunityAdmin(admin.ModelAdmin):
    list_display = ("id", "title_en", "approval_status", "action_buttons")
    exclude = ("interests",)

    def action_buttons(self, obj):
        if obj.approval_status == OrganizationStatusChoices.PENDING:
            approve_url = reverse("admin:approve_volunteer_opportunity", args=[obj.id])
            reject_url = reverse("admin:reject_volunteer_opportunity", args=[obj.id])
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
                "approve/<int:opportunity_id>/",
                self.admin_site.admin_view(self.approve_opportunity),
                name="approve_volunteer_opportunity",
            ),
            path(
                "reject/<int:opportunity_id>/",
                self.admin_site.admin_view(self.reject_opportunity),
                name="reject_volunteer_opportunity",
            ),
        ]
        return custom_urls + urls

    def approve_opportunity(self, request, opportunity_id):
        """Approve volunteer opportunity"""
        opportunity = VolunteerOpportunity.objects.get(id=opportunity_id)
        opportunity.approval_status = OrganizationStatusChoices.APPROVED
        opportunity.rejection_reason = None
        opportunity.save()

        # Render email content using the updated template name
        html_message = render_to_string(
            "opportunity/opportunity_approval_email.html",
            {"user": opportunity.created_by, "opportunity_title": opportunity.title_en},
        )
        plain_message = f"Dear {opportunity.created_by.first_name},\n\nYour volunteer opportunity '{opportunity.title_en}' has been approved.\n\nThank you for your contribution!"

        # Send approval email
        send_email_task.delay(
            subject="Opportunity Approved",
            plain_message=plain_message,
            recipient_list=[opportunity.created_by.email],
            html_message=html_message,
        )

        # Create notification for the opportunity creator
        create_notification_for_users(
            title_en="Volunteer Opportunity Approved",
            title_ar="تمت الموافقة على فرصة التطوع",
            message_en=f"Your volunteer opportunity '{opportunity.title_en}' has been approved.",
            message_ar=f"تمت الموافقة على فرصة التطوع الخاصة بك '{opportunity.title_ar}'.",
            user_ids=[opportunity.created_by.id],
        )

        return JsonResponse({"success": True, "message": "Opportunity approved successfully."})

    @csrf_exempt  # Ensure CSRF token is validated
    def reject_opportunity(self, request, opportunity_id):
        """Reject volunteer opportunity"""
        if request.method == "POST":
            rejection_reason = request.POST.get(
                "reason", ""
            ).strip()  # Get reason from form data
            if not rejection_reason:
                return JsonResponse({"error": "Rejection reason is required."}, status=400)

            try:
                opportunity = VolunteerOpportunity.objects.get(id=opportunity_id)
                opportunity.approval_status = OrganizationStatusChoices.REJECTED
                opportunity.rejected_reason = rejection_reason  # Save rejection reason
                opportunity.save()

                # Render email content using the updated template name
                html_message = render_to_string(
                    "opportunity/opportunity_rejection_email.html",
                    {
                        "user": opportunity.created_by,
                        "opportunity_title": opportunity.title_en,
                        "rejection_reason": rejection_reason,  # Pass rejection reason to the template
                    },
                )
                plain_message = f"Dear {opportunity.created_by.first_name},\n\nYour volunteer opportunity '{opportunity.title_en}' has been rejected.\n\nReason: {rejection_reason}\n\nIf you have any questions, please feel free to contact us."

                # Send rejection email
                send_email_task.delay(
                    subject="Opportunity Rejected",
                    plain_message=plain_message,
                    recipient_list=[opportunity.created_by.email],
                    html_message=html_message,
                )

                # Create notification for the opportunity creator
                create_notification_for_users(
                    title_en="Volunteer Opportunity Rejected",
                    title_ar="تم رفض فرصة التطوع",
                    message_en=f"Your volunteer opportunity '{opportunity.title_en}' has been rejected. Reason: {rejection_reason}",
                    message_ar=f"تم رفض فرصة التطوع الخاصة بك '{opportunity.title_ar}'. السبب: {rejection_reason}",
                    user_ids=[opportunity.created_by.id],
                )

                return JsonResponse(
                    {"success": True, "message": "Opportunity rejected successfully."}
                )
            except VolunteerOpportunity.DoesNotExist:
                return JsonResponse({"error": "Opportunity not found."}, status=404)

        return JsonResponse({"error": "Invalid request method."}, status=405)

    class Media:
        js = ("admin/js/approve_reject_opportunity.js",)


class LearnServeOpportunityAdmin(admin.ModelAdmin):
    list_display = ("id", "title_en", "approval_status", "action_buttons")
    exclude = ("interests",)

    def action_buttons(self, obj):
        if obj.approval_status == OrganizationStatusChoices.PENDING:
            approve_url = reverse("admin:approve_learn_serve_opportunity", args=[obj.id])
            reject_url = reverse("admin:reject_learn_serve_opportunity", args=[obj.id])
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
                "approve/<int:opportunity_id>/",
                self.admin_site.admin_view(self.approve_opportunity),
                name="approve_learn_serve_opportunity",
            ),
            path(
                "reject/<int:opportunity_id>/",
                self.admin_site.admin_view(self.reject_opportunity),
                name="reject_learn_serve_opportunity",
            ),
        ]
        return custom_urls + urls

    def approve_opportunity(self, request, opportunity_id):
        """Approve learn & serve opportunity"""
        opportunity = LearnServeOpportunity.objects.get(id=opportunity_id)
        opportunity.approval_status = OrganizationStatusChoices.APPROVED
        opportunity.rejection_reason = None
        opportunity.save()

        # Render email content using the updated template name
        html_message = render_to_string(
            "opportunity/opportunity_approval_email.html",
            {"user": opportunity.created_by, "opportunity_title": opportunity.title_en},
        )
        plain_message = f"Dear {opportunity.created_by.first_name},\n\nYour learn & serve opportunity '{opportunity.title_en}' has been approved.\n\nThank you for your contribution!"

        # Send approval email
        send_email_task.delay(
            subject="Opportunity Approved",
            plain_message=plain_message,
            recipient_list=[opportunity.created_by.email],
            html_message=html_message,
        )

        # Create notification for the opportunity creator
        create_notification_for_users(
            title_en="Learn & Serve Opportunity Approved",
            title_ar="تمت الموافقة على فرصة التعلم والخدمة",
            message_en=f"Your learn & serve opportunity '{opportunity.title_en}' has been approved.",
            message_ar=f"تمت الموافقة على فرصة التعلم والخدمة الخاصة بك '{opportunity.title_ar}'.",
            user_ids=[opportunity.created_by.id],
        )

        return JsonResponse({"success": True, "message": "Opportunity approved successfully."})

    def reject_opportunity(self, request, opportunity_id):
        """Reject learn & serve opportunity"""
        if request.method == "POST":
            rejection_reason = request.POST.get("reason", "").strip()
            if not rejection_reason:
                return JsonResponse({"error": "Rejection reason is required."}, status=400)

            opportunity = LearnServeOpportunity.objects.get(id=opportunity_id)
            opportunity.approval_status = OrganizationStatusChoices.REJECTED
            opportunity.rejected_reason = rejection_reason  # Save rejection reason
            opportunity.save()

            # Render email content using the updated template name
            html_message = render_to_string(
                "opportunity/opportunity_rejection_email.html",
                {
                    "user": opportunity.created_by,
                    "opportunity_title": opportunity.title_en,
                    "rejection_reason": rejection_reason,  # Pass rejection reason to the template
                },
            )
            plain_message = f"Dear {opportunity.created_by.first_name},\n\nYour learn & serve opportunity '{opportunity.title_en}' has been rejected.\n\nReason: {rejection_reason}\n\nIf you have any questions, please feel free to contact us."

            # Send rejection email
            send_email_task.delay(
                subject="Opportunity Rejected",
                plain_message=plain_message,
                recipient_list=[opportunity.created_by.email],
                html_message=html_message,
            )

            # Create notification for the opportunity creator
            create_notification_for_users(
                title_en="Learn & Serve Opportunity Rejected",
                title_ar="تم رفض فرصة التعلم والخدمة",
                message_en=f"Your learn & serve opportunity '{opportunity.title_en}' has been rejected. Reason: {rejection_reason}",
                message_ar=f"تم رفض فرصة التعلم والخدمة الخاصة بك '{opportunity.title_ar}'. السبب: {rejection_reason}",
                user_ids=[opportunity.created_by.id],
            )

            return JsonResponse(
                {"success": True, "message": "Opportunity rejected successfully."}
            )

        return JsonResponse({"error": "Invalid request"}, status=400)

    class Media:
        js = ("admin/js/approve_reject_opportunity.js",)


# Register the custom admin classes
admin.site.register(VolunteerOpportunity, VolunteerOpportunityAdmin)
admin.site.register(LearnServeOpportunity, LearnServeOpportunityAdmin)
