from __future__ import annotations

from django import forms
from django.contrib import admin
from django.contrib.admin import SimpleListFilter
from django.contrib.auth.models import Group
from django.contrib.auth.models import Permission
from django.db.models import DecimalField
from django.db.models import OuterRef
from django.db.models import Subquery
from django.db.models import Sum
from django.db.models.functions import Coalesce
from django.forms import Select
from django.utils import timezone
from django.utils.html import format_html

from .models import VolunteerProfile
from apps.authentication.models import CustomUser
from apps.base.models import MasterChoice
from apps.organizationprofile.models import OrganizationProfile
from apps.volunteerprofile.models import VolunteerStatistics


class VolunteerProfileAdminForm(forms.ModelForm):
    """Custom form to include relevant User fields and handle clear qr_code intent."""

    clear_qr_code = forms.BooleanField(
        required=False, initial=False, widget=forms.HiddenInput()
    )

    class Meta:
        model = VolunteerProfile
        fields = "__all__"

    # Define custom field to show email in dropdown
    class OrganizationModelChoiceField(forms.ModelChoiceField):
        def label_from_instance(self, obj):
            if obj.user and obj.user.email:
                return obj.user.email
            return super().label_from_instance(obj)

    organization = OrganizationModelChoiceField(
        queryset=OrganizationProfile.objects.all(),
        required=False,
        label="Entity",
        widget=Select,  # Ensure simple dropdown
    )

    # User selection (optional for new profiles)
    user = forms.ModelChoiceField(
        queryset=CustomUser.objects.all(),
        required=False,
        help_text="Leave blank to create a new user, or select an existing user to link this profile.",
    )

    # User fields exposed on the profile admin
    email = forms.EmailField(required=True, help_text="Required for new user creation")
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
    first_name = forms.CharField(
        required=True, label="First Name", help_text="Enter first name"
    )
    last_name = forms.CharField(required=True, label="Last Name", help_text="Enter last name")
    dob = forms.DateField(required=True, label="Date of Birth", help_text="Format: yyyy-mm-dd")
    nickname = forms.CharField(required=True, label="Username", help_text="Required username")
    country_code = forms.CharField(
        required=True, label="Country Code", help_text="e.g., +965", initial="+965"
    )
    phone_number = forms.CharField(required=True, label="Mobile", help_text="Required field")
    profile_pic = forms.ImageField(
        required=False,
        label="Profile Picture",
        help_text="Upload a new profile picture for this user",
    )
    civil_id = forms.CharField(
        required=True,
        label="Civil ID",
        help_text="Required: Must be 12 digits starting with 2 or 3",
    )

    # Social / login fields (view-only)
    is_social_login = forms.BooleanField(required=False)
    social_media_id = forms.CharField(required=False)
    social_media_provider = forms.CharField(required=False)

    # Interests / links
    interests = forms.ModelMultipleChoiceField(
        queryset=MasterChoice.objects.filter(choice_type__name="user_interest"), required=False
    )
    instagram_link = forms.URLField(required=False)
    whatsapp_link = forms.URLField(required=False)
    linkedin_link = forms.URLField(required=False)
    facebook_link = forms.URLField(required=False)
    twitter_link = forms.URLField(required=False)

    # Emergency contact fields from User model
    emergency_contact_name = forms.CharField(required=False, label="Contact Name")
    emergency_contact_phone = forms.CharField(required=False, label="Contact Phone")
    emergency_contact_country_code = forms.CharField(
        required=False, help_text="e.g., +965", initial="+965", label="Contact Country Code"
    )
    emergency_contact_civil_id = forms.CharField(
        required=False,
        label="Contact Civil ID",
        help_text="Must be 12 digits starting with 2 or 3",
    )
    emergency_contact_relationship = forms.ModelChoiceField(
        queryset=MasterChoice.objects.filter(
            choice_type__name="emergency_contact_relationship"
        ),
        required=False,
        label="Contact Relationship",
    )

    # Fields to remove icons
    _gender = forms.ModelChoiceField(
        queryset=MasterChoice.objects.filter(choice_type__name="gender"),
        required=False,
        label="Gender",
    )

    # Permissions
    is_active = forms.BooleanField(required=False)
    is_staff = forms.BooleanField(required=False)
    is_superuser = forms.BooleanField(required=False)
    groups = forms.ModelMultipleChoiceField(queryset=Group.objects.all(), required=False)
    user_permissions = forms.ModelMultipleChoiceField(
        queryset=Permission.objects.all(), required=False
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        instance = kwargs.get("instance")
        if instance and instance.user:
            user = instance.user
            self.fields["email"].initial = user.email
            self.fields["first_name"].initial = user.first_name
            self.fields["last_name"].initial = user.last_name
            self.fields["dob"].initial = user.dob
            self.fields["nickname"].initial = instance.nickname
            self.fields["country_code"].initial = user.country_code or "+965"
            self.fields["phone_number"].initial = user.phone_number
            self.fields["profile_pic"].initial = user.profile_pic
            self.fields["civil_id"].initial = user.civil_id
            self.fields["is_social_login"].initial = user.is_social_login
            self.fields["social_media_id"].initial = user.social_media_id
            self.fields["social_media_provider"].initial = user.social_media_provider
            self.fields["interests"].initial = user._interests.all()
            self.fields["instagram_link"].initial = user.instagram_link
            self.fields["whatsapp_link"].initial = user.whatsapp_link
            self.fields["linkedin_link"].initial = user.linkedin_link
            self.fields["facebook_link"].initial = user.facebook_link
            self.fields["twitter_link"].initial = user.twitter_link
            self.fields["emergency_contact_name"].initial = user.emergency_contact_name
            self.fields["emergency_contact_phone"].initial = user.emergency_contact_phone
            self.fields[
                "emergency_contact_country_code"
            ].initial = user.emergency_contact_country_code
            self.fields["emergency_contact_civil_id"].initial = user.emergency_contact_civil_id
            self.fields[
                "emergency_contact_relationship"
            ].initial = user.emergency_contact_relationship
            self.fields["is_active"].initial = user.is_active
            self.fields["is_staff"].initial = user.is_staff
            self.fields["is_superuser"].initial = user.is_superuser
            self.fields["groups"].initial = user.groups.all()
            self.fields["user_permissions"].initial = user.user_permissions.all()

            self.fields["email"].widget.attrs.update(
                {"readonly": True, "style": "width:420px;"}
            )
            self.fields[
                "email"
            ].help_text = "This is the email of the selected user (readonly)."
            self.fields["password"].widget = forms.HiddenInput()
            self.fields["confirm_password"].widget = forms.HiddenInput()
            self.fields.pop("user", None)
        else:
            self.fields["email"].widget.attrs.update({"style": "width:420px;"})
            self.fields["email"].help_text = "Enter email for new user creation."
        self.fields["is_social_login"].disabled = True
        self.fields["social_media_id"].disabled = True
        self.fields["social_media_provider"].disabled = True
        self.fields["dob"].required = True
        self.fields["_gender"].required = True
        self.fields["nickname"].required = True

    def clean(self):
        cleaned_data = super().clean()
        civil_id = cleaned_data.get("civil_id")
        emergency_contact_civil_id = cleaned_data.get("emergency_contact_civil_id")

        # Validate civil_id format (required)
        if civil_id:
            civil_id_clean = civil_id.replace(" ", "").replace("-", "")
            if not civil_id_clean.isdigit():
                raise forms.ValidationError("Civil ID must contain only digits.")
            if len(civil_id_clean) != 12:
                raise forms.ValidationError("Civil ID must be exactly 12 digits.")
            if not (civil_id_clean.startswith("2") or civil_id_clean.startswith("3")):
                raise forms.ValidationError("Civil ID must start with 2 or 3.")

        # Validate emergency_contact_civil_id format (optional)
        if emergency_contact_civil_id:
            eccid_clean = emergency_contact_civil_id.replace(" ", "").replace("-", "")
            if not eccid_clean.isdigit():
                raise forms.ValidationError(
                    "Emergency Contact Civil ID must contain only digits."
                )
            if len(eccid_clean) != 12:
                raise forms.ValidationError(
                    "Emergency Contact Civil ID must be exactly 12 digits."
                )
            if not (eccid_clean.startswith("2") or eccid_clean.startswith("3")):
                raise forms.ValidationError(
                    "Emergency Contact Civil ID must start with 2 or 3."
                )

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
                # Check if email already exists
                if CustomUser.objects.filter(email=email).exists():
                    raise forms.ValidationError(f"A user with email {email} already exists.")

        # Cross-profile uniqueness validation for nickname
        nickname = cleaned_data.get("nickname", "").strip()
        if nickname:
            vol_qs = VolunteerProfile.objects.filter(nickname__iexact=nickname)
            org_qs = OrganizationProfile.objects.filter(nickname__iexact=nickname)
            if self.instance.pk:
                vol_qs = vol_qs.exclude(pk=self.instance.pk)
            if vol_qs.exists() or org_qs.exists():
                self.add_error(
                    "nickname",
                    "This username is already taken by another profile. Please choose another one.",
                )

        # Handle qr_code clearing
        if "qr_code" in self.changed_data and not cleaned_data.get("qr_code"):
            cleaned_data["clear_qr_code"] = True
        return cleaned_data

    def save(self, commit=True):
        import random
        from django.contrib.auth import get_user_model

        User = get_user_model()
        profile = super().save(commit=False)
        first_name = self.cleaned_data.get("first_name", "").strip()
        last_name = self.cleaned_data.get("last_name", "").strip()
        nickname = self.cleaned_data.get("nickname", "").strip()

        if "user" in self.fields:
            user = self.cleaned_data.get("user")
            if not user:
                country_code = self.cleaned_data.get("country_code", "+965")
                email = self.cleaned_data.get("email")
                username_base = email.split("@")[0] if email else ""
                rand_digit = ""
                while True:
                    potential_username = username_base + rand_digit
                    if not User.objects.filter(username=potential_username).exists():
                        username = potential_username
                        break
                    rand_digit = str(random.randint(100, 999))
                user = CustomUser.objects.create_user(
                    email=email,
                    username=username,
                    password=self.cleaned_data.get("password"),
                    first_name=first_name,
                    last_name=last_name,
                    phone_number=self.cleaned_data.get("phone_number", ""),
                    civil_id=self.cleaned_data.get("civil_id", ""),
                    dob=self.cleaned_data.get("dob"),
                    user_type="volunteer",
                    instagram_link=self.cleaned_data.get("instagram_link", ""),
                    whatsapp_link=self.cleaned_data.get("whatsapp_link", ""),
                    linkedin_link=self.cleaned_data.get("linkedin_link", ""),
                    facebook_link=self.cleaned_data.get("facebook_link", ""),
                    twitter_link=self.cleaned_data.get("twitter_link", ""),
                    emergency_contact_name=self.cleaned_data.get("emergency_contact_name", ""),
                    emergency_contact_phone=self.cleaned_data.get(
                        "emergency_contact_phone", ""
                    ),
                    emergency_contact_country_code=self.cleaned_data.get(
                        "emergency_contact_country_code", ""
                    ),
                    emergency_contact_civil_id=self.cleaned_data.get(
                        "emergency_contact_civil_id", ""
                    ),
                    emergency_contact_relationship=self.cleaned_data.get(
                        "emergency_contact_relationship", None
                    ),
                    country_code=country_code,
                )
                profile.user = user
            else:
                user.first_name = first_name
                user.last_name = last_name
                user.save(update_fields=["first_name", "last_name"])
        else:
            if profile.user:
                profile.user.first_name = first_name
                profile.user.last_name = last_name
                profile.user.save(update_fields=["first_name", "last_name"])

        # Always set profile.nickname
        profile.nickname = nickname

        if commit:
            profile.save()
            self.save_m2m()
        return profile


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
        "qr_code",
        "qr_code_preview",
        "current_badge_display",
    )  # Keep uuid, qr_code, preview, and current_badge_display read-only
    ordering = ("-user__created_at",)
    raw_id_fields = ()

    def get_fieldsets(self, request, obj=None):
        basic_fields = [
            "email",
            "password",
            "confirm_password",
            "organization",
            "dob",
            "country_code",
            "phone_number",
            "_gender",
            "civil_id",
            "is_social_login",
            "social_media_provider",
            "is_verified",
        ]
        if obj is None:
            basic_fields = ["user"] + basic_fields
        volunteer_fields = [
            "first_name",
            "last_name",
            "nickname",
            "interests",
            "health_concerns",
            "instagram_link",
            "whatsapp_link",
            "linkedin_link",
            # "facebook_link",  # Removed from listing
            "twitter_link",
            "current_badge_display",
            "profile_pic",
            "is_public",
            "is_active",
        ]
        emergency_fields = [
            "emergency_contact_name",
            "emergency_contact_country_code",
            "emergency_contact_phone",
            "emergency_contact_civil_id",
            "emergency_contact_relationship",
        ]
        return (
            (
                "Basic Information",
                {"fields": tuple(basic_fields)},
            ),
            (
                "Volunteer Profile",
                {"fields": tuple(volunteer_fields)},
            ),
            (
                "Emergency",
                {"fields": tuple(emergency_fields)},
            ),
            ("QR Code", {"fields": ("qr_code", "qr_code_preview", "uuid")}),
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

    def current_badge_display(self, obj):
        """Display current badge as plain text (non-clickable)."""
        if obj.current_badge:
            return obj.current_badge.name
        return "-"

    current_badge_display.short_description = "Current badge"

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
        Override save_model to enforce clearing the qr_code field, handle profile picture updates,
        and update all user fields (social, emergency, phone, civil_id, etc.).
        """
        clear_qr_code = form.cleaned_data.get("clear_qr_code", False)
        profile_pic = form.cleaned_data.get("profile_pic")
        user = obj.user

        # Update all user fields from form.cleaned_data
        if user:
            user_fields = [
                "first_name",
                "last_name",
                "dob",
                "country_code",
                "phone_number",
                "civil_id",
                "instagram_link",
                "whatsapp_link",
                "linkedin_link",
                "facebook_link",
                "twitter_link",
                "is_active",
                "is_staff",
                "is_superuser",
                "emergency_contact_name",
                "emergency_contact_phone",
                "emergency_contact_country_code",
                "emergency_contact_civil_id",
                "emergency_contact_relationship",
            ]
            for field in user_fields:
                value = form.cleaned_data.get(field, None)
                setattr(user, field, value)
            user.save()
            # Many-to-many fields
            if form.cleaned_data.get("interests") is not None:
                user._interests.set(form.cleaned_data.get("interests"))
            if form.cleaned_data.get("groups") is not None:
                user.groups.set(form.cleaned_data.get("groups"))
            if form.cleaned_data.get("user_permissions") is not None:
                user.user_permissions.set(form.cleaned_data.get("user_permissions"))

        # Handle profile picture update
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

        # Handle QR code clearing
        if change and clear_qr_code:
            if obj.qr_code:
                obj.qr_code.delete(save=False)
                obj.qr_code = None
            other_fields = [
                field.name
                for field in obj._meta.concrete_fields
                if field.name not in ["qr_code", "id"]
            ]
            obj.save(update_fields=other_fields)
            VolunteerProfile.objects.filter(pk=obj.pk).update(qr_code=None)
        else:
            super().save_model(request, obj, form, change)
