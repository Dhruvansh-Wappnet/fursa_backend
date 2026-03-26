from __future__ import annotations

import logging
import os
import tempfile
from datetime import datetime

import pdfkit
from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db.models import Sum
from django.template.loader import get_template
from django.utils import timezone
from rest_framework import serializers

from apps.authentication.models import Interest
from apps.authentication.serializers import InterestSerializer
from apps.authentication.serializers import _validate_civil_id
from apps.base.models import MasterChoice
from apps.base.serializers import MasterChoiceSerializer
from apps.opportunity.models import LearnServeOpportunity
from apps.opportunity.serializers import CustomUserSerializer
from apps.volunteerprofile.models import Badge
from apps.volunteerprofile.models import VolunteerProfile
from apps.volunteerprofile.utils import convert_decimal_hours_to_display


class VolunteerProfileSerializer(serializers.ModelSerializer):
    civil_id = serializers.CharField(source="user.civil_id", required=True)
    birth_year = serializers.IntegerField(source="user.birth_year", required=False)
    dob = serializers.DateField(source="user.dob", required=False, allow_null=True)
    email = serializers.EmailField(source="user.email", read_only=True)

    instagram_link = serializers.URLField(
        source="user.instagram_link", required=False, allow_null=True, allow_blank=True
    )
    whatsapp_link = serializers.URLField(
        source="user.whatsapp_link", required=False, allow_null=True, allow_blank=True
    )
    linkedin_link = serializers.URLField(
        source="user.linkedin_link", required=False, allow_null=True, allow_blank=True
    )
    facebook_link = serializers.URLField(
        source="user.facebook_link", required=False, allow_null=True, allow_blank=True
    )
    twitter_link = serializers.URLField(
        source="user.twitter_link", required=False, allow_null=True, allow_blank=True
    )
    nationality = serializers.CharField(
        source="user.nationality", required=False, allow_null=True, allow_blank=True
    )  # Add nationality

    socialMedia = serializers.SerializerMethodField()
    gender = serializers.PrimaryKeyRelatedField(
        queryset=MasterChoice.objects.filter(choice_type__name="gender"),
        source="_gender",
        write_only=True,
        required=False,
        allow_null=True,
    )

    # Returns full gender details in the response
    gender_display = serializers.SerializerMethodField()

    # For response: Nested InterestSerializer (id + name)
    interests = InterestSerializer(source="user.interests", many=True, read_only=True)

    _interests = serializers.PrimaryKeyRelatedField(
        queryset=MasterChoice.objects.filter(choice_type__name="user_interest"),
        source="user._interests",
        many=True,
        write_only=True,
        required=False,
    )

    interest_display = serializers.SerializerMethodField()

    # For request: Accepts a list of interest objects with name and type
    interest_names = serializers.ListField(
        child=serializers.DictField(), write_only=True, required=False
    )

    is_public = serializers.BooleanField(required=False)
    is_verified = serializers.BooleanField(required=False)

    badge_info = serializers.SerializerMethodField()
    statistics = serializers.SerializerMethodField()

    class Meta:
        model = VolunteerProfile
        fields = [
            "id",
            "nickname",
            "occupation",
            "experience",
            "health_concerns",
            "is_public",
            "is_verified",
            "gender",
            "gender_display",
            "birth_year",
            "instagram_link",
            "whatsapp_link",
            "linkedin_link",
            "facebook_link",
            "twitter_link",
            "socialMedia",
            "user",
            "interests",
            "interest_names",
            "nationality",
            "total_volunteer_hours",
            "total_opportunities",
            "total_certificates",
            "opportunities_organized",
            "current_rank",
            # "current_badge",
            "current_year_hours",
            "badge_info",
            "statistics",
            "_interests",
            "interest_display",
            "dob",
            "email",
            "civil_id",
        ]

    def get_interest_display(self, obj):
        """Return the serialized interest details in response."""
        if obj.user._interests.exists():
            return MasterChoiceSerializer(obj.user._interests.all(), many=True).data
        return None

    def get_gender_display(self, obj):
        """Return the serialized gender details in response."""
        return MasterChoiceSerializer(obj._gender).data if obj._gender else None

    def get_socialMedia(self, obj):
        """Aggregate social media links into a list of dictionaries for response."""
        social_media_links = [
            {"platform": "instagram", "link": obj.user.instagram_link},
            {"platform": "whatsapp", "link": obj.user.whatsapp_link},
            {"platform": "linkedin", "link": obj.user.linkedin_link},
            {"platform": "facebook", "link": obj.user.facebook_link},
            {"platform": "twitter", "link": obj.user.twitter_link},
        ]
        # Filter out entries where the link is None or empty
        return [entry for entry in social_media_links if entry["link"]]

    def validate(self, attrs):
        """Validate civil_id uniqueness on profile update, excluding the current user."""
        user_data = attrs.get("user", {})
        civil_id_raw = user_data.get("civil_id")
        if civil_id_raw is not None:
            current_email = self.instance.user.email if self.instance else None
            civil_id = _validate_civil_id(civil_id_raw, exclude_email=current_email)
            if civil_id is None:
                user_data.pop("civil_id", None)
            else:
                user_data["civil_id"] = civil_id
            attrs["user"] = user_data
        return super().validate(attrs)

    def to_internal_value(self, data):
        """Convert empty strings to None for social media link fields."""
        # Call the parent method to get the initial validated data
        validated_data = super().to_internal_value(data)

        if "user" in validated_data:
            user_data = validated_data["user"]
            # List of fields to check
            social_media_fields = [
                "instagram_link",
                "whatsapp_link",
                "linkedin_link",
                "facebook_link",
                "twitter_link",
            ]
            # Replace "" with None for each social media field
            for field in social_media_fields:
                if field in user_data and user_data[field] == "":
                    user_data[field] = None

        return validated_data

    def update(self, instance, validated_data):
        """Update both `VolunteerProfile` and `CustomUser` fields."""
        user_data = validated_data.pop("user", {})
        interest_names = validated_data.pop("interest_names", None)

        if user_data.get("dob"):
            dob = user_data["dob"]
            if isinstance(dob, str):
                # Convert string to date object
                dob = datetime.strptime(dob, "%Y-%m-%d").date()
            user_data["birth_year"] = dob.year if dob else None

        # Update VolunteerProfile fields
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()

        # Update User fields
        user = instance.user
        for attr, value in user_data.items():
            if attr == "_interests":
                user._interests.set(value)  # Set the many-to-many relationship
            else:
                setattr(user, attr, value)
        user.save()

        # Normalize and update interests
        if interest_names is not None:
            interests = []
            for interest_data in interest_names:
                name_en = interest_data.get("name_en", "").strip()
                name_ar = interest_data.get("name_ar", "").strip()
                interest_type = interest_data.get("interest_type", "").strip().lower()
                if name_en and name_ar:
                    interest, _ = Interest.objects.get_or_create(
                        name_en=name_en,
                        name_ar=name_ar,
                        defaults={"interest_type": interest_type},
                    )
                    # Update interest_type if it already exists
                    if interest.interest_type != interest_type:
                        interest.interest_type = interest_type
                        interest.save()
                    interests.append(interest)
            user.interests.set(interests)

        return instance

    def get_badge_info(self, obj):
        """
        Return current year's badge info from VolunteerStatistics.
        Fetches from the year-level record (month=NULL) for the current year.
        """

        current_year = timezone.now().year

        # Get current year's badge from VolunteerStatistics year-level record
        year_stats = obj.user.volunteer_statistics.filter(
            year=current_year, month__isnull=True  # Year-level record contains the badge
        ).first()

        if year_stats and year_stats.badge:
            return {"id": year_stats.badge.id, "name": year_stats.badge.name}

        # Fallback to user.badge if no year-level record exists yet
        badge = obj.user.badge
        if badge:
            return {"id": badge.id, "name": badge.name}

        return None

    def get_statistics(self, obj):
        """
        Sum statistics from monthly records only.
        Excludes year-level records (month=NULL) to avoid double-counting.
        """
        # Get all-time statistics from monthly records only
        stats = obj.user.volunteer_statistics.filter(
            month__isnull=False  # Only monthly records
        ).aggregate(
            total_hours=Sum("volunteer_hours"),
            total_opportunities=Sum("opportunities_participated"),
            # total_certificates=Sum("certificates_earned"),
            opportunities_organized=Sum("opportunities_organized"),
        )
        total_certificates = obj.total_certificates
        return {
            "current_year": {
                "hours": obj.current_year_hours,
                "rank": obj.current_rank,
                # \"badge\": obj.current_badge,
            },
            "all_time": {
                "total_hours": round(stats["total_hours"], 2) if stats["total_hours"] else 0,
                "total_opportunities": round(stats["total_opportunities"], 2)
                if stats["total_opportunities"]
                else 0,
                "total_certificates": total_certificates,
                # if stats["total_certificates"]
                # else 0,
                "opportunities_organized": round(stats["opportunities_organized"], 2)
                if stats["opportunities_organized"]
                else 0,
            },
        }


