from __future__ import annotations

from django import forms
from django.contrib import admin
from django.contrib.admin.widgets import AdminFileWidget
from django.http import JsonResponse
from django.shortcuts import render
from django.urls import path
from django.urls import reverse
from django.utils import timezone
from django.utils.html import format_html
from django.views.decorators.csrf import csrf_exempt

from .constants import DeletionStatusChoices
from .models import LearnServeOpportunity
from .models import OpportunityImage
from .models import OpportunitySponsorImage
from .models import VolunteerOpportunity
from apps.authentication.models import CustomUser
from apps.authentication.tasks import send_dynamic_email
from apps.base.models import MasterChoice
from apps.notification.utils import create_notification_for_users
from apps.organizationprofile.constants import OrganizationStatusChoices
from apps.organizationprofile.models import OrganizationProfile
from apps.organizationprofile.models import OrganizationStatistics
from apps.volunteerprofile.models import VolunteerStatistics
from apps.opportunity.serializers import fetch_location_from_google_api


class TruncatedAdminFileWidget(AdminFileWidget):
    """Custom widget to truncate long file paths in the admin interface."""

    def get_context(self, name, value, attrs):
        context = super().get_context(name, value, attrs)
        if context["widget"]["is_initial"]:
            original_value = context["widget"]["value"]

            class TruncatedFile:
                def __init__(self, file):
                    self.file = file

                def __str__(self):
                    # Return only the filename instead of full path
                    import os

                    return os.path.basename(str(self.file))

                @property
                def url(self):
                    return self.file.url

            context["widget"]["value"] = TruncatedFile(original_value)
        return context


class OpportunityImageInline(admin.TabularInline):
    model = OpportunityImage
    extra = 1
    fields = ("image", "is_after_completed")

    def formfield_for_dbfield(self, db_field, **kwargs):
        if db_field.name == "image":
            kwargs["widget"] = TruncatedAdminFileWidget
        return super().formfield_for_dbfield(db_field, **kwargs)


class OrganizationCompanyNameChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, obj):
        return obj.company_name or str(obj)


_sponsor_org_queryset = (
    OrganizationProfile.objects.filter(
        is_deleted=False,
        organization_status=OrganizationStatusChoices.APPROVED,
    )
    .exclude(_organizer_type__value_en="Volunteer Team")
    .exclude(user__is_banned=True)
    .select_related("user")
)


class SponsorInlineForm(forms.ModelForm):
    organization = OrganizationCompanyNameChoiceField(
        queryset=_sponsor_org_queryset,
        required=False,
        label="Organization",
    )

    class Meta:
        model = OpportunitySponsorImage
        fields = ("organization",)


class VolunteerOpportunitySponsorInline(admin.TabularInline):
    model = OpportunitySponsorImage
    form = SponsorInlineForm
    extra = 1
    fields = ("organization",)
    verbose_name = "Sponsor"
    verbose_name_plural = "Opportunity Sponsors"
    fk_name = "volunteer_opportunity"

    def get_queryset(self, request):
        return super().get_queryset(request).filter(
            volunteer_opportunity__isnull=False
        )


class LearnServeOpportunitySponsorInline(admin.TabularInline):
    model = OpportunitySponsorImage
    form = SponsorInlineForm
    extra = 1
    fields = ("organization",)
    verbose_name = "Sponsor"
    verbose_name_plural = "Opportunity Sponsors"
    fk_name = "learn_serve_opportunity"

    def get_queryset(self, request):
        return super().get_queryset(request).filter(
            learn_serve_opportunity__isnull=False
        )


class UserEmailModelChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, obj):
        return getattr(obj, "email", str(obj))


class OpportunityStatusListFilter(admin.SimpleListFilter):
    title = 'Opportunity status'
    parameter_name = 'opportunity_status'

    def lookups(self, request, model_admin):
        from .constants import OpportunityStatusChoices
        return [
            (choice.value, choice.label)
            for choice in OpportunityStatusChoices
            if choice != OpportunityStatusChoices.CANCELLED
        ]

    def queryset(self, request, queryset):
        if self.value():
            return queryset.filter(opportunity_status=self.value())
        return queryset


