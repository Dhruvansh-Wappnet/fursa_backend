from __future__ import annotations

from django.contrib import admin
from django.contrib.admin import SimpleListFilter
from django.db.models import Sum
from django.http import JsonResponse
from django.urls import path
from django.urls import reverse
from django.utils import timezone
from django.utils.html import format_html

from .constants import OrganizationStatusChoices
from .models import OrganizationDocument
from .models import OrganizationProfile
from .models import OrganizationStatistics
from apps.authentication.tasks import send_dynamic_email


class OrganizationDocumentInline(admin.TabularInline):
    """
    Inline admin for OrganizationDocument inside OrganizationProfile.
    """

    model = OrganizationDocument
    extra = 1
    readonly_fields = ("uploaded_at",)
    fields = ("document",)


class OrgYearFilter(SimpleListFilter):
    """Custom year filter for viewing annual statistics"""

    title = "Statistics Year"
    parameter_name = "stats_year"

    def lookups(self, request, model_admin):
        # Get available years from statistics
        years = (
            OrganizationStatistics.objects.filter(month__isnull=False)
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
        "annual_opportunities",  # New: Shows opportunities for selected year
        "annual_sponsorships",  # New: Shows sponsorships for selected year
        "annual_badge",  # New: Shows badge for selected year
        "action_buttons",
    )
    list_filter = (OrgYearFilter, "_organizer_type", "organization_status")  # New: Year filter
    search_fields = (
        "user__email",
        "company_name",
        "nickname",
        "registration_number",
        "license_number",
    )
    # ordering removed - using custom sorting in get_queryset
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

    def get_queryset(self, request):
        """Override to add sorting by total impact (opportunities + sponsorships) and exclude deleted users"""
        qs = super().get_queryset(request)

        # Exclude organizations whose user is deleted
        qs = qs.filter(user__is_deleted=False)

        # Get selected year from filter (default to 'all')
        selected_year = request.GET.get("stats_year", "all")

        from django.db.models import OuterRef, Subquery, IntegerField, Value, F
        from django.db.models.functions import Coalesce

        if selected_year == "all":
            # Sort by total impact across ALL years
            vol_opps_subquery = (
                OrganizationStatistics.objects.filter(
                    user=OuterRef("user"),
                    month__isnull=False,  # All monthly records, all years
                )
                .values("user")
                .annotate(total=Coalesce(Sum("vol_opportunity_organized"), Value(0)))
                .values("total")[:1]
            )

            learn_opps_subquery = (
                OrganizationStatistics.objects.filter(
                    user=OuterRef("user"),
                    month__isnull=False,  # All monthly records, all years
                )
                .values("user")
                .annotate(total=Coalesce(Sum("learn_opportunity_organized"), Value(0)))
                .values("total")[:1]
            )

            sponsored_subquery = (
                OrganizationStatistics.objects.filter(
                    user=OuterRef("user"),
                    month__isnull=False,  # All monthly records, all years
                )
                .values("user")
                .annotate(total=Coalesce(Sum("sponsored"), Value(0)))
                .values("total")[:1]
            )

            # Annotate and calculate total impact
            qs = qs.order_by()  # Clear any default ordering first
            qs = (
                qs.annotate(
                    vol_opps_count=Coalesce(
                        Subquery(vol_opps_subquery, output_field=IntegerField()), Value(0)
                    ),
                    learn_opps_count=Coalesce(
                        Subquery(learn_opps_subquery, output_field=IntegerField()), Value(0)
                    ),
                    sponsored_count=Coalesce(
                        Subquery(sponsored_subquery, output_field=IntegerField()), Value(0)
                    ),
                )
                .annotate(
                    annual_impact_sort=F("vol_opps_count")
                    + F("learn_opps_count")
                    + F("sponsored_count")
                )
                .order_by("-annual_impact_sort", "-id")
            )  # Descending order, tie-break by ID
        else:
            try:
                selected_year = int(selected_year)
            except (ValueError, TypeError):
                # If invalid, show all without sorting
                return qs

            # Annotate with total impact for the selected year
            from django.db.models.functions import Coalesce

            # Create three separate subqueries for each metric
            vol_opps_subquery = (
                OrganizationStatistics.objects.filter(
                    user=OuterRef("user"), year=selected_year, month__isnull=False
                )
                .values("user")
                .annotate(total=Coalesce(Sum("vol_opportunity_organized"), Value(0)))
                .values("total")[:1]
            )

            learn_opps_subquery = (
                OrganizationStatistics.objects.filter(
                    user=OuterRef("user"), year=selected_year, month__isnull=False
                )
                .values("user")
                .annotate(total=Coalesce(Sum("learn_opportunity_organized"), Value(0)))
                .values("total")[:1]
            )

            sponsored_subquery = (
                OrganizationStatistics.objects.filter(
                    user=OuterRef("user"), year=selected_year, month__isnull=False
                )
                .values("user")
                .annotate(total=Coalesce(Sum("sponsored"), Value(0)))
                .values("total")[:1]
            )

            # Annotate and calculate total impact
            qs = qs.order_by()  # Clear any default ordering first
            qs = (
                qs.annotate(
                    vol_opps_count=Coalesce(
                        Subquery(vol_opps_subquery, output_field=IntegerField()), Value(0)
                    ),
                    learn_opps_count=Coalesce(
                        Subquery(learn_opps_subquery, output_field=IntegerField()), Value(0)
                    ),
                    sponsored_count=Coalesce(
                        Subquery(sponsored_subquery, output_field=IntegerField()), Value(0)
                    ),
                )
                .annotate(
                    annual_impact_sort=F("vol_opps_count")
                    + F("learn_opps_count")
                    + F("sponsored_count")
                )
                .order_by("-annual_impact_sort", "-id")
            )  # Descending order, tie-break by ID

            # Debug: Print first 5 organizations with their impact scores
            import logging

            logger = logging.getLogger(__name__)
            for org in qs[:5]:
                impact = getattr(org, "annual_impact_sort", "N/A")
                logger.info(f"Organization {org.company_name}: Impact Score = {impact}")

        return qs

    def annual_opportunities(self, obj):
        """Display opportunities organized for the selected year or total for all years"""
        request = getattr(self, "_request", None)
        if not request:
            return "-"

        # Get selected year from filter
        selected_year = request.GET.get("stats_year", "all")

        # Sum opportunities from monthly statistics with Coalesce
        from django.db.models.functions import Coalesce
        from django.db.models import DecimalField

        if selected_year == "all":
            # Sum across ALL years (all monthly records)
            stats = OrganizationStatistics.objects.filter(
                user=obj.user, month__isnull=False  # Only monthly records, exclude year-level
            ).aggregate(
                vol=Coalesce(Sum("vol_opportunity_organized"), 0, output_field=DecimalField()),
                learn=Coalesce(
                    Sum("learn_opportunity_organized"), 0, output_field=DecimalField()
                ),
            )

            total = int(stats["vol"] + stats["learn"])
            return f"{total} opps (All Years)"
        else:
            try:
                selected_year = int(selected_year)
            except (ValueError, TypeError):
                return "-"

            # Sum opportunities for specific year
            stats = OrganizationStatistics.objects.filter(
                user=obj.user, year=selected_year, month__isnull=False  # Only monthly records
            ).aggregate(
                vol=Coalesce(Sum("vol_opportunity_organized"), 0, output_field=DecimalField()),
                learn=Coalesce(
                    Sum("learn_opportunity_organized"), 0, output_field=DecimalField()
                ),
            )

            total = int(stats["vol"] + stats["learn"])
            return f"{total} opps ({selected_year})"

    annual_opportunities.short_description = "Opportunities"

    def annual_sponsorships(self, obj):
        """Display sponsorships for the selected year or total for all years"""
        request = getattr(self, "_request", None)
        if not request:
            return "-"

        # Get selected year from filter
        selected_year = request.GET.get("stats_year", "all")

        # Sum sponsorships from monthly statistics with Coalesce
        from django.db.models.functions import Coalesce
        from django.db.models import DecimalField

        if selected_year == "all":
            # Sum across ALL years (all monthly records)
            total_sponsored = OrganizationStatistics.objects.filter(
                user=obj.user, month__isnull=False  # Only monthly records, exclude year-level
            ).aggregate(total=Coalesce(Sum("sponsored"), 0, output_field=DecimalField()))[
                "total"
            ]

            return f"{int(total_sponsored)} (All Years)"
        else:
            try:
                selected_year = int(selected_year)
            except (ValueError, TypeError):
                return "-"

            # Sum sponsorships for specific year
            total_sponsored = OrganizationStatistics.objects.filter(
                user=obj.user, year=selected_year, month__isnull=False  # Only monthly records
            ).aggregate(total=Coalesce(Sum("sponsored"), 0, output_field=DecimalField()))[
                "total"
            ]

            return f"{int(total_sponsored)} ({selected_year})"

    annual_sponsorships.short_description = "Sponsorships"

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
        year_record = OrganizationStatistics.objects.filter(
            user=obj.user, year=selected_year, month__isnull=True  # Year-level record
        ).first()

        if year_record and year_record.badge:
            return f"{year_record.badge.name} ({selected_year})"
        return f"No Badge ({selected_year})"

    annual_badge.short_description = "Badge"

    def changelist_view(self, request, extra_context=None):
        """Override to store request for use in custom display methods"""
        self._request = request
        return super().changelist_view(request, extra_context)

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