# --- Volunteer Verification Serializer ---
class VolunteerVerificationSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(source="user.email", read_only=True)
    nickname = serializers.CharField(read_only=True)

    class Meta:
        model = VolunteerProfile
        fields = [
            "id",
            "uuid",
            "email",
            "nickname",
            "is_verified",
            "is_public",
            "total_volunteer_hours",
            "total_opportunities",
            "total_certificates",
            "opportunities_organized",
            "current_rank",
            "current_year_hours",
            "current_badge",
        ]


class BadgeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Badge
        fields = ["id", "name", "description", "min_hours", "max_hours", "priority"]


class VolunteerStatisticsSummaryListSerializer(serializers.Serializer):
    yearly_hours = serializers.ListField(
        child=serializers.DictField(child=serializers.IntegerField())
    )
    grand_total_hours = serializers.IntegerField()
    learn_serve_opportunities_completed = serializers.IntegerField()
    volunteer_opportunities_completed = serializers.IntegerField()
    relief_trips = serializers.IntegerField()


class TopVolunteerIndividualSerializer(serializers.Serializer):
    user_id = serializers.IntegerField()
    name = serializers.CharField()
    nickname = serializers.CharField()
    volunteer_hours = serializers.FloatField()
    organizing_hours = serializers.IntegerField()
    profile_pic = serializers.SerializerMethodField()
    total_hours = serializers.SerializerMethodField()
    gender_display = serializers.SerializerMethodField()
    is_public = serializers.SerializerMethodField()
    user_type = serializers.SerializerMethodField()
    badge_info = serializers.DictField(allow_null=True)

    def get_user_type(self, obj):
        return "volunteer"

    def get_is_public(self, obj):
        user = obj.get("user")
        if user and hasattr(user, "volunteer_profile"):
            return user.volunteer_profile.is_public
        return False

    def get_gender_display(self, obj):
        try:
            user = obj.get("user")
            if user and hasattr(user, "volunteer_profile"):
                volunteer_profile = user.volunteer_profile
                if volunteer_profile._gender:
                    return {
                        "id": volunteer_profile._gender.id,
                        "choice_type": volunteer_profile._gender.choice_type.name,
                        "value_en": volunteer_profile._gender.value_en,
                        "value_ar": volunteer_profile._gender.value_ar,
                    }
            return None
        except VolunteerProfile.DoesNotExist:
            return None

    def get_total_hours(self, obj):
        return (obj.get("volunteer_hours", 0.0) or 0.0) + (obj.get("organizing_hours", 0) or 0)

    def get_profile_pic(self, obj):
        user = obj.get("user")
        if user and user.profile_pic:
            return user.profile_pic.url
        elif user.social_profile_pic_url:
            return user.social_profile_pic_url
        return None


