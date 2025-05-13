from __future__ import annotations

from django.contrib import admin
from django.http import JsonResponse
from django.template.loader import render_to_string
from django.urls import path
from django.urls import reverse
from django.utils.html import format_html
from django.views.decorators.csrf import csrf_exempt

from .models import Event
from .models import EventImage
from .models import EventSponsorImage
from apps.authentication.tasks import send_email_task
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
        "approval_status",
        "action_buttons",
    ]
    list_filter = ["approval_status", "event_type", "start_date", "end_date"]
    search_fields = ["title_en", "title_ar", "description_en", "description_ar"]
    inlines = [EventImageInline, EventSponsorImageInline]
    readonly_fields = ["approval_status", "rejected_reason"]

    def action_buttons(self, obj):
        if obj.approval_status == OrganizationStatusChoices.PENDING:
            approve_url = reverse("admin:event_event_approve", args=[obj.id])
            reject_url = reverse("admin:event_event_reject", args=[obj.id])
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
                "<int:event_id>/approve/",
                self.admin_site.admin_view(self.approve_event),
                name="event_event_approve",
            ),
            path(
                "<int:event_id>/reject/",
                self.admin_site.admin_view(self.reject_event),
                name="event_event_reject",
            ),
        ]
        return custom_urls + urls

    def approve_event(self, request, event_id):
        """Approve event"""
        event = Event.objects.get(id=event_id)
        event.approval_status = OrganizationStatusChoices.APPROVED
        event.rejected_reason = None
        event.save()

        # Render email content
        html_message = render_to_string(
            "event/event_approval_email.html",
            {"user": event.created_by.user, "event_title": event.title_en},
        )
        plain_message = f"Dear {event.created_by.user.first_name},\n\nYour event '{event.title_en}' has been approved.\n\nThank you for your contribution!"

        # Send approval email
        send_email_task.delay(
            subject="Event Approved",
            plain_message=plain_message,
            recipient_list=[event.created_by.user.email],
            html_message=html_message,
        )

        # Create notification for the event creator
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

                # Render email content
                html_message = render_to_string(
                    "event/event_rejection_email.html",
                    {
                        "user": event.created_by.user,
                        "event_title": event.title_en,
                        "rejection_reason": rejection_reason,
                    },
                )
                plain_message = f"Dear {event.created_by.user.first_name},\n\nYour event '{event.title_en}' has been rejected.\n\nReason: {rejection_reason}\n\nIf you have any questions, please feel free to contact us."

                # Send rejection email
                send_email_task.delay(
                    subject="Event Rejected",
                    plain_message=plain_message,
                    recipient_list=[event.created_by.user.email],
                    html_message=html_message,
                )

                # Create notification for the event creator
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

    class Media:
        js = ("admin/js/approve_reject_event.js",)
