from __future__ import annotations

from django import forms
from django.contrib import admin
from django.contrib.admin import SimpleListFilter
from django.contrib.admin.widgets import AdminFileWidget
from django.contrib.auth.models import Group
from django.contrib.auth.models import Permission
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
from apps.authentication.models import CustomUser
from apps.authentication.tasks import send_dynamic_email
from apps.base.models import MasterChoice
from apps.volunteerprofile.models import Badge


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


class OrganizationDocumentInline(admin.TabularInline):
    """Inline admin for OrganizationDocument inside OrganizationProfile."""

    model = OrganizationDocument
    extra = 1
    readonly_fields = ("uploaded_at",)
    fields = ("document", "uploaded_at")

    def formfield_for_dbfield(self, db_field, **kwargs):
        if db_field.name == "document":
            kwargs["widget"] = TruncatedAdminFileWidget
        return super().formfield_for_dbfield(db_field, **kwargs)

    def get_formset(self, request, obj=None, **kwargs):
        formset = super().get_formset(request, obj, **kwargs)
        form = formset.form
        return formset

    verbose_name = "Entity Document"
    verbose_name_plural = "Entity Documents"


class OrgYearFilter(SimpleListFilter):
    """Custom year filter for viewing annual statistics."""

    title = "Statistics Year"
    parameter_name = "stats_year"

    def lookups(self, request, model_admin):
        years = (
            OrganizationStatistics.objects.filter(month__isnull=False)
            .values_list("year", flat=True)
            .distinct()
            .order_by("-year")
        )
        choices = [("all", "All Years")]
        choices.extend([(year, str(year)) for year in years])
        if not years:
            choices.append((timezone.now().year, str(timezone.now().year)))
        return choices

    def queryset(self, request, queryset):
        return queryset


