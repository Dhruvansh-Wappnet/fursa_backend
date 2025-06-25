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
from .models import Event
from .models import EventImage
from .models import EventSponsorImage
from apps.authentication.tasks import send_email_task
from apps.email_template.models import EmailTemplate
from apps.email_template.utils import render_email_template_string
from apps.email_template.utils import render_email_template_with_base
from apps.notification.utils import create_notification_for_users
from apps.organizationprofile.constants import OrganizationStatusChoices


class EventImageInline(admin.TabularInline):
    model = EventImage
    extra = 1


class EventSponsorImageInline(admin.TabularInline):
    model = EventSponsorImage
    extra = 1


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = [
        "id",
        "title_en",
        "title_ar",
        "event_type",
        "start_date",
        "end_date",
        "approval_status_display",
        "approval_button",
        "deletion_status_display",
        "deletion_button",
    ]
    list_filter = [
        "approval_status",
        "deletion_status",
        "event_type",
        "start_date",
        "end_date",
        "is_deleted",
    ]
    search_fields = ["title_en", "title_ar", "description_en", "description_ar"]
    inlines = [EventImageInline, EventSponsorImageInline]
    readonly_fields = [
        "approval_status",
        "rejected_reason",
        "deletion_status",
        "deletion_rejected_reason",
    ]

    actions = ["approve_deletion_requests", "reject_deletion_requests"]

    def approval_status_display(self, obj):
        return obj.approval_status.capitalize()

    approval_status_display.short_description = "Approval Status"

    def deletion_status_display(self, obj):
        return obj.deletion_status.capitalize()

    deletion_status_display.short_description = "Deletion Status"

    def approval_button(self, obj):
        if obj.approval_status == OrganizationStatusChoices.PENDING:
            approve_url = reverse("admin:event_event_approve", args=[obj.id])
            reject_url = reverse("admin:event_event_reject", args=[obj.id])
            return format_html(
                '<button type="button" class="verify button" data-approve-url="{}" data-reject-url="{}">Verify</button>',
                approve_url,
                reject_url,
            )
        return ""

    approval_button.short_description = "Approval Action"

    def deletion_button(self, obj):
        if obj.deletion_status == DeletionStatusChoices.PENDING:
            approve_url = reverse("admin:approve_event_deletion", args=[obj.id])
            reject_url = reverse("admin:reject_event_deletion", args=[obj.id])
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
                "<int:event_id>/approve/",
                self.admin_site.admin_view(self.approve_event),
                name="event_event_approve",
            ),
            path(
                "<int:event_id>/reject/",
                self.admin_site.admin_view(self.reject_event),
                name="event_event_reject",
            ),
            path(
                "approve-deletion/<int:event_id>/",
                self.admin_site.admin_view(self.approve_deletion),
                name="approve_event_deletion",
            ),
            path(
                "reject-deletion/<int:event_id>/",
                self.admin_site.admin_view(self.reject_deletion),
                name="reject_event_deletion",
            ),
        ]
        return custom_urls + urls

    def approve_event(self, request, event_id):
        """Approve event"""
        event = Event.objects.get(id=event_id)
        event.approval_status = OrganizationStatusChoices.APPROVED
        event.rejected_reason = None
        event.save()

        try:
            template = EmailTemplate.objects.get(name="event_approval_email", language="en")
            context = {
                "user": event.created_by.user,
                "event_title": event.title_en,
            }
            subject = render_email_template_string(template.subject, context)
            html_message = render_email_template_with_base(template.content, context)
            plain_message = strip_tags(html_message)
        except EmailTemplate.DoesNotExist:
            subject = "Event Approved"
            html_message = render_to_string(
                "event/event_approval_email.html",
                {"user": event.created_by.user, "event_title": event.title_en},
            )
            plain_message = f"Dear {event.created_by.user.first_name},\n\nYour event '{event.title_en}' has been approved.\n\nThank you for your contribution!"

        # Send email
        send_email_task.delay(
            subject=subject,
            plain_message=plain_message,
            recipient_list=[event.created_by.user.email],
            html_message=html_message,
        )

        # Create notification
        create_notification_for_users(
            title_en="Event Approved",
            title_ar="تمت الموافقة على الحدث",
            message_en=f"Your event '{event.title_en}' has been approved.",
            message_ar=f"تمت الموافقة على حدثك '{event.title_ar}'.",
            user_ids=[event.created_by.user.id],
        )

        return JsonResponse({"success": True, "message": "Event approved successfully."})

    @csrf_exempt
    def reject_event(self, request, event_id):
        """Reject event"""
        if request.method == "POST":
            rejection_reason = request.POST.get("reason", "").strip()
            if not rejection_reason:
                return JsonResponse({"error": "Rejection reason is required."}, status=400)

            try:
                event = Event.objects.get(id=event_id)
                event.approval_status = OrganizationStatusChoices.REJECTED
                event.rejected_reason = rejection_reason
                event.save()

                try:
                    template = EmailTemplate.objects.get(
                        name="event_rejection_email", language="en"
                    )
                    context = {
                        "user": event.created_by.user,
                        "event_title": event.title_en,
                        "rejection_reason": rejection_reason,
                    }
                    subject = render_email_template_string(template.subject, context)
                    html_message = render_email_template_with_base(template.content, context)
                    plain_message = strip_tags(html_message)
                except EmailTemplate.DoesNotExist:
                    subject = "Event Rejected"
                    html_message = render_to_string(
                        "event/event_rejection_email.html",
                        {
                            "user": event.created_by.user,
                            "event_title": event.title_en,
                            "rejection_reason": rejection_reason,
                        },
                    )
                    plain_message = f"Dear {event.created_by.user.first_name},\n\nYour event '{event.title_en}' has been rejected.\n\nReason: {rejection_reason}\n\nIf you have any questions, please feel free to contact us."

                # Send email
                send_email_task.delay(
                    subject=subject,
                    plain_message=plain_message,
                    recipient_list=[event.created_by.user.email],
                    html_message=html_message,
                )

                # Create notification
                create_notification_for_users(
                    title_en="Event Rejected",
                    title_ar="تم رفض الحدث",
                    message_en=f"Your event '{event.title_en}' has been rejected. Reason: {rejection_reason}",
                    message_ar=f"تم رفض حدثك '{event.title_ar}'. السبب: {rejection_reason}",
                    user_ids=[event.created_by.user.id],
                )

                return JsonResponse(
                    {"success": True, "message": "Event rejected successfully."}
                )
            except Event.DoesNotExist:
                return JsonResponse({"error": "Event not found."}, status=404)

        return JsonResponse({"error": "Invalid request method."}, status=405)

    def approve_deletion(self, request, event_id):
        """Approve event deletion request"""
        event = Event.objects.get(id=event_id)
        event.deletion_status = DeletionStatusChoices.APPROVED
        event.is_deleted = True
        event.save()

        # Send notification to the creator
        title_en = "Event Deletion Request Approved"
        title_ar = "تمت الموافقة على طلب حذف الحدث"
        message_en = f"Your request to delete event '{event.title_en}' has been approved."
        message_ar = f"تمت الموافقة على طلبك لحذف الحدث '{event.title_ar}'."

        create_notification_for_users(
            title_en=title_en,
            title_ar=title_ar,
            message_en=message_en,
            message_ar=message_ar,
            user_ids=[event.created_by.user.id],
        )

        # Send email notification to the creator
        now = timezone.now()
        # Get deletion request date (approximation)
        request_date = now - timedelta(days=1)

        context = {
            "user": event.created_by.user,
            "event": event,
            "request_date": request_date,
            "approval_date": now,
        }

        try:
            template = EmailTemplate.objects.get(name="event_deletion_approved", language="en")
            subject = render_email_template_string(template.subject, context)
            html_message = render_email_template_with_base(template.content, context)
            plain_message = strip_tags(html_message)
        except EmailTemplate.DoesNotExist:
            subject = title_en  # fallback subject
            html_message = render_to_string("emails/event_deletion_approved.html", context)
            plain_message = strip_tags(html_message)

        send_email_task.delay(
            subject,
            plain_message,
            [event.created_by.user.email],
            html_message=html_message,
        )

        # Get all registered users for this event via registrations
        registrations = event.event_registrations.filter(is_deleted=False)
        if registrations.exists():
            # Extract user IDs from registrations
            registered_user_ids = list(registrations.values_list("user_id", flat=True))

            # Create notification for registered users
            reg_title_en = "Event Deleted"
            reg_title_ar = "تم حذف الحدث"
            reg_message_en = f"The event '{event.title_en}' you registered for has been deleted by the organizer."
            reg_message_ar = f"تم حذف الحدث '{event.title_ar}' الذي سجلت فيه من قبل المنظم."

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

            context = {
                "event": event,
                "deletion_date": now,
            }

            try:
                template = EmailTemplate.objects.get(
                    name="event_deleted_notification", language="en"
                )
                subject = render_email_template_string(template.subject, context)
                html_message_reg = render_email_template_with_base(template.content, context)
                plain_message_reg = strip_tags(html_message_reg)
            except EmailTemplate.DoesNotExist:
                # Fallback to static template
                subject = reg_title_en
                html_message_reg = render_to_string(
                    "emails/event_deleted_notification.html", context
                )
                plain_message_reg = strip_tags(html_message_reg)

            for user in registered_users:
                send_email_task.delay(
                    subject,
                    plain_message_reg,
                    [user.email],
                    html_message=html_message_reg,
                )

        return JsonResponse(
            {"success": True, "message": "Deletion request approved successfully."}
        )

    @csrf_exempt
    def reject_deletion(self, request, event_id):
        """Reject event deletion request"""
        if request.method == "POST":
            rejection_reason = request.POST.get("reason", "").strip()
            if not rejection_reason:
                return JsonResponse({"error": "Rejection reason is required."}, status=400)

            event = Event.objects.get(id=event_id)
            event.deletion_status = DeletionStatusChoices.REJECTED
            event.deletion_rejected_reason = rejection_reason
            event.save()

            # Send notification to the user
            title_en = "Event Deletion Request Rejected"
            title_ar = "تم رفض طلب حذف الحدث"
            message_en = f"Your request to delete event '{event.title_en}' has been rejected."
            message_ar = f"تم رفض طلبك لحذف الحدث '{event.title_ar}'."

            if rejection_reason:
                message_en += f" Reason: {rejection_reason}"
                message_ar += f" السبب: {rejection_reason}"

            create_notification_for_users(
                title_en=title_en,
                title_ar=title_ar,
                message_en=message_en,
                message_ar=message_ar,
                user_ids=[event.created_by.user.id],
            )

            # Send email notification to the user
            now = timezone.now()
            # Get deletion request date (approximation)
            request_date = now - timedelta(days=1)

            context = {
                "user": event.created_by.user,
                "event": event,
                "request_date": request_date,
                "rejection_date": now,
                "rejection_reason": rejection_reason,
            }

            try:
                template = EmailTemplate.objects.get(
                    name="event_deletion_rejected", language="en"
                )
                subject = render_email_template_string(template.subject, context)
                html_message = render_email_template_with_base(template.content, context)
                plain_message = strip_tags(html_message)
            except EmailTemplate.DoesNotExist:
                subject = title_en  # fallback
                html_message = render_to_string("emails/event_deletion_rejected.html", context)
                plain_message = strip_tags(html_message)

            send_email_task.delay(
                subject,
                plain_message,
                [event.created_by.user.email],
                html_message=html_message,
            )

            return JsonResponse(
                {"success": True, "message": "Deletion request rejected successfully."}
            )

        return JsonResponse({"error": "Invalid request method."}, status=405)

    def approve_deletion_requests(self, request, queryset):
        updated = 0
        for event in queryset.filter(deletion_status=DeletionStatusChoices.PENDING):
            event.deletion_status = DeletionStatusChoices.APPROVED
            event.is_deleted = True
            event.save()
            updated += 1

            # Send notification to the creator
            title_en = "Event Deletion Request Approved"
            title_ar = "تمت الموافقة على طلب حذف الحدث"
            message_en = f"Your request to delete event '{event.title_en}' has been approved."
            message_ar = f"تمت الموافقة على طلبك لحذف الحدث '{event.title_ar}'."

            create_notification_for_users(
                title_en=title_en,
                title_ar=title_ar,
                message_en=message_en,
                message_ar=message_ar,
                user_ids=[event.created_by.user.id],
            )

            # Send email notification to the creator
            now = timezone.now()
            # Get deletion request date (approximation)
            request_date = now - timedelta(days=1)

            context = {
                "user": event.created_by.user,
                "event": event,
                "request_date": request_date,
                "approval_date": now,
            }

            try:
                template = EmailTemplate.objects.get(
                    name="event_deletion_approved", language="en"
                )
                subject = render_email_template_string(template.subject, context)
                html_message = render_email_template_with_base(template.content, context)
                plain_message = strip_tags(html_message)
            except EmailTemplate.DoesNotExist:
                subject = title_en  # fallback subject
                html_message = render_to_string("emails/event_deletion_approved.html", context)
                plain_message = strip_tags(html_message)

            send_email_task.delay(
                subject,
                plain_message,
                [event.created_by.user.email],
                html_message=html_message,
            )

            # Get all registered users for this event via registrations
            registrations = event.event_registrations.filter(is_deleted=False)
            if registrations.exists():
                # Extract user IDs from registrations
                registered_user_ids = list(registrations.values_list("user_id", flat=True))

                # Create notification for registered users
                reg_title_en = "Event Deleted"
                reg_title_ar = "تم حذف الحدث"
                reg_message_en = f"The event '{event.title_en}' you registered for has been deleted by the organizer."
                reg_message_ar = (
                    f"تم حذف الحدث '{event.title_ar}' الذي سجلت فيه من قبل المنظم."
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

                context = {
                    "event": event,
                    "deletion_date": now,
                }

                try:
                    template = EmailTemplate.objects.get(
                        name="event_deleted_notification", language="en"
                    )
                    subject = render_email_template_string(template.subject, context)
                    html_message_reg = render_email_template_with_base(
                        template.content, context
                    )
                    plain_message_reg = strip_tags(html_message_reg)
                except EmailTemplate.DoesNotExist:
                    # Fallback to static template
                    subject = reg_title_en
                    html_message_reg = render_to_string(
                        "emails/event_deleted_notification.html", context
                    )
                    plain_message_reg = strip_tags(html_message_reg)

                for user in registered_users:
                    send_email_task.delay(
                        subject,
                        plain_message_reg,
                        [user.email],
                        html_message=html_message_reg,
                    )

        self.message_user(
            request, f"{updated} deletion request(s) successfully approved and events deleted."
        )

    approve_deletion_requests.short_description = "Approve selected deletion requests"

    def reject_deletion_requests(self, request, queryset):
        if request.POST.get("rejection_reason"):
            rejection_reason = request.POST.get("rejection_reason")
            updated = 0
            for event in queryset.filter(deletion_status=DeletionStatusChoices.PENDING):
                event.deletion_status = DeletionStatusChoices.REJECTED
                event.deletion_rejected_reason = rejection_reason
                event.save()
                updated += 1

                # Send notification to the user
                title_en = "Event Deletion Request Rejected"
                title_ar = "تم رفض طلب حذف الحدث"
                message_en = (
                    f"Your request to delete event '{event.title_en}' has been rejected."
                )
                message_ar = f"تم رفض طلبك لحذف الحدث '{event.title_ar}'."

                if rejection_reason:
                    message_en += f" Reason: {rejection_reason}"
                    message_ar += f" السبب: {rejection_reason}"

                create_notification_for_users(
                    title_en=title_en,
                    title_ar=title_ar,
                    message_en=message_en,
                    message_ar=message_ar,
                    user_ids=[event.created_by.user.id],
                )

                # Send email notification to the user
                now = timezone.now()
                # Get deletion request date (approximation)
                request_date = now - timedelta(days=1)

                context = {
                    "user": event.created_by.user,
                    "event": event,
                    "request_date": request_date,
                    "rejection_date": now,
                    "rejection_reason": rejection_reason,
                }

                try:
                    template = EmailTemplate.objects.get(
                        name="event_deletion_rejected", language="en"
                    )
                    subject = render_email_template_string(template.subject, context)
                    html_message = render_email_template_with_base(template.content, context)
                    plain_message = strip_tags(html_message)
                except EmailTemplate.DoesNotExist:
                    subject = title_en  # fallback
                    html_message = render_to_string(
                        "emails/event_deletion_rejected.html", context
                    )
                    plain_message = strip_tags(html_message)

                send_email_task.delay(
                    subject,
                    plain_message,
                    [event.created_by.user.email],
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
                "admin/event/rejection_reason_form.html",
                context,
            )

    reject_deletion_requests.short_description = "Reject selected deletion requests"

    class Media:
        js = ("admin/js/approve_reject_event.js", "admin/js/handle_deletion_requests.js")