class CreatedByListFilter(admin.SimpleListFilter):
    title = 'Created by'
    parameter_name = 'created_by'

    def lookups(self, request, model_admin):
        from apps.authentication.models import CustomUser
        users = CustomUser.objects.filter(user_type__in=["organization", "volunteer_team"])
        return [(user.id, user.email) for user in users]

    def queryset(self, request, queryset):
        if self.value():
            return queryset.filter(created_by_id=self.value())
        return queryset


class VolunteerOpportunityAdminForm(forms.ModelForm):
    """Custom form to remove icons from ForeignKey and ManyToMany fields."""

    created_by = UserEmailModelChoiceField(
        queryset=None, required=True, label="Created by"  # Will be set in __init__
    )
    _gender = forms.ModelChoiceField(
        queryset=MasterChoice.objects.filter(choice_type__name="opportunity_gender"),
        required=False,
        label="Gender",
    )
    _interests = forms.ModelMultipleChoiceField(
        queryset=MasterChoice.objects.filter(
            choice_type__name="volunteer_opportunity_interest"
        ),
        required=False,
        label="Interests",
    )
    link = forms.URLField(required=False, label="Whatsapp Link")

    class Meta:
        model = VolunteerOpportunity
        fields = "__all__"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Import here to avoid circular import
        from apps.authentication.models import CustomUser

        # Set queryset for created_by to organization and volunteer team users
        self.fields["created_by"].queryset = CustomUser.objects.filter(
            user_type__in=["organization", "volunteer_team"]
        )


