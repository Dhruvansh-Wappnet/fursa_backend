from __future__ import annotations

from django import forms
from django.contrib import admin
from django.http import JsonResponse
from django.shortcuts import render
from django.urls import path
from django.urls import reverse
from django.utils.html import format_html
from django.views.decorators.csrf import csrf_exempt

from .constants import DeletionStatusChoices
from .models import Event
from .models import EventImage
from .models import EventSponsorImage
from apps.authentication.tasks import send_dynamic_email
from apps.base.models import MasterChoice
from apps.notification.utils import create_notification_for_users
from apps.organizationprofile.constants import OrganizationStatusChoices
from apps.organizationprofile.models import OrganizationProfile
from apps.opportunity.serializers import fetch_location_from_google_api


class OrganizationEmailModelChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, obj):
        try:
            return obj.user.email
        except AttributeError:
            return str(obj)


class EventAdminForm(forms.ModelForm):
    """Custom form to remove icons from ForeignKey fields."""

    created_by = OrganizationEmailModelChoiceField(
        queryset=OrganizationProfile.objects.filter(user__user_type__in=["organization", "volunteer_team"]),
        required=True,
        label="Created by"
    )
    gender = forms.ModelChoiceField(
        queryset=MasterChoice.objects.filter(choice_type__name="opportunity_gender"),
        required=False,
        label="Gender",
    )
    event_type = forms.ModelChoiceField(
        queryset=MasterChoice.objects.filter(choice_type__name="event_type"),
        required=False,
        label="Event type",
    )
    participation_type = forms.ModelChoiceField(
        queryset=MasterChoice.objects.filter(choice_type__name="event_participation_type"),
        required=False,
        label="Participation type",
    )
    _interests = forms.ModelMultipleChoiceField(
        queryset=MasterChoice.objects.filter(choice_type__name="event_interest"),
        required=False,
        label="Interests",
    )

    class Meta:
        model = Event
        fields = "__all__"


class EventSponsorImageInlineForm(forms.ModelForm):
    """Custom form to remove icons from organization field in inline."""

    organization = forms.ModelChoiceField(
        queryset=OrganizationProfile.objects.filter(
            is_deleted=False,
            organization_status=OrganizationStatusChoices.APPROVED,
        )
        .exclude(_organizer_type__value_en="Volunteer Team")
        .exclude(user__is_banned=True)
        .select_related("user"),
        required=False,
        label="Organization",
    )

    def label_from_instance(self, obj):
        return obj.company_name or str(obj)

    class Meta:
        model = EventSponsorImage
        fields = ("organization",)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["organization"].label_from_instance = (
            lambda obj: obj.company_name or str(obj)
        )


class CreatedByListFilter(admin.SimpleListFilter):
    title = 'Created by'
    parameter_name = 'created_by'

    def lookups(self, request, model_admin):
        orgs = OrganizationProfile.objects.filter(
            user__user_type__in=["organization", "volunteer_team"]
        ).select_related("user")
        return [(org.id, org.user.email) for org in orgs]

    def queryset(self, request, queryset):
        if self.value():
            return queryset.filter(created_by_id=self.value())
        return queryset


class EventImageInline(admin.TabularInline):
    model = EventImage
    extra = 1
    fields = ("image",)