class OrganizationProfileAdminForm(forms.ModelForm):
    user = forms.ModelChoiceField(
        queryset=CustomUser.objects.all(),
        required=False,
        help_text=(
            "Leave blank to create a new user, or select an existing user to link this profile."
        ),
    )
    email = forms.EmailField(
        required=True, help_text="Required for new user creation or to update user email."
    )
    password = forms.CharField(
        widget=forms.PasswordInput(),
        required=False,
        help_text="Required only when creating a new user (leave blank for existing users)",
    )
    confirm_password = forms.CharField(
        widget=forms.PasswordInput(),
        required=False,
        label="Confirm Password",
        help_text="Re-enter password for confirmation",
    )
    phone_number = forms.CharField(required=True, label="Mobile")
    nickname = forms.CharField(required=True, label="Username")
    company_name = forms.CharField(required=True, label="Entity Name")
    _organizer_type = forms.ModelChoiceField(
        queryset=MasterChoice.objects.filter(choice_type__name="org_type"),
        required=True,
        label="Entity Type",
        help_text="Select the entity type.",
    )
    sector = forms.ModelChoiceField(
        queryset=MasterChoice.objects.filter(choice_type__name="sector"),
        required=False,
        label="Sector",
    )
    interests = forms.ModelMultipleChoiceField(
        queryset=MasterChoice.objects.filter(choice_type__name="user_interest"), required=False
    )
    instagram_link = forms.URLField(required=False)
    whatsapp_link = forms.URLField(required=False)
    linkedin_link = forms.URLField(required=False)
    facebook_link = forms.URLField(required=False)
    twitter_link = forms.URLField(required=False)
    # current_badge removed from form
    country_code = forms.CharField(
        required=True, label="Country Code", help_text="e.g., +965", initial="+965"
    )
    profile_pic = forms.ImageField(
        required=False,
        label="Profile Picture",
        help_text="Upload a new profile picture for this organization",
    )
    is_active = forms.BooleanField(required=False)
    is_staff = forms.BooleanField(required=False)
    is_superuser = forms.BooleanField(required=False)
    groups = forms.ModelMultipleChoiceField(queryset=Group.objects.all(), required=False)
    user_permissions = forms.ModelMultipleChoiceField(
        queryset=Permission.objects.all(), required=False
    )
    is_verified = forms.BooleanField(required=False, label="Verified")

    class Meta:
        model = OrganizationProfile
        fields = [
            "user",
            "email",
            "password",
            "confirm_password",
            "country_code",
            "phone_number",
            "nickname",
            "company_name",
            "interests",
            "instagram_link",
            "whatsapp_link",
            "linkedin_link",
            "facebook_link",
            "twitter_link",
            # "current_badge", # Removed
            "profile_pic",
            "is_active",
            "is_staff",
            "is_superuser",
            "groups",
            "user_permissions",
            "is_verified",
            # All OrganizationProfile fields:
            "_organizer_type",
            "registration_number",
            "license_number",
            "sector",
            "organization_status",
            "rejection_reason",
            "latitude",
            "longitude",
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        inst = kwargs.get("instance")
        if inst and inst.user:
            user = inst.user
            self.fields["email"].initial = user.email
            self.fields["country_code"].initial = user.country_code or "+965"
            self.fields["phone_number"].initial = user.phone_number
            self.fields["nickname"].initial = inst.nickname or user.username
            self.fields["company_name"].initial = (
                inst.company_name or f"{user.first_name} {user.last_name}".strip()
            )
            self.fields["interests"].initial = list(
                user._interests.values_list("pk", flat=True)
            )
            self.fields["instagram_link"].initial = user.instagram_link
            self.fields["whatsapp_link"].initial = user.whatsapp_link
            self.fields["linkedin_link"].initial = user.linkedin_link
            self.fields["facebook_link"].initial = user.facebook_link
            self.fields["twitter_link"].initial = user.twitter_link
            # self.fields["current_badge"].initial = user.badge # Removed
            self.fields["profile_pic"].initial = user.profile_pic
            self.fields["is_active"].initial = user.is_active
            self.fields["is_staff"].initial = user.is_staff
            self.fields["is_superuser"].initial = user.is_superuser
            self.fields["groups"].initial = user.groups.all()
            self.fields["user_permissions"].initial = user.user_permissions.all()
            self.fields["is_verified"].initial = (
                inst.organization_status == OrganizationStatusChoices.APPROVED
            )
            self.fields["email"].widget.attrs.update(
                {"readonly": True, "style": "width:360px;"}
            )
            self.fields[
                "email"
            ].help_text = "This is the email of the selected user (readonly)."
            self.fields["password"].widget = forms.HiddenInput()
            self.fields["confirm_password"].widget = forms.HiddenInput()
            # Remove user field when editing existing profile
            self.fields.pop("user", None)
        else:
            self.fields["email"].widget.attrs.update({"style": "width:360px;"})
            self.fields["email"].help_text = "Enter email for new user creation."

    def clean(self):
        cleaned_data = super().clean()
        # Only require password if 'user' field is present in the form (i.e., on creation)
        if "user" in self.fields:
            user = cleaned_data.get("user")
            email = cleaned_data.get("email")
            password = cleaned_data.get("password")
            confirm_password = cleaned_data.get("confirm_password")
            if not user:
                if not password:
                    raise forms.ValidationError(
                        "Password is required when creating a new user."
                    )
                if password != confirm_password:
                    raise forms.ValidationError("Passwords do not match.")
                if len(password) < 8:
                    raise forms.ValidationError("Password must be at least 8 characters long.")
                if CustomUser.objects.filter(email=email).exists():
                    raise forms.ValidationError(f"A user with email {email} already exists.")

        # Manual uniqueness validation for nickname (profile's nickname field)
        nickname = cleaned_data.get("nickname", "").strip()
        if nickname:
            from apps.volunteerprofile.models import VolunteerProfile

            org_qs = OrganizationProfile.objects.filter(nickname__iexact=nickname)
            vol_qs = VolunteerProfile.objects.filter(nickname__iexact=nickname)
            if self.instance.pk:
                org_qs = org_qs.exclude(pk=self.instance.pk)
            # If editing, exclude the linked volunteer profile if any (shouldn't happen, but for safety)
            if org_qs.exists() or vol_qs.exists():
                self.add_error(
                    "nickname",
                    "This username is already taken by another profile. Please choose another one.",
                )
        return cleaned_data

    def save(self, commit=True):
        import random
        from django.contrib.auth import get_user_model

        User = get_user_model()
        nickname = self.cleaned_data.get("nickname", "").strip()
        # If creating, create user first
        user = None
        if "user" in self.fields:
            user = self.cleaned_data.get("user")
            if not user:
                email = self.cleaned_data.get("email")
                country_code = self.cleaned_data.get("country_code", "+965")
                username_base = email.split("@")[0] if email else ""
                rand_digit = ""
                while True:
                    username = f"{username_base}{rand_digit}"
                    if not CustomUser.objects.filter(username=username).exists():
                        break
                    rand_digit = str(random.randint(1, 9999))
                user = CustomUser.objects.create_user(
                    email=email,
                    username=username,
                    password=self.cleaned_data.get("password"),
                    first_name=self.cleaned_data.get("first_name", "").strip()
                    if "first_name" in self.cleaned_data
                    else "",
                    last_name=self.cleaned_data.get("last_name", "").strip()
                    if "last_name" in self.cleaned_data
                    else "",
                    phone_number=self.cleaned_data.get("phone_number", ""),
                    civil_id=self.cleaned_data.get("civil_id", "")
                    if "civil_id" in self.cleaned_data
                    else "",
                    dob=self.cleaned_data.get("dob") if "dob" in self.cleaned_data else None,
                    user_type="organization",
                    instagram_link=self.cleaned_data.get("instagram_link", ""),
                    whatsapp_link=self.cleaned_data.get("whatsapp_link", ""),
                    linkedin_link=self.cleaned_data.get("linkedin_link", ""),
                    facebook_link=self.cleaned_data.get("facebook_link", ""),
                    twitter_link=self.cleaned_data.get("twitter_link", ""),
                    country_code=country_code,
                )
        profile = super().save(commit=False)
        if user:
            profile.user = user
        # Always set profile.nickname
        profile.nickname = nickname
        # Set user interests if available
        if profile.user and self.cleaned_data.get("interests") is not None:
            interests = self.cleaned_data.get("interests")
            ids = [i.pk if hasattr(i, "pk") else i for i in interests]
            profile.user._interests.set(ids)
        if commit:
            profile.save()
            self.save_m2m()
        return profile


@admin.register(OrganizationProfile)
class OrganizationProfileAdmin(admin.ModelAdmin):
    """Admin configuration for OrganizationProfile model with approve/reject functionality."""

    form = OrganizationProfileAdminForm

    list_display = (
        "user",
        "company_name",
        "nickname",
        "_organizer_type",
        "organization_status",
        "annual_opportunities",
        "annual_sponsorships",
        "annual_badge",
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
    readonly_fields = ("current_badge_display",)
    # ordering removed - using custom sorting in get_queryset
    inlines = [OrganizationDocumentInline]

    def current_badge_display(self, obj):
        """Display current badge as plain text (non-clickable)."""
        if obj.user.badge:
            return obj.user.badge.name
        return "-"

    current_badge_display.short_description = "Current badge"

    def get_fieldsets(self, request, obj=None):
        reg_fields = [
            "email",
            "password",
            "confirm_password",
            "country_code",
            "phone_number",
            "_organizer_type",
            # documents are managed via the inline `OrganizationDocumentInline`
        ]
        if obj is None:
            reg_fields = ["user"] + reg_fields
        return (
            (
                "Registration Info",
                {"fields": tuple(reg_fields)},
            ),
            (
                "Entity Profile",
                {
                    "fields": (
                        "nickname",
                        "company_name",
                        "sector",
                        "interests",
                        "instagram_link",
                        "whatsapp_link",
                        "linkedin_link",
                        # "facebook_link",
                        "twitter_link",
                        "current_badge_display",
                        "profile_pic",
                        "license_number",
                        "is_active",
                    )
                },
            ),
            (
                "Approval Status",
                {"fields": ("organization_status", "rejection_reason", "is_verified")},
            ),
            (
                "Permissions",
                {
                    "fields": (
                        "is_staff",
                        "is_superuser",
                        "groups",
                        "user_permissions",
                    )
                },
            ),
        )

    def get_queryset(self, request):
        """Add sorting by total impact (opportunities + sponsorships) and exclude deleted users."""
        qs = super().get_queryset(request)
        qs = qs.filter(user__is_deleted=False)
        selected_year = request.GET.get("stats_year", "all")
        from django.db.models import OuterRef, Subquery, IntegerField, Value, F
        from django.db.models.functions import Coalesce

        if selected_year == "all":
            vol_opps_subquery = (
                OrganizationStatistics.objects.filter(
                    user=OuterRef("user"), month__isnull=False
                )
                .values("user")
                .annotate(total=Coalesce(Sum("vol_opportunity_organized"), Value(0)))
                .values("total")[:1]
            )
            learn_opps_subquery = (
                OrganizationStatistics.objects.filter(
                    user=OuterRef("user"), month__isnull=False
                )
                .values("user")
                .annotate(total=Coalesce(Sum("learn_opportunity_organized"), Value(0)))
                .values("total")[:1]
            )
            sponsored_subquery = (
                OrganizationStatistics.objects.filter(
                    user=OuterRef("user"), month__isnull=False
                )
                .values("user")
                .annotate(total=Coalesce(Sum("sponsored"), Value(0)))
                .values("total")[:1]
            )
            qs = qs.order_by()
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
            )
        else:
            try:
                selected_year = int(selected_year)
            except (ValueError, TypeError):
                return qs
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
            qs = qs.order_by()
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
            )
        return qs

    def annual_opportunities(self, obj):
        """Display opportunities organized for the selected year or total for all years."""
        request = getattr(self, "_request", None)
        if not request:
            return "-"
        selected_year = request.GET.get("stats_year", "all")
        from django.db.models.functions import Coalesce
        from django.db.models import DecimalField

        if selected_year == "all":
            stats = OrganizationStatistics.objects.filter(
                user=obj.user, month__isnull=False
            ).aggregate(
                vol=Coalesce(Sum("vol_opportunity_organized"), 0, output_field=DecimalField()),
                learn=Coalesce(
                    Sum("learn_opportunity_organized"), 0, output_field=DecimalField()
                ),
            )
            total = int(stats["vol"] + stats["learn"])
            return f"{total} opps (All Years)"
        try:
            selected_year = int(selected_year)
        except (ValueError, TypeError):
            return "-"
        stats = OrganizationStatistics.objects.filter(
            user=obj.user, year=selected_year, month__isnull=False
        ).aggregate(
            vol=Coalesce(Sum("vol_opportunity_organized"), 0, output_field=DecimalField()),
            learn=Coalesce(Sum("learn_opportunity_organized"), 0, output_field=DecimalField()),
        )
        total = int(stats["vol"] + stats["learn"])
        return f"{total} opps ({selected_year})"

    annual_opportunities.short_description = "Opportunities"

    def annual_sponsorships(self, obj):
        """Display sponsorships for the selected year or total for all years."""
        request = getattr(self, "_request", None)
        if not request:
            return "-"
        selected_year = request.GET.get("stats_year", "all")
        from django.db.models.functions import Coalesce
        from django.db.models import DecimalField

        if selected_year == "all":
            total_sponsored = OrganizationStatistics.objects.filter(
                user=obj.user, month__isnull=False
            ).aggregate(total=Coalesce(Sum("sponsored"), 0, output_field=DecimalField()))[
                "total"
            ]
            return f"{int(total_sponsored)} (All Years)"
        try:
            selected_year = int(selected_year)
        except (ValueError, TypeError):
            return "-"
        total_sponsored = OrganizationStatistics.objects.filter(
            user=obj.user, year=selected_year, month__isnull=False
        ).aggregate(total=Coalesce(Sum("sponsored"), 0, output_field=DecimalField()))["total"]
        return f"{int(total_sponsored)} ({selected_year})"

    annual_sponsorships.short_description = "Sponsorships"

    def annual_badge(self, obj):
        """Display badge earned for the selected year."""
        request = getattr(self, "_request", None)
        if not request:
            return "-"
        selected_year = request.GET.get("stats_year", "all")
        if selected_year == "all":
            return "-"
        try:
            selected_year = int(selected_year)
        except (ValueError, TypeError):
            return "-"
        year_record = OrganizationStatistics.objects.filter(
            user=obj.user, year=selected_year, month__isnull=True
        ).first()
        if year_record and year_record.badge:
            return f"{year_record.badge.name} ({selected_year})"
        return f"No Badge ({selected_year})"

    annual_badge.short_description = "Badge"

    def changelist_view(self, request, extra_context=None):
        """Store request for use in custom display methods."""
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

    def save_model(self, request, obj, form, change):
        """Update all user fields and handle profile picture updates."""
        profile_pic = form.cleaned_data.get("profile_pic")
        user = obj.user
        if user:
            company_name = form.cleaned_data.get("company_name")
            if company_name:
                parts = company_name.strip().split(" ", 1)
                user.first_name = parts[0]
                user.last_name = parts[1] if len(parts) > 1 else ""
            user_fields = [
                "country_code",
                "phone_number",
                "instagram_link",
                "whatsapp_link",
                "linkedin_link",
                "facebook_link",
                "twitter_link",
                "is_active",
                "is_staff",
                "is_superuser",
            ]
            for field in user_fields:
                value = form.cleaned_data.get(field, None)
                setattr(user, field, value)
            # Do NOT update username here; only set on creation in the form's save()
            # nickname = form.cleaned_data.get("nickname")
            # email = form.cleaned_data.get("email")
            # user.username = nickname or email or user.username
            if form.cleaned_data.get("interests") is not None:
                interests = form.cleaned_data.get("interests")
                interest_ids = [i.pk if hasattr(i, "pk") else i for i in interests]
                user._interests.set(interest_ids)
            if form.cleaned_data.get("groups") is not None:
                user.groups.set(form.cleaned_data.get("groups"))
            if form.cleaned_data.get("user_permissions") is not None:
                user.user_permissions.set(form.cleaned_data.get("user_permissions"))
            if form.cleaned_data.get("current_badge") is not None:
                user.badge = form.cleaned_data.get("current_badge")
            user.save()
        if user:
            from django.core.files.uploadedfile import UploadedFile, InMemoryUploadedFile

            if profile_pic is False:
                if user.profile_pic:
                    user.profile_pic.delete(save=False)
                user.profile_pic = None
                user.save(update_fields=["profile_pic"])
            elif isinstance(profile_pic, (UploadedFile, InMemoryUploadedFile)):
                if user.profile_pic:
                    user.profile_pic.delete(save=False)
                user.profile_pic = profile_pic
                user.save(update_fields=["profile_pic"])
        super().save_model(request, obj, form, change)

    def approve_profile(self, request, profile_id):
        """Approve organization profile."""
        profile = OrganizationProfile.objects.get(id=profile_id)
        profile.organization_status = OrganizationStatusChoices.APPROVED
        profile.rejection_reason = None
        profile.save()
        organization_name = profile.company_name or "organization profile"
        context = {
            "user": profile.user,
            "organization_name": organization_name,
        }
        send_dynamic_email("entity_profile_approval", profile.user, context)
        return JsonResponse({"success": True, "message": "Profile approved successfully."})

    def reject_profile(self, request, profile_id):
        """Reject organization profile."""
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
            send_dynamic_email("entity_profile_rejection", profile.user, context)
            return JsonResponse({"success": True, "message": "Profile rejected successfully."})
        return JsonResponse({"error": "Invalid request"}, status=400)

    def has_delete_permission(self, request, obj=None):
        """Disallow deletion from admin."""
        return False

    class Media:
        js = ("admin/js/approve_reject.js",)