class VolunteerOpportunityAdmin(admin.ModelAdmin):
    form = VolunteerOpportunityAdminForm
    list_display = (
        "id",
        "title_en",
        "created_by_email",
        "approval_status_display",
        "approval_button",
        "deletion_status_display",
        "deletion_button",
    )
    exclude = ("interests", "is_interview_needed", "opportunity_nationality")
    readonly_fields = ("location_en", "location_ar", "volunteer_hours_per_day")
    list_filter = (
        OpportunityStatusListFilter,
        "approval_status",
        "deletion_status",
        "is_deleted",
        "created_at",
        CreatedByListFilter,
    )
    inlines = [OpportunityImageInline, VolunteerOpportunitySponsorInline]

    def save_model(self, request, obj, form, change):
        if obj.latitude and obj.longitude:
            try:
                location_en, location_ar = fetch_location_from_google_api(obj.latitude, obj.longitude)
                obj.location_en = location_en
                obj.location_ar = location_ar
            except Exception:
                pass
        super().save_model(request, obj, form, change)

    def formfield_for_dbfield(self, db_field, **kwargs):
        if db_field.name == "license_image":
            kwargs["widget"] = TruncatedAdminFileWidget
        return super().formfield_for_dbfield(db_field, **kwargs)

    def get_queryset(self, request):
        return super().get_queryset(request).filter(is_deleted=False)

    def created_by_email(self, obj):
        return obj.created_by.email if obj.created_by else "-"
    created_by_email.short_description = "Created by"

    # actions = ["approve_deletion_requests", "reject_deletion_requests"]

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

        context = {
            "user": opportunity.created_by,
            "opportunity_title": opportunity.title_en,
        }

        send_dynamic_email(
            template_name="volunteer_opportunity_approval_email",
            user=opportunity.created_by,
            context=context,
        )

        # NOTIFICATION_KEY: VOLUNTEER_OPPORTUNITY_APPROVED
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

                context = {
                    "user": opportunity.created_by,
                    "opportunity_title": opportunity.title_en,
                    "rejection_reason": rejection_reason,
                }

                send_dynamic_email(
                    template_name="opportunity_rejection_email",
                    user=opportunity.created_by,
                    context=context,
                )

                # NOTIFICATION_KEY: VOLUNTEER_OPPORTUNITY_REJECTED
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
            opportunity.created_by.volunteer_profile.opportunities_organized -= 0
            opportunity.created_by.volunteer_profile.save()

            event_date = getattr(opportunity, "start_date", None) or timezone.now().date()
            stats, created = VolunteerStatistics.objects.get_or_create(
                user=opportunity.created_by,
                year=event_date.year,
                month=event_date.month,
                defaults={"opportunities_organized": 0},
            )
            if not created:
                stats.opportunities_organized -= 0
                stats.save()

        if opportunity.created_by.user_type == "organization":
            event_date = getattr(opportunity, "start_date", None) or timezone.now().date()
            stats, created = OrganizationStatistics.objects.get_or_create(
                user=opportunity.created_by,
                year=event_date.year,
                month=event_date.month,
                defaults={
                    "organization_hours": 0,
                    "vol_opportunity_organized": 0,
                    "learn_opportunity_organized": 0,
                },
            )
            if not created:
                stats.vol_opportunity_organized -= 0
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
        context_creator = {
            "user": opportunity.created_by,
            "opportunity": opportunity,
            # Note: request_date and approval_date are not included as they were approximations
        }

        send_dynamic_email(
            template_name="opportunity_deletion_approved",
            user=opportunity.created_by,
            context=context_creator,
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

            context_registered = {
                "opportunity": opportunity,
                # Note: deletion_date is not included as it was an approximation
            }

            for user in registered_users:
                send_dynamic_email(
                    template_name="opportunity_deleted_notification",
                    user=user,
                    context=context_registered,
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
            context = {
                "user": opportunity.created_by,
                "opportunity": opportunity,
                "rejection_reason": rejection_reason,
                # Note: request_date and rejection_date are not included as they were approximations
            }

            send_dynamic_email(
                template_name="opportunity_deletion_rejected",
                user=opportunity.created_by,
                context=context,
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

                event_date = getattr(opportunity, "start_date", None) or timezone.now().date()
                stats, created = VolunteerStatistics.objects.get_or_create(
                    user=opportunity.created_by,
                    year=event_date.year,
                    month=event_date.month,
                    defaults={"opportunities_organized": 0},
                )
                if not created:
                    stats.opportunities_organized -= 0
                    stats.save()

            if opportunity.created_by.user_type == "organization":
                event_date = getattr(opportunity, "start_date", None) or timezone.now().date()
                stats, created = OrganizationStatistics.objects.get_or_create(
                    user=opportunity.created_by,
                    year=event_date.year,
                    month=event_date.month,
                    defaults={
                        "organization_hours": 0,
                        "vol_opportunity_organized": 0,
                        "learn_opportunity_organized": 0,
                    },
                )
                if not created:
                    stats.vol_opportunity_organized -= 0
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
            context_creator = {
                "user": opportunity.created_by,
                "opportunity": opportunity,
                # Note: request_date and approval_date are not included as they were approximations
            }

            send_dynamic_email(
                template_name="opportunity_deletion_approved",
                user=opportunity.created_by,
                context=context_creator,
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

                context_registered = {
                    "opportunity": opportunity,
                    # Note: deletion_date is not included as it was an approximation
                }

                for user in registered_users:
                    send_dynamic_email(
                        template_name="opportunity_deleted_notification",
                        user=user,
                        context=context_registered,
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
                context = {
                    "user": opportunity.created_by,
                    "opportunity": opportunity,
                    "rejection_reason": rejection_reason,
                    # Note: request_date and rejection_date are not included as they were approximations
                }

                send_dynamic_email(
                    template_name="opportunity_deletion_rejected",
                    user=opportunity.created_by,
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
                "admin/opportunity/rejection_reason_form.html",
                context,
            )

    reject_deletion_requests.short_description = "Reject selected deletion requests"

    def has_delete_permission(self, request, obj=None):
        # Allow deletion
        return True

    class Media:
        js = ("admin/js/approve_reject_opportunity.js", "admin/js/handle_deletion_requests.js")


class LearnServeOpportunityAdminForm(forms.ModelForm):
    """Custom form to remove icons from ForeignKey and ManyToMany fields."""

    created_by = UserEmailModelChoiceField(
        queryset=None, required=True, label="Created by"  # Will be set in __init__
    )
    _learning_type = forms.ModelChoiceField(
        queryset=MasterChoice.objects.filter(choice_type__name="learning_type"),
        required=False,
        label="Learning type",
    )
    _gender = forms.ModelChoiceField(
        queryset=MasterChoice.objects.filter(choice_type__name="opportunity_gender"),
        required=False,
        label="Gender",
    )
    _format = forms.ModelChoiceField(
        queryset=MasterChoice.objects.filter(choice_type__name="learn_serve_format"),
        required=False,
        label="Format",
    )
    _certificate_type = forms.ModelChoiceField(
        queryset=MasterChoice.objects.filter(choice_type__name="learn_serve_certificate_type"),
        required=False,
        label="Certificate type",
    )
    _interests = forms.ModelMultipleChoiceField(
        queryset=MasterChoice.objects.filter(
            choice_type__name="learnserve_opportunity_interest"
        ),
        required=False,
        label="Interests",
    )
    link = forms.URLField(required=False, label="Meeting Link")

    class Meta:
        model = LearnServeOpportunity
        fields = "__all__"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Import here to avoid circular import
        from apps.authentication.models import CustomUser

        # Set queryset for created_by to organization and volunteer team users
        self.fields["created_by"].queryset = CustomUser.objects.filter(
            user_type__in=["organization", "volunteer_team"]
        )


class LearnServeOpportunityAdmin(admin.ModelAdmin):
    form = LearnServeOpportunityAdminForm
    list_display = (
        "id",
        "title_en",
        "created_by_email",
        "approval_status_display",
        "approval_button",
        "deletion_status_display",
        "deletion_button",
    )
    exclude = ("interests", "opportunity_nationality")
    readonly_fields = ("location_en", "location_ar")
    list_filter = (
        OpportunityStatusListFilter,
        "approval_status",
        "deletion_status",
        "is_deleted",
        "created_at",
        CreatedByListFilter,
    )
    inlines = [OpportunityImageInline, LearnServeOpportunitySponsorInline]

    def save_model(self, request, obj, form, change):
        if obj.latitude and obj.longitude:
            try:
                location_en, location_ar = fetch_location_from_google_api(obj.latitude, obj.longitude)
                obj.location_en = location_en
                obj.location_ar = location_ar
            except Exception:
                pass
        super().save_model(request, obj, form, change)

    def formfield_for_dbfield(self, db_field, **kwargs):
        if db_field.name == "license_image":
            kwargs["widget"] = TruncatedAdminFileWidget
        return super().formfield_for_dbfield(db_field, **kwargs)

    def get_queryset(self, request):
        return super().get_queryset(request).filter(is_deleted=False)

    def created_by_email(self, obj):
        return obj.created_by.email if obj.created_by else "-"
    created_by_email.short_description = "Created by"

    # actions = ["approve_deletion_requests", "reject_deletion_requests"]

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

        context = {
            "user": opportunity.created_by,
            "opportunity_title": opportunity.title_en,
        }

        send_dynamic_email(
            template_name="learn_share_opportunity_approval_email",
            user=opportunity.created_by,
            context=context,
        )

        # NOTIFICATION_KEY: LEARN_SHARE_OPPORTUNITY_APPROVED
        create_notification_for_users(
            title_en="Learn & Share Opportunity Approved",
            title_ar='تمت الموافقة على فرصة "تعلم و شارك"',
            message_en=f"Your learn & Share opportunity '{opportunity.title_en}' has been approved.",
            message_ar=f"تمت الموافقة على فرصة \"تعلم و شارك\" '{opportunity.title_ar}'.",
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

            context = {
                "user": opportunity.created_by,
                "opportunity_title": opportunity.title_en,
                "rejection_reason": rejection_reason,
            }

            send_dynamic_email(
                template_name="opportunity_rejection_email",
                user=opportunity.created_by,
                context=context,
            )

            # NOTIFICATION_KEY: LEARN_SHARE_OPPORTUNITY_REJECTED
            create_notification_for_users(
                title_en="Learn & Share Opportunity Rejected",
                title_ar='تم رفض فرصة "تعلم و شارك"',
                message_en=f"Your learn & Share opportunity '{opportunity.title_en}' has been rejected. Reason: {rejection_reason}",
                message_ar=f"تم رفض فرصة \"تعلم و شارك\" '{opportunity.title_ar}'. السبب: {rejection_reason}",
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
            opportunity.created_by.volunteer_profile.opportunities_organized -= 0
            opportunity.created_by.volunteer_profile.save()

            event_date = getattr(opportunity, "start_date", None) or timezone.now().date()
            stats, created = VolunteerStatistics.objects.get_or_create(
                user=opportunity.created_by,
                year=event_date.year,
                month=event_date.month,
                defaults={"opportunities_organized": 0},
            )
            if not created:
                stats.opportunities_organized -= 0
                stats.save()

        if opportunity.created_by.user_type == "organization":
            event_date = getattr(opportunity, "start_date", None) or timezone.now().date()
            stats, created = OrganizationStatistics.objects.get_or_create(
                user=opportunity.created_by,
                year=event_date.year,
                month=event_date.month,
                defaults={
                    "organization_hours": 0,
                    "vol_opportunity_organized": 0,
                    "learn_opportunity_organized": 0,
                },
            )
            if not created:
                stats.learn_opportunity_organized -= 0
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
        context_creator = {
            "user": opportunity.created_by,
            "opportunity": opportunity,
            # Note: request_date and approval_date are not included as they were approximations
        }

        send_dynamic_email(
            template_name="opportunity_deletion_approved",
            user=opportunity.created_by,
            context=context_creator,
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

            context_registered = {
                "opportunity": opportunity,
                # Note: deletion_date is not included as it was an approximation
            }

            for user in registered_users:
                send_dynamic_email(
                    template_name="opportunity_deleted_notification",
                    user=user,
                    context=context_registered,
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
            context = {
                "user": opportunity.created_by,
                "opportunity": opportunity,
                "rejection_reason": rejection_reason,
                # Note: request_date and rejection_date are not included as they were approximations
            }

            send_dynamic_email(
                template_name="opportunity_deletion_rejected",
                user=opportunity.created_by,
                context=context,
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
                opportunity.created_by.volunteer_profile.opportunities_organized -= 0
                opportunity.created_by.volunteer_profile.save()

                event_date = getattr(opportunity, "start_date", None) or timezone.now().date()
                stats, created = VolunteerStatistics.objects.get_or_create(
                    user=opportunity.created_by,
                    year=event_date.year,
                    month=event_date.month,
                    defaults={"opportunities_organized": 0},
                )
                if not created:
                    stats.opportunities_organized -= 0
                    stats.save()

            if opportunity.created_by.user_type == "organization":
                event_date = getattr(opportunity, "start_date", None) or timezone.now().date()
                stats, created = OrganizationStatistics.objects.get_or_create(
                    user=opportunity.created_by,
                    year=event_date.year,
                    month=event_date.month,
                    defaults={
                        "organization_hours": 0,
                        "vol_opportunity_organized": 0,
                        "learn_opportunity_organized": 0,
                    },
                )
                if not created:
                    stats.learn_opportunity_organized -= 0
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
            context_creator = {
                "user": opportunity.created_by,
                "opportunity": opportunity,
                # Note: request_date and approval_date are not included as they were approximations
            }

            send_dynamic_email(
                template_name="opportunity_deletion_approved",
                user=opportunity.created_by,
                context=context_creator,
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

                context_registered = {
                    "opportunity": opportunity,
                    # Note: deletion_date is not included as it was an approximation
                }

                for user in registered_users:
                    send_dynamic_email(
                        template_name="opportunity_deleted_notification",
                        user=user,
                        context=context_registered,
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
                context = {
                    "user": opportunity.created_by,
                    "opportunity": opportunity,
                    "rejection_reason": rejection_reason,
                    # Note: request_date and rejection_date are not included as they were approximations
                }

                send_dynamic_email(
                    template_name="opportunity_deletion_rejected",
                    user=opportunity.created_by,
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
                "admin/opportunity/rejection_reason_form.html",
                context,
            )

    reject_deletion_requests.short_description = "Reject selected deletion requests"

    def has_delete_permission(self, request, obj=None):
        # Allow deletion
        return True

    class Media:
        js = ("admin/js/approve_reject_opportunity.js", "admin/js/handle_deletion_requests.js")


# Register the custom admin classes
admin.site.register(VolunteerOpportunity, VolunteerOpportunityAdmin)
admin.site.register(LearnServeOpportunity, LearnServeOpportunityAdmin)