class EventSponsorImageInline(admin.TabularInline):
    model = EventSponsorImage
    form = EventSponsorImageInlineForm
    extra = 1
    fields = ("organization",)
    verbose_name = "Sponsor"
    verbose_name_plural = "Event Sponsors"


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    form = EventAdminForm
    list_display = [
        "id",
        "title_en",
        "title_ar",
        "created_by_email",
        "event_type",
        "approval_status_display",
        "approval_button",
        "deletion_status_display",
        "deletion_button",
    ]
    list_filter = [
        "approval_status",
        "deletion_status",
        "event_type",
        "is_deleted",
        CreatedByListFilter,
    ]
    search_fields = ["title_en", "title_ar", "description_en", "description_ar"]
    inlines = [EventImageInline, EventSponsorImageInline]

    # Exclude fields that are not needed for events
    exclude = [
        "attendance_type",
        "due_date",
        "registration_required",
        "participants_needed",
        "paid_registration",
        "registration_fee",
        "license_image",
        "interests",  # Exclude old interests field, use _interests instead
    ]

    readonly_fields = [
        "approval_status",
        "rejected_reason",
        "deletion_status",
        "deletion_rejected_reason",
        "location_en",
        "location_ar",
    ]

    # actions = ["approve_deletion_requests", "reject_deletion_requests"]

    def get_queryset(self, request):
        return super().get_queryset(request).filter(is_deleted=False)

    def save_model(self, request, obj, form, change):
        if obj.latitude and obj.longitude:
            try:
                location_en, location_ar = fetch_location_from_google_api(obj.latitude, obj.longitude)
                obj.location_en = location_en
                obj.location_ar = location_ar
            except Exception:
                pass
        super().save_model(request, obj, form, change)

    def created_by_email(self, obj):
        return obj.created_by.user.email if obj.created_by else "-"

    created_by_email.short_description = "Created by"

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

        context = {
            "user": event.created_by.user,
            "event_title": event.title_en,
        }

        send_dynamic_email(
            template_name="event_approval_email",
            user=event.created_by.user,
            context=context,
        )

        # Create notification
        # NOTIFICATION_KEY: EVENT_APPROVED
        create_notification_for_users(
            title_en="Event Approved",
            title_ar="تمت الموافقة على الفعالية",
            message_en=f"Your event '{event.title_en}' has been approved.",
            message_ar=f"تمت الموافقة على فعاليتك '{event.title_ar}'.",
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

                context = {
                    "user": event.created_by.user,
                    "event_title": event.title_en,
                    "rejection_reason": rejection_reason,
                }

                send_dynamic_email(
                    template_name="event_rejection_email",
                    user=event.created_by.user,
                    context=context,
                )

                # Create notification
                # NOTIFICATION_KEY: EVENT_REJECTED
                create_notification_for_users(
                    title_en="Event Rejected",
                    title_ar="تم رفض الفعالية",
                    message_en=f"Your event '{event.title_en}' has been rejected. Reason: {rejection_reason}",
                    message_ar=f"تم رفض فعاليتك '{event.title_ar}'. السبب: {rejection_reason}",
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
        context_creator = {
            "user": event.created_by.user,
            "event": event,
            # Note: request_date and approval_date are not included as they were approximations
        }

        send_dynamic_email(
            template_name="event_deletion_approved",
            user=event.created_by.user,
            context=context_creator,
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
            context_registered = {
                "event": event,
                # Note: deletion_date is not included as it was an approximation
            }

            from django.contrib.auth import get_user_model

            User = get_user_model()
            registered_users = User.objects.filter(id__in=registered_user_ids)

            for user in registered_users:
                send_dynamic_email(
                    template_name="event_deleted_notification",
                    user=user,
                    context=context_registered,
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
            context = {
                "user": event.created_by.user,
                "event": event,
                "rejection_reason": rejection_reason,
                # Note: request_date and rejection_date are not included as they were approximations
            }

            send_dynamic_email(
                template_name="event_deletion_rejected",
                user=event.created_by.user,
                context=context,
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
            context_creator = {
                "user": event.created_by.user,
                "event": event,
                # Note: request_date and approval_date are not included as they were approximations
            }

            send_dynamic_email(
                template_name="event_deletion_approved",
                user=event.created_by.user,
                context=context_creator,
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
                context_registered = {
                    "event": event,
                    # Note: deletion_date is not included as it was an approximation
                }

                from django.contrib.auth import get_user_model

                User = get_user_model()
                registered_users = User.objects.filter(id__in=registered_user_ids)

                for user in registered_users:
                    send_dynamic_email(
                        template_name="event_deleted_notification",
                        user=user,
                        context=context_registered,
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
                context = {
                    "user": event.created_by.user,
                    "event": event,
                    "rejection_reason": rejection_reason,
                    # Note: request_date and rejection_date are not included as they were approximations
                }

                send_dynamic_email(
                    template_name="event_deletion_rejected",
                    user=event.created_by.user,
                    context=context,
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

    def has_delete_permission(self, request, obj=None):
        # Allow deletion
        return True

    class Media:
        js = ("admin/js/approve_reject_event.js", "admin/js/handle_deletion_requests.js")
