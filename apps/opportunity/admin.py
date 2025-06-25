from __future__ import annotations

from datetime import timedelta

from django.contrib import admin
from django.http import JsonResponse
from django.shortcuts import render
from django.template.loader import render_to_string
from django.urls import path
from django.urls import reverse
from django.utils import timezone
from django.utils.html import format_html
from django.utils.html import strip_tags
from django.views.decorators.csrf import csrf_exempt

from .constants import DeletionStatusChoices
from .models import LearnServeOpportunity
from .models import VolunteerOpportunity
from apps.authentication.tasks import send_email_task  # Import the email task
from apps.email_template.models import EmailTemplate
from apps.email_template.utils import render_email_template_string
from apps.email_template.utils import render_email_template_with_base
from apps.notification.utils import create_notification_for_users
from apps.organizationprofile.constants import OrganizationStatusChoices
from apps.organizationprofile.models import OrganizationStatistics
from apps.volunteerprofile.models import VolunteerStatistics


class VolunteerOpportunityAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "title_en",
        "approval_status_display",
        "approval_button",
        "deletion_status_display",
        "deletion_button",
    )
    exclude = ("interests",)
    list_filter = (
        "opportunity_status",
        "approval_status",
        "deletion_status",
        "is_deleted",
        "created_at",
        "created_by",
    )

    actions = ["approve_deletion_requests", "reject_deletion_requests"]

    def approval_actions(self, obj):
        if obj.approval_status == OrganizationStatusChoices.PENDING:
            approve_url = reverse("admin:approve_volunteer_opportunity", args=[obj.id])
            reject_url = reverse("admin:reject_volunteer_opportunity", args=[obj.id])
            return format_html(
                '{}&nbsp;&nbsp;&nbsp;<button type="button" class="verify button" data-approve-url="{}" data-reject-url="{}">Verify</button>',
                obj.approval_status.capitalize(),
                approve_url,
                reject_url,
            )
        return format_html("{}", obj.approval_status.capitalize())

    approval_actions.short_description = "Approval Status"

    def deletion_actions(self, obj):
        if obj.deletion_status == DeletionStatusChoices.PENDING:
            approve_url = reverse("admin:approve_volunteer_deletion", args=[obj.id])
            reject_url = reverse("admin:reject_volunteer_deletion", args=[obj.id])
            return format_html(
                '{}&nbsp;&nbsp;&nbsp;<button type="button" class="review-deletion button" data-approve-url="{}" data-reject-url="{}">Review Deletion</button>',
                obj.deletion_status.capitalize(),
                approve_url,
                reject_url,
            )
        return format_html("{}", obj.deletion_status.capitalize())

    deletion_actions.short_description = "Deletion Status"

    def approval_status_display(self, obj):
        return obj.approval_status.capitalize()

    approval_status_display.short_description = "Approval Status"

    def deletion_status_display(self, obj):
        return obj.deletion_status.capitalize()

    deletion_status_display.short_description = "Deletion Status"

    def approval_button(self, obj):
        if obj.approval_status == OrganizationStatusChoices.PENDING:
            approve_url = reverse("admin:approve_volunteer_opportunity", args=[obj.id])
            reject_url = reverse("admin:reject_volunteer_opportunity", args=[obj.id])
            return format_html(
                '<button type="button" class="verify button" data-approve-url="{}" data-reject-url="{}">Verify</button>',
                approve_url,
                reject_url,
            )
        return ""

    approval_button.short_description = "Approval Action"

    def deletion_button(self, obj):
        if obj.deletion_status == DeletionStatusChoices.PENDING:
            approve_url = reverse("admin:approve_volunteer_deletion", args=[obj.id])
            reject_url = reverse("admin:reject_volunteer_deletion", args=[obj.id])
            return format_html(
                '<button type="button" class="review-deletion button" data-approve-url="{}" data-reject-url="{}">Review Deletion</button>',
                approve_url,
                reject_url,
            )
        return ""

    deletion_button.short_description = "Deletion Action"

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
            path(
                "approve-deletion/<int:opportunity_id>/",
                self.admin_site.admin_view(self.approve_deletion),
                name="approve_volunteer_deletion",
            ),
            path(
                "reject-deletion/<int:opportunity_id>/",
                self.admin_site.admin_view(self.reject_deletion),
                name="reject_volunteer_deletion",
            ),
        ]
        return custom_urls + urls

    def approve_opportunity(self, request, opportunity_id):
        """Approve volunteer opportunity"""
        opportunity = VolunteerOpportunity.objects.get(id=opportunity_id)
        opportunity.approval_status = OrganizationStatusChoices.APPROVED
        opportunity.rejection_reason = None
        opportunity.save()

        try:
            template = EmailTemplate.objects.get(
                name="opportunity_approval_email", language="en"
            )

            context = {
                "user": opportunity.created_by,
                "opportunity_title": opportunity.title_en,
            }

            subject = render_email_template_string(template.subject, context)
            html_message = render_email_template_with_base(template.content, context)
            plain_message = strip_tags(html_message)

        except EmailTemplate.DoesNotExist:
            subject = "Opportunity Approved"
            html_message = render_to_string(
                "opportunity/opportunity_approval_email.html",
                {"user": opportunity.created_by, "opportunity_title": opportunity.title_en},
            )
            plain_message = f"Dear {opportunity.created_by.first_name},\n\nYour volunteer opportunity '{opportunity.title_en}' has been approved.\n\nThank you for your contribution!"

        send_email_task.delay(
            subject=subject,
            plain_message=plain_message,
            recipient_list=[opportunity.created_by.email],
            html_message=html_message,
        )

        create_notification_for_users(
            title_en="Volunteer Opportunity Approved",
            title_ar="تمت الموافقة على فرصة التطوع",
            message_en=f"Your volunteer opportunity '{opportunity.title_en}' has been approved.",
            message_ar=f"تمت الموافقة على فرصة التطوع الخاصة بك '{opportunity.title_ar}'.",
            user_ids=[opportunity.created_by.id],
        )

        return JsonResponse({"success": True, "message": "Opportunity approved successfully."})

    @csrf_exempt
    def reject_opportunity(self, request, opportunity_id):
        """Reject volunteer opportunity"""
        if request.method == "POST":
            rejection_reason = request.POST.get("reason", "").strip()
            if not rejection_reason:
                return JsonResponse({"error": "Rejection reason is required."}, status=400)

            try:
                opportunity = VolunteerOpportunity.objects.get(id=opportunity_id)
                opportunity.approval_status = OrganizationStatusChoices.REJECTED
                opportunity.rejection_reason = rejection_reason
                opportunity.save()

                try:
                    template = EmailTemplate.objects.get(
                        name="opportunity_rejection_email", language="en"
                    )

                    context = {
                        "user": opportunity.created_by,
                        "opportunity_title": opportunity.title_en,
                        "rejection_reason": rejection_reason,
                    }

                    subject = render_email_template_string(template.subject, context)
                    html_message = render_email_template_with_base(template.content, context)
                    plain_message = strip_tags(html_message)

                except EmailTemplate.DoesNotExist:
                    subject = "Opportunity Rejected"
                    html_message = render_to_string(
                        "opportunity/opportunity_rejection_email.html",
                        {
                            "user": opportunity.created_by,
                            "opportunity_title": opportunity.title_en,
                            "rejection_reason": rejection_reason,
                        },
                    )
                    plain_message = f"Dear {opportunity.created_by.first_name},\n\nYour volunteer opportunity '{opportunity.title_en}' has been rejected.\n\nReason: {rejection_reason}\n\nIf you have any questions, please feel free to contact us."

                send_email_task.delay(
                    subject=subject,
                    plain_message=plain_message,
                    recipient_list=[opportunity.created_by.email],
                    html_message=html_message,
                )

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

    def approve_deletion(self, request, opportunity_id):
        """Approve opportunity deletion request"""
        opportunity = VolunteerOpportunity.objects.get(id=opportunity_id)
        opportunity.deletion_status = DeletionStatusChoices.APPROVED
        opportunity.is_deleted = True
        opportunity.save()

        if opportunity.created_by.user_type == "volunteer":
            opportunity.created_by.volunteer_profile.opportunities_organized -= 1
            opportunity.created_by.volunteer_profile.save()

            current_year = timezone.now().year
            stats, created = VolunteerStatistics.objects.get_or_create(
                user=opportunity.created_by,
                year=current_year,
                defaults={
                    "opportunities_organized": 0,
                },
            )
            if not created:
                stats.opportunities_organized -= 1
                stats.save()

        if opportunity.created_by.user_type == "organization":
            current_year = timezone.now().year
            stats, created = OrganizationStatistics.objects.get_or_create(
                user=opportunity.created_by,
                year=current_year,
                defaults={
                    "organization_hours": 0,
                    "vol_opportunity_organized": 0,
                    "learn_opportunity_organized": 0,
                },
            )
            if not created:
                stats.organization_hours -= (
                    (opportunity.end_date - opportunity.start_date).total_seconds()
                    / 86400
                    * opportunity.volunteer_hours_per_day
                )
                stats.vol_opportunity_organized -= 1
                stats.save()

        # Send notification to the creator
        title_en = "Opportunity Deletion Request Approved"
        title_ar = "تمت الموافقة على طلب حذف الفرصة"
        message_en = (
            f"Your request to delete opportunity '{opportunity.title_en}' has been approved."
        )
        message_ar = f"تمت الموافقة على طلبك لحذف الفرصة '{opportunity.title_ar}'."

        create_notification_for_users(
            title_en=title_en,
            title_ar=title_ar,
            message_en=message_en,
            message_ar=message_ar,
            user_ids=[opportunity.created_by.id],
        )

        # Send email notification to the creator
        now = timezone.now()
        # Get deletion request date (approximation)
        request_date = now - timedelta(days=1)

        try:
            template = EmailTemplate.objects.get(
                name="opportunity_deletion_approved", language="en"
            )

            context = {
                "user": opportunity.created_by,
                "opportunity": opportunity,
                "request_date": request_date,
                "approval_date": now,
            }

            subject = render_email_template_string(template.subject, context)
            html_message = render_email_template_with_base(template.content, context)
            plain_message = strip_tags(html_message)

        except EmailTemplate.DoesNotExist:
            # Fallback to static template
            subject = "Opportunity Deletion Approved"
            html_message = render_to_string(
                "emails/opportunity_deletion_approved.html",
                {
                    "user": opportunity.created_by,
                    "opportunity": opportunity,
                    "request_date": request_date,
                    "approval_date": now,
                },
            )
            plain_message = strip_tags(html_message)

        send_email_task.delay(
            subject,
            plain_message,
            [opportunity.created_by.email],
            html_message=html_message,
        )

        # Get all registered users for this opportunity via registrations
        registrations = opportunity.registrations.filter(is_deleted=False)
        if registrations.exists():
            # Extract user IDs from registrations
            registered_user_ids = list(registrations.values_list("user_id", flat=True))

            # Create notification for registered users
            reg_title_en = "Opportunity Deleted"
            reg_title_ar = "تم حذف الفرصة"
            reg_message_en = f"The opportunity '{opportunity.title_en}' you registered for has been deleted by the organizer."
            reg_message_ar = (
                f"تم حذف الفرصة '{opportunity.title_ar}' التي سجلت فيها من قبل المنظم."
            )

            create_notification_for_users(
                title_en=reg_title_en,
                title_ar=reg_title_ar,
                message_en=reg_message_en,
                message_ar=reg_message_ar,
                user_ids=registered_user_ids,
            )

            # Send emails to registered users
            from django.contrib.auth import get_user_model

            User = get_user_model()
            registered_users = User.objects.filter(id__in=registered_user_ids)

            try:
                template = EmailTemplate.objects.get(
                    name="opportunity_deleted_notification", language="en"
                )

                for user in registered_users:
                    context = {
                        "user": user,
                        "opportunity": opportunity,
                        "deletion_date": now,
                    }

                    subject = render_email_template_string(template.subject, context)
                    html_message = render_email_template_with_base(template.content, context)
                    plain_message = strip_tags(html_message)

                    send_email_task.delay(
                        subject,
                        plain_message,
                        [user.email],
                        html_message=html_message,
                    )

            except EmailTemplate.DoesNotExist:
                # Fallback to static template
                html_message = render_to_string(
                    "emails/opportunity_deleted_notification.html",
                    {
                        "opportunity": opportunity,
                        "deletion_date": now,
                    },
                )
                plain_message = strip_tags(html_message)

                for user in registered_users:
                    send_email_task.delay(
                        reg_title_en,
                        plain_message,
                        [user.email],
                        html_message=html_message,
                    )

        return JsonResponse(
            {"success": True, "message": "Deletion request approved successfully."}
        )

    @csrf_exempt
    def reject_deletion(self, request, opportunity_id):
        """Reject opportunity deletion request"""
        if request.method == "POST":
            rejection_reason = request.POST.get("reason", "").strip()
            if not rejection_reason:
                return JsonResponse({"error": "Rejection reason is required."}, status=400)

            opportunity = VolunteerOpportunity.objects.get(id=opportunity_id)
            opportunity.deletion_status = DeletionStatusChoices.REJECTED
            opportunity.deletion_rejected_reason = rejection_reason
            opportunity.save()

            # Send notification to the user
            title_en = "Opportunity Deletion Request Rejected"
            title_ar = "تم رفض طلب حذف الفرصة"
            message_en = f"Your request to delete opportunity '{opportunity.title_en}' has been rejected."
            message_ar = f"تم رفض طلبك لحذف الفرصة '{opportunity.title_ar}'."

            if rejection_reason:
                message_en += f" Reason: {rejection_reason}"
                message_ar += f" السبب: {rejection_reason}"

            create_notification_for_users(
                title_en=title_en,
                title_ar=title_ar,
                message_en=message_en,
                message_ar=message_ar,
                user_ids=[opportunity.created_by.id],
            )

            # Send email notification to the user
            now = timezone.now()
            # Get deletion request date (approximation)
            request_date = now - timedelta(days=1)

            try:
                template = EmailTemplate.objects.get(
                    name="opportunity_deletion_rejected", language="en"
                )

                context = {
                    "user": opportunity.created_by,
                    "opportunity": opportunity,
                    "request_date": request_date,
                    "rejection_date": now,
                    "rejection_reason": rejection_reason,
                }

                subject = render_email_template_string(template.subject, context)
                html_message = render_email_template_with_base(template.content, context)
                plain_message = strip_tags(html_message)

            except EmailTemplate.DoesNotExist:
                # Fallback to static template
                subject = "Opportunity Deletion Request Rejected"
                html_message = render_to_string(
                    "emails/opportunity_deletion_rejected.html",
                    {
                        "user": opportunity.created_by,
                        "opportunity": opportunity,
                        "request_date": request_date,
                        "rejection_date": now,
                        "rejection_reason": rejection_reason,
                    },
                )
                plain_message = strip_tags(html_message)

            send_email_task.delay(
                subject,
                plain_message,
                [opportunity.created_by.email],
                html_message=html_message,
            )

            return JsonResponse(
                {"success": True, "message": "Deletion request rejected successfully."}
            )

        return JsonResponse({"error": "Invalid request method."}, status=405)

    def approve_deletion_requests(self, request, queryset):
        updated = 0
        for opportunity in queryset.filter(deletion_status=DeletionStatusChoices.PENDING):
            opportunity.deletion_status = DeletionStatusChoices.APPROVED
            opportunity.is_deleted = True
            opportunity.save()
            updated += 1

            if opportunity.created_by.user_type == "volunteer":
                opportunity.created_by.volunteer_profile.opportunities_organized -= 1
                opportunity.created_by.volunteer_profile.save()

                current_year = timezone.now().year
                stats, created = VolunteerStatistics.objects.get_or_create(
                    user=opportunity.created_by,
                    year=current_year,
                    defaults={
                        "opportunities_organized": 0,
                    },
                )
                if not created:
                    stats.opportunities_organized -= 1
                    stats.save()

            if opportunity.created_by.user_type == "organization":
                current_year = timezone.now().year
                stats, created = OrganizationStatistics.objects.get_or_create(
                    user=opportunity.created_by,
                    year=current_year,
                    defaults={
                        "organization_hours": 0,
                        "vol_opportunity_organized": 0,
                        "learn_opportunity_organized": 0,
                    },
                )
                if not created:
                    stats.organization_hours -= (
                        (opportunity.end_date - opportunity.start_date).total_seconds()
                        / 86400
                        * opportunity.volunteer_hours_per_day
                    )
                    stats.vol_opportunity_organized -= 1
                    stats.save()

            # Send notification to the creator
            title_en = "Opportunity Deletion Request Approved"
            title_ar = "تمت الموافقة على طلب حذف الفرصة"
            message_en = f"Your request to delete opportunity '{opportunity.title_en}' has been approved."
            message_ar = f"تمت الموافقة على طلبك لحذف الفرصة '{opportunity.title_ar}'."

            create_notification_for_users(
                title_en=title_en,
                title_ar=title_ar,
                message_en=message_en,
                message_ar=message_ar,
                user_ids=[opportunity.created_by.id],
            )

            # Send email notification to the creator
            now = timezone.now()
            # Get deletion request date (approximation)
            request_date = now - timedelta(days=1)

            try:
                template = EmailTemplate.objects.get(
                    name="opportunity_deletion_approved", language="en"
                )

                context = {
                    "user": opportunity.created_by,
                    "opportunity": opportunity,
                    "request_date": request_date,
                    "approval_date": now,
                }

                subject = render_email_template_string(template.subject, context)
                html_message = render_email_template_with_base(template.content, context)
                plain_message = strip_tags(html_message)

            except EmailTemplate.DoesNotExist:
                # Fallback to static template
                subject = "Opportunity Deletion Approved"
                html_message = render_to_string(
                    "emails/opportunity_deletion_approved.html",
                    {
                        "user": opportunity.created_by,
                        "opportunity": opportunity,
                        "request_date": request_date,
                        "approval_date": now,
                    },
                )
                plain_message = strip_tags(html_message)

            send_email_task.delay(
                subject,
                plain_message,
                [opportunity.created_by.email],
                html_message=html_message,
            )

            # Get all registered users for this opportunity via registrations
            registrations = opportunity.registrations.filter(is_deleted=False)
            if registrations.exists():
                # Extract user IDs from registrations
                registered_user_ids = list(registrations.values_list("user_id", flat=True))

                # Create notification for registered users
                reg_title_en = "Opportunity Deleted"
                reg_title_ar = "تم حذف الفرصة"
                reg_message_en = f"The opportunity '{opportunity.title_en}' you registered for has been deleted by the organizer."
                reg_message_ar = (
                    f"تم حذف الفرصة '{opportunity.title_ar}' التي سجلت فيها من قبل المنظم."
                )

                create_notification_for_users(
                    title_en=reg_title_en,
                    title_ar=reg_title_ar,
                    message_en=reg_message_en,
                    message_ar=reg_message_ar,
                    user_ids=registered_user_ids,
                )

                # Send emails to registered users
                from django.contrib.auth import get_user_model

                User = get_user_model()
                registered_users = User.objects.filter(id__in=registered_user_ids)

                try:
                    template = EmailTemplate.objects.get(
                        name="opportunity_deleted_notification", language="en"
                    )

                    for user in registered_users:
                        context = {
                            "user": user,
                            "opportunity": opportunity,
                            "deletion_date": now,
                        }

                        subject = render_email_template_string(template.subject, context)
                        html_message = render_email_template_with_base(
                            template.content, context
                        )
                        plain_message = strip_tags(html_message)

                        send_email_task.delay(
                            subject,
                            plain_message,
                            [user.email],
                            html_message=html_message,
                        )

                except EmailTemplate.DoesNotExist:
                    # Fallback to static template
                    html_message = render_to_string(
                        "emails/opportunity_deleted_notification.html",
                        {
                            "opportunity": opportunity,
                            "deletion_date": now,
                        },
                    )
                    plain_message = strip_tags(html_message)

                    for user in registered_users:
                        send_email_task.delay(
                            reg_title_en,
                            plain_message,
                            [user.email],
                            html_message=html_message,
                        )

        self.message_user(
            request,
            f"{updated} deletion request(s) successfully approved and opportunities deleted.",
        )

    approve_deletion_requests.short_description = "Approve selected deletion requests"

    def reject_deletion_requests(self, request, queryset):
        if request.POST.get("rejection_reason"):
            rejection_reason = request.POST.get("rejection_reason")
            updated = 0
            for opportunity in queryset.filter(deletion_status=DeletionStatusChoices.PENDING):
                opportunity.deletion_status = DeletionStatusChoices.REJECTED
                opportunity.deletion_rejected_reason = rejection_reason
                opportunity.save()
                updated += 1

                # Send notification to the user
                title_en = "Opportunity Deletion Request Rejected"
                title_ar = "تم رفض طلب حذف الفرصة"
                message_en = f"Your request to delete opportunity '{opportunity.title_en}' has been rejected."
                message_ar = f"تم رفض طلبك لحذف الفرصة '{opportunity.title_ar}'."

                if rejection_reason:
                    message_en += f" Reason: {rejection_reason}"
                    message_ar += f" السبب: {rejection_reason}"

                create_notification_for_users(
                    title_en=title_en,
                    title_ar=title_ar,
                    message_en=message_en,
                    message_ar=message_ar,
                    user_ids=[opportunity.created_by.id],
                )

                # Send email notification to the user
                now = timezone.now()
                # Get deletion request date (approximation)
                request_date = now - timedelta(days=1)

                try:
                    template = EmailTemplate.objects.get(
                        name="opportunity_deletion_rejected", language="en"
                    )

                    context = {
                        "user": opportunity.created_by,
                        "opportunity": opportunity,
                        "request_date": request_date,
                        "rejection_date": now,
                        "rejection_reason": rejection_reason,
                    }

                    subject = render_email_template_string(template.subject, context)
                    html_message = render_email_template_with_base(template.content, context)
                    plain_message = strip_tags(html_message)

                except EmailTemplate.DoesNotExist:
                    # Fallback to static template
                    subject = "Opportunity Deletion Request Rejected"
                    html_message = render_to_string(
                        "emails/opportunity_deletion_rejected.html",
                        {
                            "user": opportunity.created_by,
                            "opportunity": opportunity,
                            "request_date": request_date,
                            "rejection_date": now,
                            "rejection_reason": rejection_reason,
                        },
                    )
                    plain_message = strip_tags(html_message)

                send_email_task.delay(
                    subject,
                    plain_message,
                    [opportunity.created_by.email],
                    html_message=html_message,
                )

            self.message_user(request, f"{updated} deletion request(s) successfully rejected.")
            return
        else:
            # Display a form to enter rejection reason
            context = {
                "title": "Enter Rejection Reason",
                "queryset": queryset,
                "opts": self.model._meta,
                "action_checkbox_name": admin.helpers.ACTION_CHECKBOX_NAME,
                "media": self.media,
            }
            return render(
                request,
                "admin/opportunity/rejection_reason_form.html",
                context,
            )

    reject_deletion_requests.short_description = "Reject selected deletion requests"

    class Media:
        js = ("admin/js/approve_reject_opportunity.js", "admin/js/handle_deletion_requests.js")


class LearnServeOpportunityAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "title_en",
        "approval_status_display",
        "approval_button",
        "deletion_status_display",
        "deletion_button",
    )
    exclude = ("interests",)
    list_filter = (
        "opportunity_status",
        "approval_status",
        "deletion_status",
        "is_deleted",
        "created_at",
        "created_by",
    )

    actions = ["approve_deletion_requests", "reject_deletion_requests"]

    def approval_actions(self, obj):
        if obj.approval_status == OrganizationStatusChoices.PENDING:
            approve_url = reverse("admin:approve_learn_serve_opportunity", args=[obj.id])
            reject_url = reverse("admin:reject_learn_serve_opportunity", args=[obj.id])
            return format_html(
                '{}&nbsp;&nbsp;&nbsp;<button type="button" class="verify button" data-approve-url="{}" data-reject-url="{}">Verify</button>',
                obj.approval_status.capitalize(),
                approve_url,
                reject_url,
            )
        return format_html("{}", obj.approval_status.capitalize())

    approval_actions.short_description = "Approval Status"

    def deletion_actions(self, obj):
        if obj.deletion_status == DeletionStatusChoices.PENDING:
            approve_url = reverse("admin:approve_learn_serve_deletion", args=[obj.id])
            reject_url = reverse("admin:reject_learn_serve_deletion", args=[obj.id])
            return format_html(
                '{}&nbsp;&nbsp;&nbsp;<button type="button" class="review-deletion button" data-approve-url="{}" data-reject-url="{}">Review Deletion</button>',
                obj.deletion_status.capitalize(),
                approve_url,
                reject_url,
            )
        return format_html("{}", obj.deletion_status.capitalize())

    deletion_actions.short_description = "Deletion Status"

    def approval_status_display(self, obj):
        return obj.approval_status.capitalize()

    approval_status_display.short_description = "Approval Status"

    def deletion_status_display(self, obj):
        return obj.deletion_status.capitalize()

    deletion_status_display.short_description = "Deletion Status"

    def approval_button(self, obj):
        if obj.approval_status == OrganizationStatusChoices.PENDING:
            approve_url = reverse("admin:approve_learn_serve_opportunity", args=[obj.id])
            reject_url = reverse("admin:reject_learn_serve_opportunity", args=[obj.id])
            return format_html(
                '<button type="button" class="verify button" data-approve-url="{}" data-reject-url="{}">Verify</button>',
                approve_url,
                reject_url,
            )
        return ""

    approval_button.short_description = "Approval Action"

    def deletion_button(self, obj):
        if obj.deletion_status == DeletionStatusChoices.PENDING:
            approve_url = reverse("admin:approve_learn_serve_deletion", args=[obj.id])
            reject_url = reverse("admin:reject_learn_serve_deletion", args=[obj.id])
            return format_html(
                '<button type="button" class="review-deletion button" data-approve-url="{}" data-reject-url="{}">Review Deletion</button>',
                approve_url,
                reject_url,
            )
        return ""

    deletion_button.short_description = "Deletion Action"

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
            path(
                "approve-deletion/<int:opportunity_id>/",
                self.admin_site.admin_view(self.approve_deletion),
                name="approve_learn_serve_deletion",
            ),
            path(
                "reject-deletion/<int:opportunity_id>/",
                self.admin_site.admin_view(self.reject_deletion),
                name="reject_learn_serve_deletion",
            ),
        ]
        return custom_urls + urls

    def approve_opportunity(self, request, opportunity_id):
        """Approve learn & serve opportunity"""
        opportunity = LearnServeOpportunity.objects.get(id=opportunity_id)
        opportunity.approval_status = OrganizationStatusChoices.APPROVED
        opportunity.rejection_reason = None
        opportunity.save()

        try:
            template = EmailTemplate.objects.get(
                name="opportunity_approval_email", language="en"
            )

            context = {
                "user": opportunity.created_by,
                "opportunity_title": opportunity.title_en,
            }

            subject = render_email_template_string(template.subject, context)
            html_message = render_email_template_with_base(template.content, context)
            plain_message = strip_tags(html_message)

        except EmailTemplate.DoesNotExist:
            subject = "Opportunity Approved"
            html_message = render_to_string(
                "opportunity/opportunity_approval_email.html",
                {"user": opportunity.created_by, "opportunity_title": opportunity.title_en},
            )
            plain_message = f"Dear {opportunity.created_by.first_name},\n\nYour learn & serve opportunity '{opportunity.title_en}' has been approved.\n\nThank you for your contribution!"

        send_email_task.delay(
            subject=subject,
            plain_message=plain_message,
            recipient_list=[opportunity.created_by.email],
            html_message=html_message,
        )

        create_notification_for_users(
            title_en="Learn & Serve Opportunity Approved",
            title_ar="تمت الموافقة على فرصة التعلم والخدمة",
            message_en=f"Your learn & serve opportunity '{opportunity.title_en}' has been approved.",
            message_ar=f"تمت الموافقة على فرصة التعلم والخدمة الخاصة بك '{opportunity.title_ar}'.",
            user_ids=[opportunity.created_by.id],
        )

        return JsonResponse({"success": True, "message": "Opportunity approved successfully."})

    @csrf_exempt
    def reject_opportunity(self, request, opportunity_id):
        """Reject learn & serve opportunity"""
        if request.method == "POST":
            rejection_reason = request.POST.get("reason", "").strip()
            if not rejection_reason:
                return JsonResponse({"error": "Rejection reason is required."}, status=400)

            opportunity = LearnServeOpportunity.objects.get(id=opportunity_id)
            opportunity.approval_status = OrganizationStatusChoices.REJECTED
            opportunity.rejection_reason = rejection_reason
            opportunity.save()

            try:
                template = EmailTemplate.objects.get(
                    name="opportunity_rejection_email", language="en"
                )

                context = {
                    "user": opportunity.created_by,
                    "opportunity_title": opportunity.title_en,
                    "rejection_reason": rejection_reason,
                }

                subject = render_email_template_string(template.subject, context)
                html_message = render_email_template_with_base(template.content, context)
                plain_message = strip_tags(html_message)

            except EmailTemplate.DoesNotExist:
                subject = "Opportunity Rejected"
                html_message = render_to_string(
                    "opportunity/opportunity_rejection_email.html",
                    {
                        "user": opportunity.created_by,
                        "opportunity_title": opportunity.title_en,
                        "rejection_reason": rejection_reason,
                    },
                )
                plain_message = f"Dear {opportunity.created_by.first_name},\n\nYour learn & serve opportunity '{opportunity.title_en}' has been rejected.\n\nReason: {rejection_reason}\n\nIf you have any questions, please feel free to contact us."

            send_email_task.delay(
                subject=subject,
                plain_message=plain_message,
                recipient_list=[opportunity.created_by.email],
                html_message=html_message,
            )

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

    def approve_deletion(self, request, opportunity_id):
        """Approve opportunity deletion request"""
        opportunity = LearnServeOpportunity.objects.get(id=opportunity_id)
        opportunity.deletion_status = DeletionStatusChoices.APPROVED
        opportunity.is_deleted = True
        opportunity.save()

        if opportunity.created_by.user_type == "volunteer":
            opportunity.created_by.volunteer_profile.opportunities_organized -= 1
            opportunity.created_by.volunteer_profile.save()

            current_year = timezone.now().year
            stats, created = VolunteerStatistics.objects.get_or_create(
                user=opportunity.created_by,
                year=current_year,
                defaults={
                    "opportunities_organized": 0,
                },
            )
            if not created:
                stats.opportunities_organized -= 1
                stats.save()

        if opportunity.created_by.user_type == "organization":
            current_year = timezone.now().year
            stats, created = OrganizationStatistics.objects.get_or_create(
                user=opportunity.created_by,
                year=current_year,
                defaults={
                    "organization_hours": 0,
                    "vol_opportunity_organized": 0,
                    "learn_opportunity_organized": 0,
                },
            )
            if not created:
                stats.organization_hours -= (
                    opportunity.end_date - opportunity.start_date
                ).total_seconds() / 3600
                stats.learn_opportunity_organized -= 1
                stats.save()

        # Send notification to the creator
        title_en = "Opportunity Deletion Request Approved"
        title_ar = "تمت الموافقة على طلب حذف الفرصة"
        message_en = (
            f"Your request to delete opportunity '{opportunity.title_en}' has been approved."
        )
        message_ar = f"تمت الموافقة على طلبك لحذف الفرصة '{opportunity.title_ar}'."

        create_notification_for_users(
            title_en=title_en,
            title_ar=title_ar,
            message_en=message_en,
            message_ar=message_ar,
            user_ids=[opportunity.created_by.id],
        )

        # Send email notification to the creator
        now = timezone.now()
        # Get deletion request date (approximation)
        request_date = now - timedelta(days=1)

        try:
            template = EmailTemplate.objects.get(
                name="opportunity_deletion_approved", language="en"
            )

            context = {
                "user": opportunity.created_by,
                "opportunity": opportunity,
                "request_date": request_date,
                "approval_date": now,
            }

            subject = render_email_template_string(template.subject, context)
            html_message = render_email_template_with_base(template.content, context)
            plain_message = strip_tags(html_message)

        except EmailTemplate.DoesNotExist:
            # Fallback to static template
            subject = "Opportunity Deletion Approved"
            html_message = render_to_string(
                "emails/opportunity_deletion_approved.html",
                {
                    "user": opportunity.created_by,
                    "opportunity": opportunity,
                    "request_date": request_date,
                    "approval_date": now,
                },
            )
            plain_message = strip_tags(html_message)

        send_email_task.delay(
            subject,
            plain_message,
            [opportunity.created_by.email],
            html_message=html_message,
        )

        # Get all registered users for this opportunity via registrations
        registrations = opportunity.learn_serve_registrations.filter(is_deleted=False)
        if registrations.exists():
            # Extract user IDs from registrations
            registered_user_ids = list(registrations.values_list("user_id", flat=True))

            # Create notification for registered users
            reg_title_en = "Opportunity Deleted"
            reg_title_ar = "تم حذف الفرصة"
            reg_message_en = f"The opportunity '{opportunity.title_en}' you registered for has been deleted by the organizer."
            reg_message_ar = (
                f"تم حذف الفرصة '{opportunity.title_ar}' التي سجلت فيها من قبل المنظم."
            )

            create_notification_for_users(
                title_en=reg_title_en,
                title_ar=reg_title_ar,
                message_en=reg_message_en,
                message_ar=reg_message_ar,
                user_ids=registered_user_ids,
            )

            # Send emails to registered users
            from django.contrib.auth import get_user_model

            User = get_user_model()
            registered_users = User.objects.filter(id__in=registered_user_ids)

            try:
                template = EmailTemplate.objects.get(
                    name="opportunity_deleted_notification", language="en"
                )

                for user in registered_users:
                    context = {
                        "user": user,
                        "opportunity": opportunity,
                        "deletion_date": now,
                    }

                    subject = render_email_template_string(template.subject, context)
                    html_message = render_email_template_with_base(template.content, context)
                    plain_message = strip_tags(html_message)

                    send_email_task.delay(
                        subject,
                        plain_message,
                        [user.email],
                        html_message=html_message,
                    )

            except EmailTemplate.DoesNotExist:
                # Fallback to static template
                html_message = render_to_string(
                    "emails/opportunity_deleted_notification.html",
                    {
                        "opportunity": opportunity,
                        "deletion_date": now,
                    },
                )
                plain_message = strip_tags(html_message)

                for user in registered_users:
                    send_email_task.delay(
                        reg_title_en,
                        plain_message,
                        [user.email],
                        html_message=html_message,
                    )

        return JsonResponse(
            {"success": True, "message": "Deletion request approved successfully."}
        )

    @csrf_exempt
    def reject_deletion(self, request, opportunity_id):
        """Reject opportunity deletion request"""
        if request.method == "POST":
            rejection_reason = request.POST.get("reason", "").strip()
            if not rejection_reason:
                return JsonResponse({"error": "Rejection reason is required."}, status=400)

            opportunity = LearnServeOpportunity.objects.get(id=opportunity_id)
            opportunity.deletion_status = DeletionStatusChoices.REJECTED
            opportunity.deletion_rejected_reason = rejection_reason
            opportunity.save()

            # Send notification to the user
            title_en = "Opportunity Deletion Request Rejected"
            title_ar = "تم رفض طلب حذف الفرصة"
            message_en = f"Your request to delete opportunity '{opportunity.title_en}' has been rejected."
            message_ar = f"تم رفض طلبك لحذف الفرصة '{opportunity.title_ar}'."

            if rejection_reason:
                message_en += f" Reason: {rejection_reason}"
                message_ar += f" السبب: {rejection_reason}"

            create_notification_for_users(
                title_en=title_en,
                title_ar=title_ar,
                message_en=message_en,
                message_ar=message_ar,
                user_ids=[opportunity.created_by.id],
            )

            # Send email notification to the user
            now = timezone.now()
            # Get deletion request date (approximation)
            request_date = now - timedelta(days=1)

            try:
                template = EmailTemplate.objects.get(
                    name="opportunity_deletion_rejected", language="en"
                )

                context = {
                    "user": opportunity.created_by,
                    "opportunity": opportunity,
                    "request_date": request_date,
                    "rejection_date": now,
                    "rejection_reason": rejection_reason,
                }

                subject = render_email_template_string(template.subject, context)
                html_message = render_email_template_with_base(template.content, context)
                plain_message = strip_tags(html_message)

            except EmailTemplate.DoesNotExist:
                # Fallback to static template
                subject = "Opportunity Deletion Request Rejected"
                html_message = render_to_string(
                    "emails/opportunity_deletion_rejected.html",
                    {
                        "user": opportunity.created_by,
                        "opportunity": opportunity,
                        "request_date": request_date,
                        "rejection_date": now,
                        "rejection_reason": rejection_reason,
                    },
                )
                plain_message = strip_tags(html_message)

            send_email_task.delay(
                subject,
                plain_message,
                [opportunity.created_by.email],
                html_message=html_message,
            )

            return JsonResponse(
                {"success": True, "message": "Deletion request rejected successfully."}
            )

        return JsonResponse({"error": "Invalid request method."}, status=405)

    def approve_deletion_requests(self, request, queryset):
        updated = 0
        for opportunity in queryset.filter(deletion_status=DeletionStatusChoices.PENDING):
            opportunity.deletion_status = DeletionStatusChoices.APPROVED
            opportunity.is_deleted = True
            opportunity.save()
            updated += 1

            if opportunity.created_by.user_type == "volunteer":
                opportunity.created_by.volunteer_profile.opportunities_organized -= 1
                opportunity.created_by.volunteer_profile.save()

                current_year = timezone.now().year
                stats, created = VolunteerStatistics.objects.get_or_create(
                    user=opportunity.created_by,
                    year=current_year,
                    defaults={
                        "opportunities_organized": 0,
                    },
                )
                if not created:
                    stats.opportunities_organized -= 1
                    stats.save()

            if opportunity.created_by.user_type == "organization":
                current_year = timezone.now().year
                stats, created = OrganizationStatistics.objects.get_or_create(
                    user=opportunity.created_by,
                    year=current_year,
                    defaults={
                        "organization_hours": 0,
                        "vol_opportunity_organized": 0,
                        "learn_opportunity_organized": 0,
                    },
                )
                if not created:
                    stats.organization_hours -= (
                        opportunity.end_date - opportunity.start_date
                    ).total_seconds() / 3600
                    stats.learn_opportunity_organized -= 1
                    stats.save()

            # Send notification to the creator
            title_en = "Opportunity Deletion Request Approved"
            title_ar = "تمت الموافقة على طلب حذف الفرصة"
            message_en = f"Your request to delete opportunity '{opportunity.title_en}' has been approved."
            message_ar = f"تمت الموافقة على طلبك لحذف الفرصة '{opportunity.title_ar}'."

            create_notification_for_users(
                title_en=title_en,
                title_ar=title_ar,
                message_en=message_en,
                message_ar=message_ar,
                user_ids=[opportunity.created_by.id],
            )

            # Send email notification to the creator
            now = timezone.now()
            # Get deletion request date (approximation)
            request_date = now - timedelta(days=1)

            try:
                template = EmailTemplate.objects.get(
                    name="opportunity_deletion_approved", language="en"
                )

                context = {
                    "user": opportunity.created_by,
                    "opportunity": opportunity,
                    "request_date": request_date,
                    "approval_date": now,
                }

                subject = render_email_template_string(template.subject, context)
                html_message = render_email_template_with_base(template.content, context)
                plain_message = strip_tags(html_message)

            except EmailTemplate.DoesNotExist:
                # Fallback to static template
                subject = "Opportunity Deletion Approved"
                html_message = render_to_string(
                    "emails/opportunity_deletion_approved.html",
                    {
                        "user": opportunity.created_by,
                        "opportunity": opportunity,
                        "request_date": request_date,
                        "approval_date": now,
                    },
                )
                plain_message = strip_tags(html_message)

            send_email_task.delay(
                subject,
                plain_message,
                [opportunity.created_by.email],
                html_message=html_message,
            )

            # Get all registered users for this opportunity via registrations
            registrations = opportunity.learn_serve_registrations.filter(is_deleted=False)
            if registrations.exists():
                # Extract user IDs from registrations
                registered_user_ids = list(registrations.values_list("user_id", flat=True))

                # Create notification for registered users
                reg_title_en = "Opportunity Deleted"
                reg_title_ar = "تم حذف الفرصة"
                reg_message_en = f"The opportunity '{opportunity.title_en}' you registered for has been deleted by the organizer."
                reg_message_ar = (
                    f"تم حذف الفرصة '{opportunity.title_ar}' التي سجلت فيها من قبل المنظم."
                )

                create_notification_for_users(
                    title_en=reg_title_en,
                    title_ar=reg_title_ar,
                    message_en=reg_message_en,
                    message_ar=reg_message_ar,
                    user_ids=registered_user_ids,
                )

                # Send emails to registered users
                from django.contrib.auth import get_user_model

                User = get_user_model()
                registered_users = User.objects.filter(id__in=registered_user_ids)

                try:
                    template = EmailTemplate.objects.get(
                        name="opportunity_deleted_notification", language="en"
                    )

                    for user in registered_users:
                        context = {
                            "user": user,
                            "opportunity": opportunity,
                            "deletion_date": now,
                        }

                        subject = render_email_template_string(template.subject, context)
                        html_message = render_email_template_with_base(
                            template.content, context
                        )
                        plain_message = strip_tags(html_message)

                        send_email_task.delay(
                            subject,
                            plain_message,
                            [user.email],
                            html_message=html_message,
                        )

                except EmailTemplate.DoesNotExist:
                    # Fallback to static template
                    html_message = render_to_string(
                        "emails/opportunity_deleted_notification.html",
                        {
                            "opportunity": opportunity,
                            "deletion_date": now,
                        },
                    )
                    plain_message = strip_tags(html_message)

                    for user in registered_users:
                        send_email_task.delay(
                            reg_title_en,
                            plain_message,
                            [user.email],
                            html_message=html_message,
                        )

        self.message_user(
            request,
            f"{updated} deletion request(s) successfully approved and opportunities deleted.",
        )

    approve_deletion_requests.short_description = "Approve selected deletion requests"

    def reject_deletion_requests(self, request, queryset):
        if request.POST.get("rejection_reason"):
            rejection_reason = request.POST.get("rejection_reason")
            updated = 0
            for opportunity in queryset.filter(deletion_status=DeletionStatusChoices.PENDING):
                opportunity.deletion_status = DeletionStatusChoices.REJECTED
                opportunity.deletion_rejected_reason = rejection_reason
                opportunity.save()
                updated += 1

                # Send notification to the user
                title_en = "Opportunity Deletion Request Rejected"
                title_ar = "تم رفض طلب حذف الفرصة"
                message_en = f"Your request to delete opportunity '{opportunity.title_en}' has been rejected."
                message_ar = f"تم رفض طلبك لحذف الفرصة '{opportunity.title_ar}'."

                if rejection_reason:
                    message_en += f" Reason: {rejection_reason}"
                    message_ar += f" السبب: {rejection_reason}"

                create_notification_for_users(
                    title_en=title_en,
                    title_ar=title_ar,
                    message_en=message_en,
                    message_ar=message_ar,
                    user_ids=[opportunity.created_by.id],
                )

                # Send email notification to the user
                now = timezone.now()
                # Get deletion request date (approximation)
                request_date = now - timedelta(days=1)

                try:
                    template = EmailTemplate.objects.get(
                        name="opportunity_deletion_rejected", language="en"
                    )

                    context = {
                        "user": opportunity.created_by,
                        "opportunity": opportunity,
                        "request_date": request_date,
                        "rejection_date": now,
                        "rejection_reason": rejection_reason,
                    }

                    subject = render_email_template_string(template.subject, context)
                    html_message = render_email_template_with_base(template.content, context)
                    plain_message = strip_tags(html_message)

                except EmailTemplate.DoesNotExist:
                    # Fallback to static template
                    subject = "Opportunity Deletion Request Rejected"
                    html_message = render_to_string(
                        "emails/opportunity_deletion_rejected.html",
                        {
                            "user": opportunity.created_by,
                            "opportunity": opportunity,
                            "request_date": request_date,
                            "rejection_date": now,
                            "rejection_reason": rejection_reason,
                        },
                    )
                    plain_message = strip_tags(html_message)

                send_email_task.delay(
                    subject,
                    plain_message,
                    [opportunity.created_by.email],
                    html_message=html_message,
                )

            self.message_user(request, f"{updated} deletion request(s) successfully rejected.")
            return
        else:
            # Display a form to enter rejection reason
            context = {
                "title": "Enter Rejection Reason",
                "queryset": queryset,
                "opts": self.model._meta,
                "action_checkbox_name": admin.helpers.ACTION_CHECKBOX_NAME,
                "media": self.media,
            }
            return render(
                request,
                "admin/opportunity/rejection_reason_form.html",
                context,
            )

    reject_deletion_requests.short_description = "Reject selected deletion requests"

    class Media:
        js = ("admin/js/approve_reject_opportunity.js", "admin/js/handle_deletion_requests.js")


# Register the custom admin classes
admin.site.register(VolunteerOpportunity, VolunteerOpportunityAdmin)
admin.site.register(LearnServeOpportunity, LearnServeOpportunityAdmin)