class TopVolunteerTeamSerializer(serializers.Serializer):
    organization_id = serializers.IntegerField()
    organization_name = serializers.CharField()
    executed_opportunities = serializers.IntegerField()
    profile_pic = serializers.SerializerMethodField()
    user_type = serializers.SerializerMethodField()
    badge_info = serializers.DictField(allow_null=True)

    def get_user_type(self, obj):
        return "organization"

    def get_profile_pic(self, obj):
        user = obj.get("user")
        if user and user.profile_pic:
            return user.profile_pic.url
        elif user.social_profile_pic_url:
            return user.social_profile_pic_url
        return None


class TopCompanyGovernmentSerializer(serializers.Serializer):
    organization_id = serializers.IntegerField()
    organization_name = serializers.CharField()
    sponsored_count = serializers.IntegerField()
    profile_pic = serializers.SerializerMethodField()
    user_type = serializers.SerializerMethodField()
    badge_info = serializers.DictField(allow_null=True)

    def get_user_type(self, obj):
        return "organization"

    def get_profile_pic(self, obj):
        user = obj.get("user")
        if user and user.profile_pic:
            return user.profile_pic.url
        elif user.social_profile_pic_url:
            return user.social_profile_pic_url
        return None


class VolunteerOpportunityDetailSerializer(serializers.Serializer):
    title_en = serializers.CharField(read_only=True)
    title_ar = serializers.CharField(read_only=True)
    year = serializers.SerializerMethodField()

    def get_year(self, obj):
        return obj.created_at.year if obj.created_at else None


logger = logging.getLogger(__name__)


class VolunteerDetailViewSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()
    qr_code_url = serializers.SerializerMethodField()
    total_volunteer_hours = serializers.SerializerMethodField()
    opportunities = serializers.SerializerMethodField()

    class Meta:
        model = VolunteerProfile
        fields = [
            "full_name",
            "qr_code_url",
            "opportunities",
            "total_volunteer_hours",
            "total_opportunities",
            "total_certificates",
            "opportunities_organized",
        ]

    def get_total_volunteer_hours(self, obj):
        return round(obj.total_volunteer_hours, 2)

    def get_full_name(self, obj):
        return obj.user.get_full_name()

    def get_qr_code_url(self, obj):
        if obj.qr_code:
            return obj.qr_code.url
        return None

    def get_opportunities(self, obj):
        # Collect opportunities
        # Filter LearnServeOpportunity where user is registered, attended, and certified
        # AND the opportunity type is "Course"
        opportunities = (
            LearnServeOpportunity.objects.filter(
                learn_serve_registrations__user=obj.user,
                learn_serve_registrations__is_attended=True,
                learn_serve_registrations__is_certified=True,
                _learning_type__value_en="Course",
            )
            .distinct()
            .order_by("-created_at")
        )

        # Serialize & add row numbers
        serialized_opps = []
        for index, opp in enumerate(opportunities, start=1):
            opp_data = VolunteerOpportunityDetailSerializer(opp).data
            opp_data["row_number"] = index
            serialized_opps.append(opp_data)

        # If PDF requested, render all in one go
        request = self.context.get("request")
        paginator = self.context.get("paginator")

        if request and request.query_params.get("download") == "true":
            try:
                context = {
                    "full_name": self.get_full_name(obj),
                    "qr_code_url": self.get_qr_code_url(obj),
                    "opportunities": serialized_opps,
                    "statistics": {
                        "total_volunteer_hours": convert_decimal_hours_to_display(
                            obj.total_volunteer_hours
                        ),
                        "total_opportunities": obj.total_opportunities,
                        "total_certificates": obj.total_certificates,
                        "opportunities_organized": obj.opportunities_organized,
                    },
                }

                # Templates
                main_template = get_template("volunteerprofile/volunteer_opportunities.html")
                header_template = get_template("volunteerprofile/header.html")
                footer_template = get_template("volunteerprofile/footer.html")

                html_content = main_template.render(context)
                header_html = header_template.render(context)
                footer_html = footer_template.render(context)

                # Write header/footer temp files
                with tempfile.NamedTemporaryFile(delete=False, suffix=".html") as header_file:
                    header_file.write(header_html.encode("utf-8"))
                    header_file_path = header_file.name

                with tempfile.NamedTemporaryFile(delete=False, suffix=".html") as footer_file:
                    footer_file.write(footer_html.encode("utf-8"))
                    footer_file_path = footer_file.name

                # PDF filename
                filename = f"volunteer_opportunities_{obj.user.id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
                file_path = os.path.join(
                    settings.STORAGE_PATH, "volunteer_reports", str(obj.user.id), filename
                )

                # Generate PDF
                pdf_content = pdfkit.from_string(
                    html_content,
                    False,
                    options={
                        "enable-local-file-access": "",
                        "encoding": "UTF-8",
                        "page-size": "A4",
                        "margin-left": "0mm",
                        "margin-right": "0mm",
                        "margin-top": "20mm",
                        "header-html": "",
                        "footer-html": "",
                        "zoom": "1.0",
                        "dpi": "96",
                        "disable-smart-shrinking": "",
                        "load-error-handling": "ignore",
                        "print-media-type": "",
                        "--header-html": header_file_path,
                        "--footer-html": footer_file_path,
                        "--header-spacing": "5",
                        "--footer-spacing": "5",
                    },
                    configuration=pdfkit.configuration(wkhtmltopdf=settings.HTML_TO_PDF_PATH),
                )

                os.unlink(header_file_path)
                os.unlink(footer_file_path)

                # Save PDF to storage
                default_storage.save(file_path, ContentFile(pdf_content))
                download_url = default_storage.url(file_path)

                return {"pdf_url": download_url, "filename": filename}

            except Exception as e:
                return {"error": f"Error generating PDF: {str(e)}"}

        # Handle pagination as before
        if (
            request
            and paginator
            and request.query_params.get("page")
            and request.query_params.get("limit")
        ):
            opportunities = paginator.paginate_queryset(opportunities, request)
            serialized_data = VolunteerOpportunityDetailSerializer(
                opportunities, many=True
            ).data
            return paginator.get_paginated_response(serialized_data).data

        return VolunteerOpportunityDetailSerializer(opportunities, many=True).data


class VolunteerProfileWithUserSerializer(VolunteerProfileSerializer):
    user = CustomUserSerializer(read_only=True)
