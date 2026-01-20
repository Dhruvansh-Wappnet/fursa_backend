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
from django.contrib.admin import SimpleListFilter
from django.db.models import DecimalField
from django.db.models import OuterRef
from django.db.models import Subquery
from django.db.models import Sum
from django.db.models.functions import Coalesce
from django.utils import timezone
from django.utils.html import format_html

from .models import VolunteerProfile
from apps.volunteerprofile.models import VolunteerStatistics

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


class YearFilter(SimpleListFilter):
    """Custom year filter for viewing annual statistics"""

    title = "Statistics Year"
    parameter_name = "stats_year"

    def lookups(self, request, model_admin):
        # Get available years from statistics
        years = (
            VolunteerStatistics.objects.filter(month__isnull=False)
            .values_list("year", flat=True)
            .distinct()
            .order_by("-year")
        )

        # Add "All" option at the beginning
        choices = [("all", "All Years")]
        choices.extend([(year, str(year)) for year in years])

        return (
            choices
            if years
            else [("all", "All Years"), (timezone.now().year, str(timezone.now().year))]
        )

    def queryset(self, request, queryset):
        # This filter doesn't actually filter the queryset
        # It's just used to store the selected year for display purposes
        return queryset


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
        # "current_rank",
        "annual_hours",  # New: Shows hours for selected year
        "annual_badge",  # New: Shows badge for selected year
        # "total_volunteer_hours",
    )
    list_filter = (
        YearFilter,  # New: Year filter
        "_gender",
        "is_public",
        "is_verified",
        "organization",
        "current_badge",
    )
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

    def get_queryset(self, request):
        """Override to add sorting by annual hours and exclude deleted users"""
        qs = super().get_queryset(request)

        # Exclude volunteers whose user is deleted
        qs = qs.filter(user__is_deleted=False)

        # Get selected year from filter (default to 'all')
        selected_year = request.GET.get("stats_year", "all")

        if selected_year == "all":
            # Sort by total hours across ALL years
            total_hours_subquery = (
                VolunteerStatistics.objects.filter(
                    user=OuterRef("user"),
                    month__isnull=False,  # Only monthly records, all years
                )
                .values("user")
                .annotate(
                    total=Coalesce(Sum("volunteer_hours"), 0, output_field=DecimalField())
                )
                .values("total")[:1]
            )

            # Annotate queryset with total hours for sorting
            qs = qs.annotate(
                annual_hours_sort=Coalesce(
                    Subquery(total_hours_subquery, output_field=DecimalField()),
                    0,
                    output_field=DecimalField(),
                )
            )

            # Order by total hours (descending)
            qs = qs.order_by("-annual_hours_sort")
        else:
            try:
                selected_year = int(selected_year)
            except (ValueError, TypeError):
                # If invalid, show all without sorting
                return qs

            # Annotate with annual hours for the selected year
            annual_hours_subquery = (
                VolunteerStatistics.objects.filter(
                    user=OuterRef("user"),
                    year=selected_year,
                    month__isnull=False,  # Only monthly records
                )
                .values("user")
                .annotate(
                    total=Coalesce(Sum("volunteer_hours"), 0, output_field=DecimalField())
                )
                .values("total")[:1]
            )

            # Annotate queryset with annual hours for sorting
            qs = qs.annotate(
                annual_hours_sort=Coalesce(
                    Subquery(annual_hours_subquery, output_field=DecimalField()),
                    0,
                    output_field=DecimalField(),
                )
            )

            # Order by annual hours (descending)
            qs = qs.order_by("-annual_hours_sort")

        return qs

    def user_civil_id(self, obj):
        return obj.user.civil_id if obj.user else "-"

    user_civil_id.short_description = "Civil ID"

    def annual_hours(self, obj):
        """Display volunteer hours for the selected year or total for all years"""
        request = getattr(self, "_request", None)
        if not request:
            return "-"

        # Get selected year from filter
        selected_year = request.GET.get("stats_year", "all")

        # Sum hours from monthly statistics with Coalesce
        from django.db.models.functions import Coalesce
        from django.db.models import DecimalField

        if selected_year == "all":
            # Sum across ALL years (all monthly records)
            total_hours = VolunteerStatistics.objects.filter(
                user=obj.user, month__isnull=False  # Only monthly records, exclude year-level
            ).aggregate(
                total=Coalesce(Sum("volunteer_hours"), 0, output_field=DecimalField())
            )[
                "total"
            ]

            return f"{round(float(total_hours), 2)} hrs (All Years)"
        else:
            try:
                selected_year = int(selected_year)
            except (ValueError, TypeError):
                return "-"

            # Sum hours for specific year
            total_hours = VolunteerStatistics.objects.filter(
                user=obj.user, year=selected_year, month__isnull=False  # Only monthly records
            ).aggregate(
                total=Coalesce(Sum("volunteer_hours"), 0, output_field=DecimalField())
            )[
                "total"
            ]

            return f"{round(float(total_hours), 2)} hrs ({selected_year})"

    annual_hours.short_description = "Volunteer Hours"
    annual_hours.admin_order_field = "annual_hours_sort"  # Use annotated field for sorting

    def annual_badge(self, obj):
        """Display badge earned for the selected year"""
        request = getattr(self, "_request", None)
        if not request:
            return "-"

        # Get selected year from filter
        selected_year = request.GET.get("stats_year", "all")
        if selected_year == "all":
            return "-"

        try:
            selected_year = int(selected_year)
        except (ValueError, TypeError):
            return "-"

        # Get badge from year-level record
        year_record = VolunteerStatistics.objects.filter(
            user=obj.user, year=selected_year, month__isnull=True  # Year-level record
        ).first()

        if year_record and year_record.badge:
            return f"{year_record.badge.name} ({selected_year})"
        return f"No Badge ({selected_year})"

    annual_badge.short_description = "Badge"

    def qr_code_preview(self, obj):
        """Display QR code image preview in the admin panel."""
        if obj.qr_code:
            return format_html('<img src="{}" width="100" height="100" />', obj.qr_code.url)
        return "No QR Code"

    qr_code_preview.short_description = "QR Code Preview"

    def changelist_view(self, request, extra_context=None):
        """Override to store request for use in custom display methods"""
        self._request = request
        return super().changelist_view(request, extra_context)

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
