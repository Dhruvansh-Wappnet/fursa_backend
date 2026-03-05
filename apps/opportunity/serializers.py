from __future__ import annotations

from datetime import date

import requests
from django.conf import settings
from django.core.exceptions import ObjectDoesNotExist
from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import ValidationError

from .constants import AttendanceStatusChoices
from .models import FeedbackLike
from .models import Interest
from .models import LearnServeOpportunity
from .models import LearnServeOpportunityAssignment
from .models import LearnServeOpportunityRegistration
from .models import LearnServeOpportuntiyTimeSlot
from .models import OpportunityFeedback
from .models import OpportunityImage
from .models import OpportunitySponsorImage
from .models import ScanPermission
from .models import VolunteerOpportunity
from .models import VolunteerOpportunityAssignment
from .models import VolunteerOpportunityAttendance
from .models import VolunteerOpportunityRegistration
from .models import VolunteerOpportunityRole
from .models import VolunteerOpportunityTeam
from apps.authentication.constants import UserType
from apps.authentication.models import CustomUser as User
from apps.authentication.models import UserTypeApproval
from apps.authentication.serializers import InterestSerializer
from apps.authentication.serializers import UserSerializer
from apps.authentication.tasks import send_dynamic_email
from apps.authentication.utils import send_admin_notification_email
from apps.base.models import Config
from apps.base.models import MasterChoice
from apps.base.serializers import MasterChoiceSerializer
from apps.event.models import Event
from apps.event.models import EventOpportunityAttendance
from apps.my_calendar.models import MyCalendar
from apps.notification.utils import create_notification_for_users
from apps.opportunity.constants import LanguageChoices
from apps.opportunity.constants import OpportunityStatusChoices
from apps.opportunity.utils import get_volunteer_emergency_contact_row
from apps.opportunity.utils import generate_excel_download_url
from apps.organizationprofile.constants import OrganizationStatusChoices
from apps.organizationprofile.models import OrganizationProfile
from apps.organizationprofile.models import OrganizationStatistics
from apps.volunteerprofile.models import VolunteerProfile
from apps.volunteerprofile.models import VolunteerStatistics


def check_time_conflict_for_user(
    user, start_date, end_date, start_time, end_time, exclude_opportunity_id=None
):
    """
    Checks if the user has any created or registered opportunities that overlap with the given date/time.
    """

    # Opportunities created by the user (exclude current if updating)
    created_vol_opps = VolunteerOpportunity.objects.filter(created_by=user, is_deleted=False)
    created_ls_opps = LearnServeOpportunity.objects.filter(created_by=user, is_deleted=False)
    if exclude_opportunity_id:
        created_vol_opps = created_vol_opps.exclude(id=exclude_opportunity_id)
        created_ls_opps = created_ls_opps.exclude(id=exclude_opportunity_id)

    # Opportunities registered by the user
    registered_vol_opps = VolunteerOpportunity.objects.filter(
        registrations__user=user, registrations__is_deleted=False, is_deleted=False
    )
    registered_ls_opps = LearnServeOpportunity.objects.filter(
        learn_serve_registrations__user=user,
        learn_serve_registrations__is_deleted=False,
        is_deleted=False,
    )

    all_opps = (
        list(created_vol_opps)
        + list(created_ls_opps)
        + list(registered_vol_opps)
        + list(registered_ls_opps)
    )

    for opp in all_opps:
        # Skip if missing dates/times
        if not opp.start_date or not opp.end_date or not opp.start_time or not opp.end_time:
            continue
        # Check date overlap
        if end_date < opp.start_date or opp.end_date < start_date:
            continue
        # Check time overlap
        if start_time < opp.end_time and end_time > opp.start_time:
            return opp
    return None


# Translation helper for opportunity data
def translate_opportunity_data(data, source_lang=None):
    if source_lang is None:
        source_lang = data.get("primary_language", "en")
    if source_lang == LanguageChoices.ENGLISH:
        source, target = "en", "ar"
        title_source = data.get("title_en")
        desc_source = data.get("description_en")
    else:
        source, target = "ar", "en"
        title_source = data.get("title_ar")
        desc_source = data.get("description_ar")

    translated_data = data.copy()

    def translate_text(text, source, target):
        if not text:
            return None
        try:
            response = requests.post(
                f"https://translation.googleapis.com/language/translate/v2?key={settings.GOOGLE_TRANSLATE_API_KEY}",
                headers={"Content-Type": "application/json"},
                json={"q": text, "source": source, "target": target, "format": "text"},
            )
            response.raise_for_status()
            return response.json()["data"]["translations"][0]["translatedText"]
        except Exception as e:  # noqa
            # Log error and return original text as fallback
            return text

    if source == LanguageChoices.ENGLISH:
        translated_data["title_ar"] = translate_text(title_source, source, target)
        translated_data["description_ar"] = translate_text(desc_source, source, target)
    else:
        translated_data["title_en"] = translate_text(title_source, source, target)
        translated_data["description_en"] = translate_text(desc_source, source, target)

    return translated_data


def translate_interest_name(name, source_lang="en", target_lang="ar"):
    try:
        response = requests.post(
            f"https://translation.googleapis.com/language/translate/v2?key={settings.GOOGLE_TRANSLATE_API_KEY}",
            headers={"Content-Type": "application/json"},
            json={
                "q": name,
                "source": source_lang,
                "target": target_lang,
                "format": "text",
            },
        )
        response.raise_for_status()
        return response.json()["data"]["translations"][0]["translatedText"]
    except Exception as e:  # noqa
        # Log error and return original name as fallback
        return name


def fetch_location_from_google_api(latitude, longitude):
    """
    Fetch location details in English and Arabic using Google Maps API.
    """
    google_api_key = settings.GOOGLE_TRANSLATE_API_KEY
    base_url = "https://maps.googleapis.com/maps/api/geocode/json"

    def get_location(lang):
        response = requests.get(
            base_url,
            params={
                "latlng": f"{latitude},{longitude}",
                "key": google_api_key,
                "language": lang,
            },
        )
        response.raise_for_status()
        results = response.json().get("results", [])
        if results:
            return results[0].get("formatted_address", None)
        return None

    location_en = get_location("en")
    location_ar = get_location("ar")
    return location_en, location_ar


class OpportunityImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = OpportunityImage
        fields = ["id", "image", "is_after_completed"]


class OpportunitySponsorImageSerializer(serializers.ModelSerializer):
    image = serializers.SerializerMethodField()
    organization = serializers.SerializerMethodField()

    class Meta:
        model = OpportunitySponsorImage
        fields = ["id", "image", "organization", "position"]

    def get_image(self, obj):
        # Get profile_pic of organization if present, else social_profile_pic_url, else null
        if obj.organization:
            if obj.organization.user.profile_pic:
                return self.context["request"].build_absolute_uri(
                    obj.organization.user.profile_pic.url
                )
            elif obj.organization.user.social_profile_pic_url:
                return obj.organization.user.social_profile_pic_url
        return None

    def get_organization(self, obj):
        # Return organization with id and company_name as full_name
        if obj.organization:
            return {
                "id": obj.organization.id,
                "full_name": obj.organization.company_name or obj.organization.nickname,
            }
        return None


class CustomUserSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(source="get_full_name", read_only=True)
    gender_display = serializers.SerializerMethodField()
    is_public = serializers.SerializerMethodField()
    user_contact_number = serializers.SerializerMethodField(read_only=True)
    nickname = serializers.SerializerMethodField()
    emergency_contact_relationship_display = serializers.SerializerMethodField()

    class Meta:
        model = User  # Assuming CustomUser, not User
        fields = [
            "id",
            "username",
            "email",
            "user_type",
            "first_name",
            "last_name",
            "full_name",
            "profile_pic",
            "country_code",
            "phone_number",
            "nationality",
            "dob",
            "birth_year",
            "instagram_link",
            "whatsapp_link",
            "linkedin_link",
            "facebook_link",
            "twitter_link",
            "gender_display",
            "is_public",
            "user_contact_number",
            "nickname",
            "emergency_contact_name",
            "emergency_contact_phone",
            "emergency_contact_country_code",
            "emergency_contact_civil_id",
            "emergency_contact_relationship",
            "emergency_contact_relationship_display",
        ]
        read_only_fields = ["id", "email", "user_type", "full_name"]

    def get_nickname(self, obj):
        if obj.user_type == UserType.VOLUNTEERS and hasattr(obj, "volunteer_profile"):
            return obj.volunteer_profile.nickname
        elif obj.user_type == UserType.ORGANIZATIONS:
            return obj.get_full_name()
        return None

    def get_user_contact_number(self, obj):
        if not obj.country_code:
            return obj.phone_number
        return f"{obj.country_code}-{obj.phone_number}"

    def get_is_public(self, obj):
        if obj.user_type == UserType.ORGANIZATIONS and hasattr(obj, "organizer_profile"):
            return True
        elif obj.user_type == UserType.VOLUNTEERS and hasattr(obj, "volunteer_profile"):
            return obj.volunteer_profile.is_public
        return False

    def get_gender_display(self, obj):
        try:
            volunteer_profile = obj.volunteer_profile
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

    def get_emergency_contact_relationship_display(self, obj):
        if obj.emergency_contact_relationship:
            return MasterChoiceSerializer(obj.emergency_contact_relationship).data
        return None

    def to_representation(self, instance):
        representation = super().to_representation(instance)
        request = self.context.get("request")
        if instance.is_social_login:
            if instance.profile_pic:
                representation["profile_pic"] = (
                    request.build_absolute_uri(instance.profile_pic.url)
                    if request
                    else instance.profile_pic.url
                )
            elif instance.social_profile_pic_url:
                representation["profile_pic"] = instance.social_profile_pic_url
            else:
                representation["profile_pic"] = None
        else:
            if instance.profile_pic:
                representation["profile_pic"] = (
                    request.build_absolute_uri(instance.profile_pic.url)
                    if request
                    else instance.profile_pic.url
                )
            else:
                representation["profile_pic"] = None
        return representation


class VolunteerOpportunitySerializer(serializers.ModelSerializer):
    has_scan_permission = serializers.SerializerMethodField(read_only=True)
    opportunity_images = OpportunityImageSerializer(many=True, read_only=True)
    opportunity_sponsor_images = OpportunitySponsorImageSerializer(many=True, read_only=True)
    interests = InterestSerializer(many=True, read_only=True)

    _interests = serializers.PrimaryKeyRelatedField(
        queryset=MasterChoice.objects.filter(
            choice_type__name="volunteer_opportunity_interest"
        ),
        many=True,
        write_only=True,
        required=False,
    )

    interest_display = serializers.SerializerMethodField()

    interest_names = serializers.ListField(
        child=serializers.DictField(), write_only=True, required=False
    )
    license_image = serializers.ImageField(required=False, allow_null=True)
    user_type = serializers.CharField(source="created_by.user_type", read_only=True)
    registration_link = serializers.URLField(source="generated_link", read_only=True)
    gender = serializers.PrimaryKeyRelatedField(
        queryset=MasterChoice.objects.filter(choice_type__name="opportunity_gender"),
        source="_gender",
        write_only=True,
        required=False,
    )
    after_completed_images_count = serializers.SerializerMethodField(read_only=True)

    gender_display = serializers.SerializerMethodField()

    opportunity_type = serializers.SerializerMethodField()

    is_registered = serializers.SerializerMethodField(read_only=True)
    is_saved_to_calendar = serializers.SerializerMethodField(read_only=True)

    registered_volunteers_count = serializers.SerializerMethodField(read_only=True)
    created_by = CustomUserSerializer(read_only=True)
    total_roles = serializers.SerializerMethodField(read_only=True)
    all_registered_user = serializers.SerializerMethodField(read_only=True)
    opportunity_id = serializers.IntegerField(
        write_only=True, required=False, allow_null=True
    )  # For update operations
    manual_tracking = serializers.SerializerMethodField(read_only=True)

    # Override link field to accept any string format (will be normalized in validate_link)
    link = serializers.CharField(required=False, allow_blank=True, allow_null=True)

    class Meta:
        model = VolunteerOpportunity
        fields = [
            "id",
            "approval_status",
            "opportunity_status",
            "title_en",
            "title_ar",
            "description_en",
            "description_ar",
            "due_date",
            "start_date",
            "end_date",
            "opportunity_nationality",
            "participants_needed",
            "from_age",
            "to_age",
            "start_time",
            "end_time",
            "latitude",
            "longitude",
            "link",
            "is_calendar",
            "primary_language",
            "volunteer_hours_per_day",
            "gender",
            "gender_display",
            "is_public",
            "license_image",
            "is_relief",
            "is_interview_needed",
            "is_urgent",
            "is_supports_disabled",
            "interests",
            "interest_names",
            "opportunity_images",
            "opportunity_sponsor_images",
            "created_by",
            "user_type",
            "registration_link",
            "after_completed_images_count",
            "opportunity_type",
            "registered_volunteers_count",
            "is_registered",
            "is_saved_to_calendar",
            "location_en",
            "location_ar",
            "interest_display",
            "_interests",
            "is_kuwaitis",
            "total_roles",
            "all_registered_user",
            "opportunity_id",
            "has_scan_permission",
            "manual_tracking",
        ]
        read_only_fields = [
            "id",
            "created_by",
            "created_at",
            "updated_at",
            "interests",
            "user_type",
            "registration_link",
            "after_completed_images_count",
            "opportunity_type",
            "registered_volunteers_count",
            "location_en",
            "location_ar",
            "total_roles",
            "all_registered_user",
            "opportunity_id",
        ]

    def get_manual_tracking(self, obj):
        config = Config.objects.first()
        threshold = getattr(config, "manual_attendance_threshold", None)

        if threshold is not None and obj.participants_needed is not None:
            return obj.participants_needed >= threshold
        return False

    def get_has_scan_permission(self, obj):
        request = self.context.get("request")
        if not request or not hasattr(request, "user") or request.user.is_anonymous:
            return False
        scan_perm = ScanPermission.objects.filter(
            opportunity=obj, user=request.user, is_deleted=False
        ).first()
        return bool(scan_perm and scan_perm.is_allowed)

    def get_all_registered_user(self, obj):
        """Return a list of all registered users for this opportunity."""
        return [
            {
                "id": user.user.id,
                "email": user.user.email,
            }
            for user in obj.registrations.all()
        ]

    def get_total_roles(self, obj):
        """Count the number of roles for this opportunity."""
        return obj.roles.count()

    def get_interest_display(self, obj):
        """Return the serialized interest details in response."""
        if obj._interests.exists():
            return MasterChoiceSerializer(obj._interests.all(), many=True).data
        return None

    def get_opportunity_type(self, obj):
        return "volunteer_opportunity"

    def get_gender_display(self, obj):
        return MasterChoiceSerializer(obj._gender).data if obj._gender else None

    def get_after_completed_images_count(self, obj):
        """Count only images with is_after_completed=True."""
        return obj.opportunity_images.filter(is_after_completed=True).count()

    def get_registered_volunteers_count(self, obj):
        """Count the number of registered volunteers for this opportunity."""
        return obj.registrations.all().count()

    def get_is_registered(self, obj):
        request = self.context.get("request")
        if not request or not hasattr(request, "user") or request.user.is_anonymous:
            return False

        # If the requesting user is the creator, return False as they're not "registered"
        if obj.created_by == request.user:
            return False

        # Check if the current user is registered for this opportunity
        return VolunteerOpportunityRegistration.objects.filter(
            opportunity=obj, user=request.user, is_deleted=False
        ).exists()

    def get_is_saved_to_calendar(self, obj):
        request = self.context.get("request")
        if not request or not hasattr(request, "user") or request.user.is_anonymous:
            return False

        # Check if the current user has saved this opportunity to their calendar
        return MyCalendar.objects.filter(
            user=request.user, volunteer_opportunity=obj, is_saved=True
        ).exists()

    def validate_link(self, value):
        """
        Validate and normalize the link field.
        Handles all valid WhatsApp link formats:
        - wa.me/96555444285
        - api.whatsapp.com/send?phone=96555444285
        - whatsapp.com/send?phone=96555444285
        - chat.whatsapp.com/XXXXX
        - wa.link/XXXXX

        If the URL doesn't start with http:// or https://, prepend https://
        """
        from django.core.validators import URLValidator
        from django.core.exceptions import ValidationError as DjangoValidationError

        # Handle empty/null values
        if not value or value.strip() == "":
            return None

        # Strip whitespace
        value = value.strip()

        # If already has protocol, validate and return
        if value.startswith(("http://", "https://")):
            validator = URLValidator()
            try:
                validator(value)
                return value
            except DjangoValidationError:
                raise serializers.ValidationError(
                    {"link": {"en": "Enter a valid URL.", "ar": "أدخل عنوان URL صالحًا."}}
                )

        # Prepend https:// for URLs without protocol
        normalized_url = f"https://{value}"

        # Validate the normalized URL
        validator = URLValidator()
        try:
            validator(normalized_url)
            return normalized_url
        except DjangoValidationError:
            raise serializers.ValidationError(
                {"link": {"en": "Enter a valid URL.", "ar": "أدخل عنوان URL صالحًا."}}
            )

    def validate_user_type(self, user):
        if user.user_type == "volunteer":
            volunteer_profile = getattr(user, "volunteer_profile", None)

            if user.is_banned:
                raise ValidationError(
                    {
                        "user": {
                            "en": "Your account has been suspended due to repeated non-attendance. Please contact support for assistance.",
                            "ar": "تم تعليق حسابك بسبب التغيب المتكرر. يرجى التواصل مع الدعم للحصول على المساعدة",
                        }
                    }
                )

            if not volunteer_profile or not volunteer_profile.is_verified:
                raise ValidationError(
                    {
                        "non_field_errors": {
                            "en": "Volunteer must be verified to create opportunities.",
                            "ar": "يجب أن يتم التحقق من المتطوع لإنشاء الفرص.",
                        }
                    }
                )
        elif user.user_type == "organization":
            org_profile = getattr(user, "organizer_profile", None)
            if (
                not org_profile
                or org_profile.organization_status != OrganizationStatusChoices.APPROVED
            ):
                raise ValidationError(
                    {
                        "non_field_errors": {
                            "en": "Organization must be approved to create opportunities.",
                            "ar": "يجب أن يتم الموافقة على المنظمة لإنشاء الفرص.",
                        }
                    }
                )
        else:
            raise ValidationError(
                {
                    "non_field_errors": {
                        "en": "Invalid user type for creating opportunities.",
                        "ar": "نوع المستخدم غير صالح لإنشاء الفرص.",
                    }
                }
            )
        return True

    def validate(self, data):
        if not data.get("title_en") and not data.get("title_ar"):
            instance = self.instance
            if instance and not (instance.title_en or instance.title_ar):
                raise ValidationError(
                    {
                        "non_field_errors": {
                            "en": "At least one title (English or Arabic) is required.",
                            "ar": "مطلوب عنوان واحد على الأقل (بالإنجليزية أو بالعربية).",
                        }
                    }
                )
            if not instance:
                raise ValidationError(
                    {
                        "non_field_errors": {
                            "en": "At least one title (English or Arabic) is required.",
                            "ar": "مطلوب عنوان واحد على الأقل (بالإنجليزية أو بالعربية).",
                        }
                    }
                )

        if "primary_language" not in data and not self.instance:
            raise ValidationError(
                {
                    "non_field_errors": {
                        "en": "This field is required.",
                        "ar": "هذا الحقل مطلوب.",
                    }
                }
            )

        start_date = data.get("start_date")
        end_date = data.get("end_date")
        if start_date and end_date and start_date > end_date:
            raise ValidationError(
                {
                    "non_field_errors": {
                        "en": "End date must be after start date.",
                        "ar": "يجب أن يكون تاريخ الانتهاء بعد تاريخ البدء.",
                    }
                }
            )

        latitude = data.get("latitude")
        longitude = data.get("longitude")
        if latitude and longitude:
            location_en, location_ar = fetch_location_from_google_api(latitude, longitude)
            data["location_en"] = location_en
            data["location_ar"] = location_ar

        request = self.context["request"]
        for key in request.FILES:
            if key.startswith("opportunity_sponsor_images_"):
                idx = key.split("_")[-1]
                organization_id = request.POST.get(
                    f"opportunity_sponsor_images_organization_{idx}"
                )
                if organization_id:
                    if not OrganizationProfile.objects.filter(id=organization_id).exists():
                        raise ValidationError(
                            {
                                "non_field_errors": {
                                    "en": f"Invalid organization ID: {organization_id}",
                                    "ar": f"معرف المنظمة غير صالح: {organization_id}",
                                }
                            }
                        )

        user = request.user
        # Get dates/times from data or instance
        start_date = data.get("start_date") or (
            self.instance.start_date if self.instance else None
        )
        end_date = data.get("end_date") or (self.instance.end_date if self.instance else None)
        start_time = data.get("start_time") or (
            self.instance.start_time if self.instance else None
        )
        end_time = data.get("end_time") or (self.instance.end_time if self.instance else None)

        # Only check if all fields are present
        # Only check if all fields are present
        if start_date and end_date and start_time and end_time:
            if user.user_type == "volunteer":
                exclude_id = self.instance.id if self.instance else None
                conflict = check_time_conflict_for_user(
                    user,
                    start_date,
                    end_date,
                    start_time,
                    end_time,
                    exclude_opportunity_id=exclude_id,
                )
                if conflict:
                    raise serializers.ValidationError(
                        {
                            "non_field_errors": {
                                "en": f"You cannot create or join this opportunity due to a time conflict with another opportunity: {getattr(conflict, 'title_en', str(conflict))}.",
                                "ar": f"لا يمكنك إنشاء أو الانضمام إلى هذه الفرصة بسبب تعارض الوقت مع فرصة أخرى: {getattr(conflict, 'title_ar', str(conflict))}.",
                            }
                        }
                    )
        return data

    def create(self, validated_data):
        # interest_names = validated_data.pop("interest_names", [])
        _interests = validated_data.pop("_interests", None)

        interest_names = validated_data.pop("interest_names", [])

        # Fetch interest_names from request.POST manually
        request = self.context["request"]
        manual_interest_names = []
        i = 0
        while True:
            name_en_key = f"interest_names[{i}][name_en]"
            name_ar_key = f"interest_names[{i}][name_ar]"
            interest_type_key = f"interest_names[{i}][interest_type]"

            if name_en_key not in request.POST and name_ar_key not in request.POST:
                break  # No more interest_names entries

            interest_data = {
                "name_en": request.POST.get(name_en_key, "").strip(),
                "name_ar": request.POST.get(name_ar_key, "").strip(),
                "interest_type": request.POST.get(interest_type_key, "").strip().lower(),
            }
            manual_interest_names.append(interest_data)
            i += 1

        interest_names = manual_interest_names

        validated_data = translate_opportunity_data(validated_data)
        user = self.context["request"].user

        self.validate_user_type(user)
        validated_data["created_by"] = user

        opportunity_id = validated_data.pop("opportunity_id", None)

        if opportunity_id:
            opportunity_license = VolunteerOpportunity.objects.get(
                id=opportunity_id
            ).license_image
            if opportunity_license:
                validated_data.pop("license_image", None)
                validated_data["license_image"] = opportunity_license

        opportunity = VolunteerOpportunity.objects.create(**validated_data)

        if user.user_type == "volunteer":
            user.volunteer_profile.opportunities_organized += 0
            user.volunteer_profile.save()

            # Use opportunity start_date for month/year scoping if available
            event_date = getattr(opportunity, "start_date", None) or timezone.now().date()
            print("event_date: ", event_date)
            print("event_date_month: ", event_date.month)

            stats, created = VolunteerStatistics.objects.get_or_create(
                user=user,
                year=event_date.year,
                month=event_date.month,
                defaults={"opportunities_organized": 0},
            )

            if not created:
                stats.opportunities_organized += 0
                stats.save()

        if user.user_type == "organization":
            organization_hours = (  # noqa
                (opportunity.end_date - opportunity.start_date).total_seconds()
                / 86400
                * opportunity.volunteer_hours_per_day
            )

            # Use opportunity start_date for month/year scoping if available
            event_date = getattr(opportunity, "start_date", None) or timezone.now().date()
            print("event_date: ", event_date)
            print("event_date_month: ", event_date.month)
            stats, created = OrganizationStatistics.objects.get_or_create(
                user=user,
                year=event_date.year,
                month=event_date.month,
                defaults={
                    "organization_hours": 0,
                    "vol_opportunity_organized": 0,
                },
            )

            if not created:
                stats.vol_opportunity_organized += 0
                stats.save()

            # Update sponsor statistics for each sponsoring organization

        user_approval = UserTypeApproval.objects.filter(
            user_type=opportunity.created_by.user_type
        ).first()
        if not user_approval.requires_approval:
            opportunity.approval_status = OrganizationStatusChoices.APPROVED
            opportunity.save()
        else:
            try:
                deep_link = f"{settings.BACKEND_HOST}/admin/opportunity/volunteeropportunity/"
                send_admin_notification_email(
                    template_name="admin_notification_new_opportunity",
                    context_data={
                        "opportunity_name": opportunity.title_en or opportunity.title_ar
                    },
                    deep_link=deep_link,
                )
            except Exception as e:
                print(f"Error sending notification: {e}")

        if opportunity.created_by.user_type == "organization" and not opportunity.is_public:
            org_profile = getattr(opportunity.created_by, "organizer_profile", None)
            if not org_profile:
                raise serializers.ValidationError(
                    {
                        "non_field_errors": {
                            "en": "User must have an associated OrganizationProfile for private opportunities.",
                            "ar": "يجب أن يكون لدى المستخدم ملف تعريف المنظمة المرتبط للفرص الخاصة.",
                        }
                    }
                )
            registration_link = f"{settings.FRONTEND_HOST}/volunteer-event-detail/{opportunity.id}/{org_profile.id}"
            opportunity.generated_link = registration_link
            opportunity.save()

        if _interests is not None:
            opportunity._interests.set(_interests)

        if interest_names:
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
                    if interest.interest_type != interest_type:
                        interest.interest_type = interest_type
                        interest.save()
                    interests.append(interest)
            opportunity.interests.set(interests)

        request = self.context["request"]
        # Handle opportunity images
        # Check for both old and new style keys for backward compatibility
        for key in request.FILES:
            if key.startswith("new_opportunity_images_"):
                # New style - used in the update method
                OpportunityImage.objects.create(
                    volunteer_opportunity=opportunity,
                    image=request.FILES[key],
                    is_after_completed=False,
                )
            elif key.startswith("opportunity_images_"):
                # Old style - keep for backward compatibility
                idx = key.split("_")[-1]
                is_after_completed = (
                    request.POST.get(
                        f"opportunity_images_is_after_completed_{idx}", "false"
                    ).lower()
                    == "true"
                )
                OpportunityImage.objects.create(
                    volunteer_opportunity=opportunity,
                    image=request.FILES[key],
                    is_after_completed=is_after_completed,
                )

        existing_image_ids = request.POST.getlist("existing_image_ids", [])

        if existing_image_ids:
            new_images = OpportunityImage.objects.filter(
                id__in=existing_image_ids,
            )
            for image in new_images:
                OpportunityImage.objects.create(
                    volunteer_opportunity=opportunity,
                    image=image.image,
                    is_after_completed=False,
                )

        # Handle opportunity_sponsor_images (only organization_id and position, no image)
        i = 1
        while True:
            organization_key = f"opportunity_sponsor_images_organization_{i}"
            position_key = f"opportunity_sponsor_images_position_{i}"

            organization_id = request.POST.get(organization_key)
            position = request.POST.get(position_key)

            if not organization_id and not position:
                break

            sponsor_image_data = {
                "volunteer_opportunity": opportunity,
                "image": None,  # Explicitly set to null
                "organization": (
                    OrganizationProfile.objects.get(id=organization_id)
                    if organization_id
                    else None
                ),
                "position": int(position) if position else None,
            }

            # Create only if at least organization or position is provided
            if sponsor_image_data["organization"] or sponsor_image_data["position"]:
                OpportunitySponsorImage.objects.create(**sponsor_image_data)

                # Update sponsor statistics for the organization
                if sponsor_image_data["organization"]:
                    org_user = sponsor_image_data["organization"].user
                    event_date = (
                        getattr(opportunity, "start_date", None) or timezone.now().date()
                    )
                    stats, created = OrganizationStatistics.objects.get_or_create(
                        user=org_user,
                        year=event_date.year,
                        month=event_date.month,
                        defaults={"sponsored": 0},
                    )

                    if not created:
                        stats.sponsored += 0
                        stats.save()

            i += 1

        return opportunity

    def update(self, instance, validated_data):
        _interests = validated_data.pop("_interests", None)
        interest_names = validated_data.pop("interest_names", None)

        # Fetch interest_names from request.POST manually
        request = self.context["request"]
        manual_interest_names = []
        i = 0
        while True:
            name_en_key = f"interest_names[{i}][name_en]"
            name_ar_key = f"interest_names[{i}][name_ar]"
            interest_type_key = f"interest_names[{i}][interest_type]"

            if name_en_key not in request.POST and name_ar_key not in request.POST:
                break  # No more interest_names entries

            interest_data = {
                "name_en": request.POST.get(name_en_key, "").strip(),
                "name_ar": request.POST.get(name_ar_key, "").strip(),
                "interest_type": request.POST.get(interest_type_key, "").strip().lower(),
            }
            manual_interest_names.append(interest_data)
            i += 1

        interest_names = manual_interest_names

        retranslate = (
            self.context["request"].query_params.get("retranslate", "false").lower() == "true"
        )

        if retranslate:
            validated_data = translate_opportunity_data(
                validated_data, source_lang=instance.primary_language
            )

        # Handle license_image_removed flag
        license_image_removed = request.POST.get("license_image_removed") == "true"
        if license_image_removed:
            # Explicitly set license_image to None when the flag is true
            instance.license_image = None
            # Remove from validated_data if it exists to prevent overwriting with None
            if "license_image" in validated_data:
                del validated_data["license_image"]

        is_public = validated_data.get("is_public")

        # need to create the registration link if the opportunity is not public, need to check in the validated data
        if instance.created_by.user_type == "organization" and not is_public:
            org_profile = getattr(instance.created_by, "organizer_profile", None)
            if not org_profile:
                raise serializers.ValidationError(
                    {
                        "non_field_errors": {
                            "en": "User must have an associated OrganizationProfile for private opportunities.",
                            "ar": "يجب أن يكون لدى المستخدم ملف تعريف المنظمة المرتبط للفرص الخاصة.",
                        }
                    }
                )

            registration_link = f"{settings.FRONTEND_HOST}/volunteer-event-detail/{instance.id}/{org_profile.id}"
            instance.generated_link = registration_link
            instance.save()

        # Update instance fields, including opportunity_status if provided
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()

        if _interests is not None:
            instance._interests.set(_interests)

        if interest_names is None or not interest_names:
            # Clear existing interests if no interest_names are provided
            instance.interests.clear()
        else:
            # Process provided interest_names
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
                    if interest.interest_type != interest_type:
                        interest.interest_type = interest_type
                        interest.save()
                    interests.append(interest)
            instance.interests.set(interests)

        request = self.context["request"]

        # Handle opportunity images
        if instance.opportunity_status != "completed":
            # Get existing image IDs that should be kept
            existing_image_ids = request.POST.getlist("existing_image_ids", [])

            # Delete images that are not in the existing_image_ids list
            instance.opportunity_images.exclude(id__in=existing_image_ids).delete()

            # Add new images
            for key in request.FILES:
                if key.startswith("new_opportunity_images_"):
                    OpportunityImage.objects.create(
                        volunteer_opportunity=instance,
                        image=request.FILES[key],
                        is_after_completed=False,
                    )
        else:
            # For completed opportunities, handle differently
            # Get count of existing after-completed images
            current_after_completed_count = instance.opportunity_images.filter(
                is_after_completed=True
            ).count()

            # Count new images being added
            new_after_completed_count = sum(
                1 for key in request.FILES if key.startswith("new_opportunity_images_")
            )

            # Check if adding new images would exceed the limit
            if current_after_completed_count + new_after_completed_count > 10:
                raise serializers.ValidationError(
                    {
                        "non_field_errors": {
                            "en": "Cannot have more than 10 images marked as after completion when opportunity is completed.",
                            "ar": "لا يمكن أن يكون هناك أكثر من 10 صور تم وضع علامة عليها بعد الانتهاء عندما تكون الفرصة مكتملة.",
                        }
                    }
                )

            # For completed opportunities, keep existing images and add new ones
            for key in request.FILES:
                if key.startswith("new_opportunity_images_"):
                    OpportunityImage.objects.create(
                        volunteer_opportunity=instance,
                        image=request.FILES[key],
                        is_after_completed=True,
                    )

        # Handle sponsor images and update organization statistics
        if any(
            key.startswith("opportunity_sponsor_images_organization_") for key in request.POST
        ):
            # Extract sponsor-related keys from request.POST
            sponsor_keys = [
                key
                for key in request.POST
                if key.startswith("opportunity_sponsor_images_organization_")
            ]

            # Collect new sponsor data from the form
            new_sponsor_data = []
            for key in sponsor_keys:
                idx = key.split("_")[-1]
                organization_id = request.POST.get(
                    f"opportunity_sponsor_images_organization_{idx}"
                )
                position = request.POST.get(f"opportunity_sponsor_images_position_{idx}")

                if organization_id:  # Ensure organization_id is provided
                    new_sponsor_data.append(
                        {
                            "organization_id": int(organization_id),
                            "position": int(position) if position else None,
                        }
                    )

            # Get existing organization IDs from the opportunity's sponsor images
            existing_organization_ids = set(
                instance.opportunity_sponsor_images.values_list("organization_id", flat=True)
            )

            # Get new organization IDs from form data
            new_organization_ids = {data["organization_id"] for data in new_sponsor_data}

            # Identify added and removed organization IDs
            added_organization_ids = new_organization_ids - existing_organization_ids
            removed_organization_ids = existing_organization_ids - new_organization_ids

            # Update OrganizationStatistics for removed organizations
            event_date = getattr(instance, "start_date", None) or timezone.now().date()
            for org_id in removed_organization_ids:
                try:
                    org_user = OrganizationProfile.objects.get(id=org_id).user
                    stats, created = OrganizationStatistics.objects.get_or_create(
                        user=org_user,
                        year=event_date.year,
                        month=event_date.month,
                        defaults={"sponsored": 0},
                    )
                    if (
                        not created and stats.sponsored > 0
                    ):  # Ensure sponsored doesn't go negative
                        stats.sponsored -= 1
                        stats.save()
                except OrganizationProfile.DoesNotExist:
                    continue  # Skip if organization doesn't exist

            # Update OrganizationStatistics for added organizations
            for org_id in added_organization_ids:
                try:
                    org_user = OrganizationProfile.objects.get(id=org_id).user
                    stats, created = OrganizationStatistics.objects.get_or_create(
                        user=org_user,
                        year=event_date.year,
                        month=event_date.month,
                        defaults={"sponsored": 0},
                    )
                    if not created:
                        stats.sponsored += 0
                        stats.save()
                except OrganizationProfile.DoesNotExist:
                    continue  # Skip if organization doesn't exist

            # Update OpportunitySponsorImage records
            # Instead of deleting all, update existing and create new ones
            existing_sponsor_images = {
                img.organization_id: img for img in instance.opportunity_sponsor_images.all()
            }

            for data in new_sponsor_data:
                org_id = data["organization_id"]
                if org_id in existing_sponsor_images:
                    # Update existing sponsor image
                    sponsor_image = existing_sponsor_images[org_id]
                    sponsor_image.position = data["position"]
                    sponsor_image.save()
                else:
                    # Create new sponsor image
                    OpportunitySponsorImage.objects.create(
                        volunteer_opportunity=instance,
                        organization=OrganizationProfile.objects.get(id=org_id),
                        position=data["position"],
                        image=None,
                    )

            # Delete sponsor images for removed organizations
            instance.opportunity_sponsor_images.filter(
                organization_id__in=removed_organization_ids
            ).delete()

            instance.refresh_from_db()

        return instance

    def to_representation(self, instance):
        representation = super().to_representation(instance)
        request = self.context.get("request")
        # Add is_creator field
        if request and request.user.is_authenticated:
            representation["is_creator"] = instance.created_by == request.user
        else:
            representation["is_creator"] = False
        return representation


class LearnServeOpportunityTimeSlotSerializer(serializers.ModelSerializer):
    opportunity_start_date = serializers.DateField(
        source="opportunity.start_date", read_only=True
    )
    opportunity_end_date = serializers.DateField(source="opportunity.end_date", read_only=True)
    opportunity_start_time = serializers.TimeField(
        source="opportunity.start_time", read_only=True
    )
    opportunity_end_time = serializers.TimeField(source="opportunity.end_time", read_only=True)

    class Meta:
        model = LearnServeOpportuntiyTimeSlot
        fields = [
            "id",
            "opportunity",
            "date",
            "start_time",
            "end_time",
            "participants_needed",
            "created_at",
            "updated_at",
            "opportunity_start_date",
            "opportunity_end_date",
            "opportunity_start_time",
            "opportunity_end_time",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]
        # Remove unique_together validator to handle it manually with better error messages
        validators = []

    def validate(self, data):
        try:
            # Get the opportunity instance
            opportunity = data.get("opportunity")

            # Check if opportunity exists
            if not opportunity:
                raise serializers.ValidationError(
                    {
                        "opportunity": {
                            "en": "Opportunity is required.",
                            "ar": "الفرصة مطلوبة.",
                        }
                    }
                )

            # Validate date
            if not data.get("date"):
                raise serializers.ValidationError(
                    {
                        "date": {
                            "en": f"Date is required. Please provide a date between {opportunity.start_date} and {opportunity.end_date}.",
                            "ar": f"التاريخ مطلوب. يرجى تقديم تاريخ بين {opportunity.start_date} و{opportunity.end_date}.",
                        }
                    }
                )

            # Validate date is within opportunity's start_date and end_date
            if data.get("date"):
                if not (opportunity.start_date <= data["date"] <= opportunity.end_date):
                    raise serializers.ValidationError(
                        {
                            "date": {
                                "en": f"Date must be between {opportunity.start_date} and {opportunity.end_date}.",
                                "ar": f"يجب أن يكون التاريخ بين {opportunity.start_date} و{opportunity.end_date}.",
                            }
                        }
                    )

            # Validate start_time and end_time
            start_time = data.get("start_time")
            end_time = data.get("end_time")

            # Check if both start_time and end_time are provided
            if not start_time:
                raise serializers.ValidationError(
                    {
                        "start_time": {
                            "en": f"Start time is required. Please provide a time between {opportunity.start_time} and {opportunity.end_time}.",
                            "ar": f"وقت البدء مطلوب. يرجى تقديم وقت بين {opportunity.start_time} و{opportunity.end_time}.",
                        }
                    }
                )

            if not end_time:
                raise serializers.ValidationError(
                    {
                        "end_time": {
                            "en": f"End time is required. Please provide a time between {opportunity.start_time} and {opportunity.end_time}.",
                            "ar": f"وقت الانتهاء مطلوب. يرجى تقديم وقت بين {opportunity.start_time} و{opportunity.end_time}.",
                        }
                    }
                )

            # Validate time is within opportunity's start_time and end_time
            if start_time and end_time and opportunity.start_time and opportunity.end_time:
                if not (
                    opportunity.start_time <= start_time <= end_time <= opportunity.end_time
                ):
                    raise serializers.ValidationError(
                        {
                            "time": {
                                "en": f"Time slot must be within {opportunity.start_time} and {opportunity.end_time}.",
                                "ar": f"يجب أن تكون الفترة الزمنية بين {opportunity.start_time} و{opportunity.end_time}.",
                            }
                        }
                    )
                if start_time > end_time:
                    raise serializers.ValidationError(
                        {
                            "time": {
                                "en": "Start time must be before end time.",
                                "ar": "يجب أن يكون وقت البدء قبل وقت الانتهاء.",
                            }
                        }
                    )

            # Check for duplicate time slots
            date = data.get("date")
            instance = self.instance

            # Set up duplicate query
            duplicate_query = LearnServeOpportuntiyTimeSlot.objects.filter(
                opportunity=opportunity,
                date=date,
                start_time=start_time,
                end_time=end_time,
                is_deleted=False,
            )

            if instance:
                duplicate_query = duplicate_query.exclude(id=instance.id)

            # Check if time slot with the same date, start_time, and end_time exists
            if duplicate_query.exists():
                raise ValidationError(
                    {
                        "time_slot": {
                            "en": f"A time slot with date '{date}' and time '{start_time} - {end_time}' already exists for this opportunity.",
                            "ar": f"يوجد بالفعل فترة زمنية بتاريخ '{date}' ووقت '{start_time} - {end_time}' لهذه الفرصة.",
                        }
                    }
                )

            # Validate participants_needed
            participants = data.get("participants_needed")
            if participants:
                # Calculate total participants already allocated for this opportunity
                existing_time_slots = LearnServeOpportuntiyTimeSlot.objects.filter(
                    opportunity=opportunity, is_deleted=False
                ).exclude(id=self.instance.id if self.instance else None)
                total_existing_participants = sum(
                    slot.participants_needed for slot in existing_time_slots
                )

                # Total participants including the new/updated one
                total_proposed = total_existing_participants + participants

                # Check if it exceeds the opportunity's limit
                if total_proposed > opportunity.participants_needed:
                    remaining = opportunity.participants_needed - total_existing_participants
                    raise serializers.ValidationError(
                        {
                            "participants_needed": {
                                "en": f"Participants needed cannot exceed the opportunity's total participants_needed. Only {remaining} participants remaining for this opportunity.",
                                "ar": f"لا يمكن أن يتجاوز عدد المشاركين المطلوبين إجمالي المشاركين المطلوبين للفرصة. فقط {remaining} مشاركين متبقين لهذه الفرصة.",
                            }
                        }
                    )

            return data
        except serializers.ValidationError as e:  # noqa
            raise  # Re-raise to be caught by viewset
        except Exception as e:
            raise serializers.ValidationError(
                {
                    "non_field_errors": {
                        "en": str(e),
                        "ar": str(e),
                    }
                }
            )

    def create(self, validated_data):
        try:
            # 1. Check if user is the opportunity creator (will be handled in view)
            return LearnServeOpportuntiyTimeSlot.objects.create(**validated_data)
        except Exception as e:
            raise serializers.ValidationError(
                {
                    "non_field_errors": {
                        "en": str(e),
                        "ar": str(e),
                    }
                }
            )

    def update(self, instance, validated_data):
        try:
            # 1. Check if user is the opportunity creator (will be handled in view)
            for attr, value in validated_data.items():
                setattr(instance, attr, value)
            instance.save()
            return instance
        except Exception as e:
            raise serializers.ValidationError(
                {
                    "non_field_errors": {
                        "en": str(e),
                        "ar": str(e),
                    }
                }
            )


class LearnServeOpportunitySerializer(serializers.ModelSerializer):
    opportunity_images = OpportunityImageSerializer(many=True, read_only=True)
    opportunity_sponsor_images = OpportunitySponsorImageSerializer(many=True, read_only=True)
    interests = InterestSerializer(many=True, read_only=True)

    _interests = serializers.PrimaryKeyRelatedField(
        queryset=MasterChoice.objects.filter(
            choice_type__name="learnserve_opportunity_interest"
        ),
        # source="_interests",
        many=True,
        write_only=True,
        required=False,
    )

    interest_display = serializers.SerializerMethodField()

    interest_names = serializers.ListField(
        child=serializers.DictField(), write_only=True, required=False
    )

    gender = serializers.PrimaryKeyRelatedField(
        queryset=MasterChoice.objects.filter(choice_type__name="opportunity_gender"),
        source="_gender",
        write_only=True,
        required=False,
    )

    gender_display = serializers.SerializerMethodField()

    learning_type = serializers.PrimaryKeyRelatedField(
        queryset=MasterChoice.objects.filter(choice_type__name="learning_type"),
        source="_learning_type",
        write_only=True,
        required=False,
    )
    format = serializers.PrimaryKeyRelatedField(
        queryset=MasterChoice.objects.filter(choice_type__name="learn_serve_format"),
        source="_format",
        write_only=True,
        required=False,
    )
    certificate_type = serializers.PrimaryKeyRelatedField(
        queryset=MasterChoice.objects.filter(choice_type__name="learn_serve_certificate_type"),
        source="_certificate_type",
        write_only=True,
        required=False,
    )
    user_type = serializers.CharField(source="created_by.user_type", read_only=True)
    after_completed_images_count = serializers.SerializerMethodField(read_only=True)

    # Display fields
    learning_type_display = serializers.SerializerMethodField()
    format_display = serializers.SerializerMethodField()
    certificate_type_display = serializers.SerializerMethodField()

    is_registered = serializers.SerializerMethodField(read_only=True)
    is_saved_to_calendar = serializers.SerializerMethodField(read_only=True)

    opportunity_type = serializers.SerializerMethodField()
    registered_volunteers_count = serializers.SerializerMethodField(read_only=True)
    is_attended = serializers.SerializerMethodField(read_only=True)
    created_by = CustomUserSerializer(read_only=True)

    timeslots_display = LearnServeOpportunityTimeSlotSerializer(
        many=True, read_only=True, source="time_slots"
    )
    # Write field for timeslots
    timeslots = serializers.ListField(
        child=serializers.DictField(),
        write_only=True,
        required=False,
        default=[],
    )
    opportunity_id = serializers.IntegerField(write_only=True, required=False, allow_null=True)
    all_registered_user = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = LearnServeOpportunity
        fields = [
            "id",
            "approval_status",
            "opportunity_status",
            "title_en",
            "title_ar",
            "description_en",
            "description_ar",
            "due_date",
            "start_date",
            "end_date",
            "participants_needed",
            "opportunity_nationality",
            "from_age",
            "to_age",
            "start_time",
            "end_time",
            "latitude",
            "longitude",
            "link",
            "is_calendar",
            "primary_language",
            "created_by",
            "user_type",
            "learning_type",
            "learning_type_display",
            "format",
            "format_display",
            "certificate_type",
            "certificate_type_display",
            "interests",
            "interest_names",
            "gender",
            "gender_display",
            "opportunity_images",
            "opportunity_sponsor_images",
            "after_completed_images_count",
            "opportunity_type",
            "is_registered",
            "is_attended",
            "registered_volunteers_count",
            "location_en",
            "location_ar",
            "is_saved_to_calendar",
            "_interests",
            "interest_display",
            "is_kuwaitis",
            "timeslots",
            "timeslots_display",
            "license_image",
            "opportunity_id",
            "all_registered_user",
        ]
        read_only_fields = [
            "id",
            "created_by",
            "user_type",
            "interests",
            "opportunity_type",
            "after_completed_images_count",
            "registered_volunteers_count",
            "location_en",
            "location_ar",
            "opportunity_id",
            "all_registered_user",
        ]

    def get_all_registered_user(self, obj):
        """Return a list of all registered users for this opportunity."""
        return [
            {
                "id": user.user.id,
                "email": user.user.email,
            }
            for user in obj.learn_serve_registrations.all()
        ]

    def get_interest_display(self, obj):
        """Return the serialized interest details in response."""
        if obj._interests.exists():
            return MasterChoiceSerializer(obj._interests.all(), many=True).data
        return None

    def get_is_attended(self, obj):
        request = self.context.get("request")
        if not request or not hasattr(request, "user") or request.user.is_anonymous:
            return False
        return obj.learn_serve_registrations.filter(
            user=request.user, is_attended=True
        ).exists()

    def get_opportunity_type(self, obj):
        return "learn_serve_opportunity"

    def get_learning_type_display(self, obj):
        return MasterChoiceSerializer(obj._learning_type).data if obj._learning_type else None

    def get_format_display(self, obj):
        return MasterChoiceSerializer(obj._format).data if obj._format else None

    def get_certificate_type_display(self, obj):
        return (
            MasterChoiceSerializer(obj._certificate_type).data
            if obj._certificate_type
            else None
        )

    def get_gender_display(self, obj):
        return MasterChoiceSerializer(obj._gender).data if obj._gender else None

    def get_registered_volunteers_count(self, obj):
        """Count the number of registered volunteers for this opportunity."""
        return obj.learn_serve_registrations.all().count()

    def get_after_completed_images_count(self, obj):
        return obj.opportunity_images.filter(is_after_completed=True).count()

    def get_is_registered(self, obj):
        request = self.context.get("request")
        if not request or not hasattr(request, "user") or request.user.is_anonymous:
            return False

        # If the requesting user is the creator, return False as they're not "registered"
        if obj.created_by == request.user:
            return False

        # Check if the current user is registered for this opportunity
        return LearnServeOpportunityRegistration.objects.filter(
            opportunity=obj, user=request.user, is_deleted=False
        ).exists()

    def get_is_saved_to_calendar(self, obj):
        request = self.context.get("request")
        if not request or not hasattr(request, "user") or request.user.is_anonymous:
            return False

        # Check if the current user has saved this opportunity to their calendar
        return MyCalendar.objects.filter(
            user=request.user, learn_serve_opportunity=obj, is_saved=True
        ).exists()

    def validate(self, data):
        try:
            self._validate_titles(data)
            self._validate_dates(data)
            self._validate_organization_ids()

            latitude = data.get("latitude")
            longitude = data.get("longitude")
            if latitude and longitude:
                location_en, location_ar = fetch_location_from_google_api(latitude, longitude)
                data["location_en"] = location_en
                data["location_ar"] = location_ar

            request = self.context["request"]
            user = request.user

            start_date = data.get("start_date") or (
                self.instance.start_date if self.instance else None
            )
            end_date = data.get("end_date") or (
                self.instance.end_date if self.instance else None
            )
            start_time = data.get("start_time") or (
                self.instance.start_time if self.instance else None
            )
            end_time = data.get("end_time") or (
                self.instance.end_time if self.instance else None
            )

            if start_date and end_date and start_time and end_time:
                if user.user_type == "volunteer":
                    exclude_id = self.instance.id if self.instance else None
                    conflict = check_time_conflict_for_user(
                        user,
                        start_date,
                        end_date,
                        start_time,
                        end_time,
                        exclude_opportunity_id=exclude_id,
                    )
                    if conflict:
                        raise serializers.ValidationError(
                            {
                                "non_field_errors": {
                                    "en": f"You cannot create or join this opportunity due to a time conflict with another opportunity: {getattr(conflict, 'title_en', str(conflict))}.",
                                    "ar": f"لا يمكنك إنشاء أو الانضمام إلى هذه الفرصة بسبب تعارض الوقت مع فرصة أخرى: {getattr(conflict, 'title_ar', str(conflict))}.",
                                }
                            }
                        )

            return data
        except ValidationError as e:  # noqa
            raise  # Re-raise to be caught by viewset
        except Exception as e:
            raise ValidationError(
                {
                    "non_field_errors": {
                        "en": str(e),
                        "ar": str(e),
                    }
                }
            )

    def _validate_titles(self, data):
        if not data.get("title_en") and not data.get("title_ar"):
            instance = self.instance
            if instance and not (instance.title_en or instance.title_ar):
                raise serializers.ValidationError(
                    {
                        "title": {
                            "en": "At least one title (English or Arabic) is required.",
                            "ar": "مطلوب عنوان واحد على الأقل (بالإنجليزية أو بالعربية).",
                        }
                    }
                )
            if not instance:
                raise serializers.ValidationError(
                    {
                        "title": {
                            "en": "At least one title (English or Arabic) is required.",
                            "ar": "مطلوب عنوان واحد على الأقل (بالإنجليزية أو بالعربية).",
                        }
                    }
                )

    def _validate_dates(self, data):
        start_date = data.get("start_date")
        end_date = data.get("end_date")
        if start_date and end_date and start_date > end_date:
            raise serializers.ValidationError(
                {
                    "end_date": {
                        "en": "End date must be after start date.",
                        "ar": "يجب أن يكون تاريخ الانتهاء بعد تاريخ البدء.",
                    }
                }
            )

    def _validate_organization_ids(self):
        request = self.context["request"]
        for key in request.FILES:
            if key.startswith("opportunity_sponsor_images_"):
                idx = key.split("_")[-1]
                organization_id = request.POST.get(
                    f"opportunity_sponsor_images_organization_{idx}"
                )
                if organization_id:
                    try:
                        OrganizationProfile.objects.get(id=organization_id)
                    except ObjectDoesNotExist:
                        raise serializers.ValidationError(
                            {
                                f"opportunity_sponsor_images_organization_{idx}": {
                                    "en": f"OrganizationProfile with id {organization_id} does not exist.",
                                    "ar": f"ملف تعريف المنظمة بالمعرف {organization_id} غير موجود.",
                                }
                            }
                        )

    def validate_user_type(self, user):
        if user.user_type == "volunteer":
            try:
                if user.is_banned:
                    raise ValidationError(
                        {
                            "user": {
                                "en": "Your account has been suspended due to repeated non-attendance. Please contact support for assistance.",
                                "ar": "تم تعليق حسابك بسبب التغيب المتكرر. يرجى التواصل مع الدعم للحصول على المساعدة",
                            }
                        }
                    )

                volunteer_profile = user.volunteer_profile
                if not volunteer_profile.is_verified:
                    raise serializers.ValidationError(
                        {
                            "created_by": {
                                "en": "Volunteer must be verified to create opportunities.",
                                "ar": "يجب أن يتم التحقق من المتطوع لإنشاء الفرص.",
                            }
                        }
                    )
            except AttributeError:
                raise serializers.ValidationError(
                    {
                        "created_by": {
                            "en": "User must have a volunteer profile.",
                            "ar": "يجب أن يكون لدى المستخدم ملف تعريف المتطوع.",
                        }
                    }
                )
        elif user.user_type == "organization":
            try:
                org_profile = user.organizer_profile
                if org_profile.organization_status != OrganizationStatusChoices.APPROVED:
                    raise serializers.ValidationError(
                        {
                            "created_by": {
                                "en": "Organization must be approved to create opportunities.",
                                "ar": "يجب أن يتم الموافقة على المنظمة لإنشاء الفرص.",
                            }
                        }
                    )
            except AttributeError:
                raise serializers.ValidationError(
                    {
                        "created_by": {
                            "en": "User must have an organization profile.",
                            "ar": "يجب أن يكون لدى المستخدم ملف تعريف المنظمة.",
                        }
                    }
                )
        else:
            raise serializers.ValidationError(
                {
                    "created_by": {
                        "en": "Invalid user type for creating opportunities.",
                        "ar": "نوع المستخدم غير صالح لإنشاء الفرص.",
                    }
                }
            )
        return True

    def create(self, validated_data):
        try:
            _interests = validated_data.pop("_interests", None)
            # Pop interest_names from validated_data
            interest_names = validated_data.pop("interest_names", [])
            timeslots = validated_data.pop("timeslots", [])

            learning_type = validated_data.get("_learning_type", None)

            if learning_type and learning_type.value_en.lower() == "consultation":
                # Fetch timeslots from request.POST manually
                request = self.context["request"]
                manual_timeslots = []
                i = 0
                while True:
                    date_key = f"timeslots[{i}][date]"
                    start_time_key = f"timeslots[{i}][start_time]"
                    end_time_key = f"timeslots[{i}][end_time]"
                    participants_needed_key = f"timeslots[{i}][participants_needed]"

                    if date_key not in request.POST:
                        break  # No more timeslot entries

                    timeslot_data = {
                        "date": request.POST.get(date_key, "").strip(),
                        "start_time": request.POST.get(start_time_key, "").strip(),
                        "end_time": request.POST.get(end_time_key, "").strip(),
                        "participants_needed": request.POST.get(
                            participants_needed_key, ""
                        ).strip(),
                    }
                    manual_timeslots.append(timeslot_data)
                    i += 1

                # Use manual_timeslots if available, otherwise fall back to validated_data
                timeslots = manual_timeslots or timeslots

            # Fetch interest_names from request.POST manually
            request = self.context["request"]
            manual_interest_names = []
            i = 0
            while True:
                name_en_key = f"interest_names[{i}][name_en]"
                name_ar_key = f"interest_names[{i}][name_ar]"
                interest_type_key = f"interest_names[{i}][interest_type]"

                if name_en_key not in request.POST and name_ar_key not in request.POST:
                    break  # No more interest_names entries

                interest_data = {
                    "name_en": request.POST.get(name_en_key, "").strip(),
                    "name_ar": request.POST.get(name_ar_key, "").strip(),
                    "interest_type": request.POST.get(interest_type_key, "").strip().lower(),
                }
                manual_interest_names.append(interest_data)
                i += 1

            # Use manual_interest_names if available, otherwise fall back to validated_data
            interest_names = manual_interest_names or interest_names

            validated_data = translate_opportunity_data(validated_data)
            user = self.context["request"].user

            self.validate_user_type(user)
            validated_data["created_by"] = user

            opportunity_id = validated_data.pop("opportunity_id", None)

            if opportunity_id:
                opportunity_license = LearnServeOpportunity.objects.get(
                    id=opportunity_id
                ).license_image
                if opportunity_license:
                    validated_data.pop("license_image", None)
                    validated_data["license_image"] = opportunity_license

            opportunity = LearnServeOpportunity.objects.create(**validated_data)

            # Create timeslots
            if (
                timeslots
                and learning_type
                and learning_type.value_en.lower() == "consultation"
            ):
                for slot_data in timeslots:
                    # Convert participants_needed to integer (if provided)
                    participants_needed = slot_data.get("participants_needed", 0)

                    # Use get_or_create to avoid duplicates
                    timeslot, created = LearnServeOpportuntiyTimeSlot.objects.get_or_create(
                        opportunity=opportunity,
                        date=slot_data.get("date"),
                        start_time=slot_data.get("start_time"),
                        end_time=slot_data.get("end_time"),
                        defaults={
                            "participants_needed": participants_needed,
                        },
                    )
                    if not created:
                        # Update participants_needed if the timeslot already exists
                        timeslot.participants_needed = participants_needed
                        timeslot.save()

            if user.user_type == "volunteer":
                user.volunteer_profile.opportunities_organized += 0
                user.volunteer_profile.save()

                # Use opportunity.start_date to scope monthly statistics when possible
                event_date = getattr(opportunity, "start_date", None) or timezone.now().date()
                stats, created = VolunteerStatistics.objects.get_or_create(
                    user=user,
                    year=event_date.year,
                    month=event_date.month,
                    defaults={"opportunities_organized": 0},
                )

                if not created:
                    stats.opportunities_organized += 0
                    stats.save()

            if user.user_type == "organization":
                organization_hours = (  # noqa
                    opportunity.end_date - opportunity.start_date
                ).total_seconds() / 3600

                # Use opportunity.start_date to scope monthly statistics when possible
                event_date = getattr(opportunity, "start_date", None) or timezone.now().date()
                stats, created = OrganizationStatistics.objects.get_or_create(
                    user=user,
                    year=event_date.year,
                    month=event_date.month,
                    defaults={
                        "organization_hours": 0,
                        "learn_opportunity_organized": 0,
                    },
                )

                if not created:
                    stats.learn_opportunity_organized += 0
                    stats.save()

            user_approval = UserTypeApproval.objects.filter(
                user_type=opportunity.created_by.user_type
            ).first()
            if user_approval and not user_approval.requires_approval:
                opportunity.approval_status = OrganizationStatusChoices.APPROVED
                opportunity.save()
            elif user_approval and user_approval.requires_approval:
                try:
                    deep_link = (
                        f"{settings.BACKEND_HOST}/admin/opportunity/learnserveopportunity/"
                    )
                    send_admin_notification_email(
                        template_name="admin_notification_new_opportunity",
                        context_data={
                            "opportunity_name": opportunity.title_en or opportunity.title_ar
                        },
                        deep_link=deep_link,
                    )
                except Exception as e:
                    print(f"Error sending notification: {e}")

            if _interests is not None:
                opportunity._interests.set(_interests)

            if interest_names:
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
                        if interest.interest_type != interest_type:
                            interest.interest_type = interest_type
                            interest.save()
                        interests.append(interest)
                opportunity.interests.set(interests)

            request = self.context["request"]
            # Handle opportunity images
            # Check for both old and new style keys for backward compatibility
            for key in request.FILES:
                if key.startswith("new_opportunity_images_"):
                    # New style - used in the update method
                    OpportunityImage.objects.create(
                        learn_serve_opportunity=opportunity,
                        image=request.FILES[key],
                        is_after_completed=False,
                    )
                elif key.startswith("opportunity_images_"):
                    # Old style - keep for backward compatibility
                    idx = key.split("_")[-1]
                    is_after_completed = (
                        request.POST.get(
                            f"opportunity_images_is_after_completed_{idx}", "false"
                        ).lower()
                        == "true"
                    )
                    OpportunityImage.objects.create(
                        learn_serve_opportunity=opportunity,
                        image=request.FILES[key],
                        is_after_completed=is_after_completed,
                    )

            existing_image_ids = request.POST.getlist("existing_image_ids", [])

            if existing_image_ids:
                new_images = OpportunityImage.objects.filter(
                    id__in=existing_image_ids,
                )
                for image in new_images:
                    OpportunityImage.objects.create(
                        learn_serve_opportunity=opportunity,
                        image=image.image,
                        is_after_completed=False,
                    )

            i = 1
            while True:
                organization_key = f"opportunity_sponsor_images_organization_{i}"
                position_key = f"opportunity_sponsor_images_position_{i}"
                organization_id = request.POST.get(organization_key)
                position = request.POST.get(position_key)
                if not organization_id and not position:
                    break
                sponsor_image_data = {
                    "learn_serve_opportunity": opportunity,
                    "image": None,
                    "organization": (
                        OrganizationProfile.objects.get(id=organization_id)
                        if organization_id
                        else None
                    ),
                    "position": int(position) if position else None,
                }
                if sponsor_image_data["organization"] or sponsor_image_data["position"]:
                    OpportunitySponsorImage.objects.create(**sponsor_image_data)

                    # Update sponsor statistics for the organization
                    if sponsor_image_data["organization"]:
                        org_user = sponsor_image_data["organization"].user
                        event_date = (
                            getattr(opportunity, "start_date", None) or timezone.now().date()
                        )
                        stats, created = OrganizationStatistics.objects.get_or_create(
                            user=org_user,
                            year=event_date.year,
                            month=event_date.month,
                            defaults={"sponsored": 0},
                        )

                        if not created:
                            stats.sponsored += 0
                            stats.save()

                i += 1

            return opportunity

        except ValidationError as e:  # noqa
            raise  # Re-raise to be caught by viewset
        except Exception as e:
            raise serializers.ValidationError(
                {
                    "non_field_errors": {
                        "en": str(e),
                        "ar": str(e),
                    }
                }
            )

    def update(self, instance, validated_data):
        try:
            _interests = validated_data.pop("_interests", None)
            request = self.context["request"]
            if instance.created_by != request.user:
                raise serializers.ValidationError(
                    {
                        "error": {
                            "en": "Only the creator of this opportunity can update it.",
                            "ar": "فقط منشئ هذه الفرصة يمكنه تحديثها.",
                        }
                    }
                )

            # Check if format is changing from online to in person and clear the link
            new_format = validated_data.get("_format", None)
            if new_format and instance._format:
                old_format_value = (
                    instance._format.value_en.lower() if instance._format.value_en else ""
                )
                new_format_value = new_format.value_en.lower() if new_format.value_en else ""

                # If changing from online to in person, clear the link field
                if old_format_value == "online" and new_format_value == "in person":
                    validated_data["link"] = None

            new_learning_type = validated_data.get("_learning_type", None)

            if (
                instance._learning_type
                and instance._learning_type.value_en.lower() == "consultation"
                and new_learning_type
                and new_learning_type.value_en.lower() != "consultation"
            ):
                # If changing to Fixed Date Entry, delete all existing timeslots
                instance.time_slots.all().delete()

            if new_learning_type and new_learning_type.value_en.lower() == "consultation":
                # Fetch timeslots from validated_data (new or existing timeslots)
                timeslots = validated_data.pop(
                    "timeslots", []
                )  # Expecting timeslots[{i}][id], etc.

                # Fetch timeslots from request.POST manually as a fallback
                request = self.context["request"]
                manual_timeslots = []
                i = 0
                while True:
                    id_key = f"timeslots[{i}][id]"
                    date_key = f"timeslots[{i}][date]"
                    start_time_key = f"timeslots[{i}][start_time]"
                    end_time_key = f"timeslots[{i}][end_time]"
                    participants_needed_key = f"timeslots[{i}][participants_needed]"

                    if date_key not in request.POST:
                        break  # No more timeslot entries

                    timeslot_data = {
                        "id": request.POST.get(id_key, "").strip() or None,
                        "date": request.POST.get(date_key, "").strip(),
                        "start_time": request.POST.get(start_time_key, "").strip(),
                        "end_time": request.POST.get(end_time_key, "").strip(),
                        "participants_needed": request.POST.get(
                            participants_needed_key, ""
                        ).strip(),
                    }
                    manual_timeslots.append(timeslot_data)
                    i += 1

                # Use manual_timeslots if available, otherwise fall back to validated_data
                timeslots = manual_timeslots or timeslots

                # Track existing timeslot IDs to detect deletions
                existing_timeslot_ids = set(instance.time_slots.values_list("id", flat=True))
                submitted_timeslot_ids = {
                    int(slot["id"])
                    for slot in timeslots
                    if slot.get("id") and slot["id"].isdigit()
                }

                # Delete timeslots that are no longer included
                timeslots_to_delete = existing_timeslot_ids - submitted_timeslot_ids
                if timeslots_to_delete:
                    instance.time_slots.filter(id__in=timeslots_to_delete).delete()

                # Process timeslots (create or update)
                if timeslots:
                    for slot_data in timeslots:
                        participants_needed = (
                            int(slot_data.get("participants_needed", 0))
                            if slot_data.get("participants_needed", "").strip().isdigit()
                            else 0
                        )

                        if slot_data.get("id") and slot_data["id"].strip().isdigit():
                            # Update existing timeslot
                            try:
                                timeslot = instance.time_slots.get(id=int(slot_data["id"]))
                                timeslot.date = slot_data.get("date")
                                timeslot.start_time = slot_data.get("start_time")
                                timeslot.end_time = slot_data.get("end_time")
                                timeslot.participants_needed = participants_needed
                                timeslot.save()
                            except LearnServeOpportuntiyTimeSlot.DoesNotExist:
                                # If the ID doesn't exist, treat it as a new timeslot
                                LearnServeOpportuntiyTimeSlot.objects.create(
                                    opportunity=instance,
                                    date=slot_data.get("date"),
                                    start_time=slot_data.get("start_time"),
                                    end_time=slot_data.get("end_time"),
                                    participants_needed=participants_needed,
                                )
                        else:
                            # Create new timeslot
                            LearnServeOpportuntiyTimeSlot.objects.get_or_create(
                                opportunity=instance,
                                date=slot_data.get("date"),
                                start_time=slot_data.get("start_time"),
                                end_time=slot_data.get("end_time"),
                                defaults={
                                    "participants_needed": participants_needed,
                                },
                            )

            # Pop interest_names from validated_data
            interest_names = validated_data.pop("interest_names", None)

            # Fetch interest_names from request.POST manually
            manual_interest_names = []
            i = 0
            while True:
                name_en_key = f"interest_names[{i}][name_en]"
                name_ar_key = f"interest_names[{i}][name_ar]"
                interest_type_key = f"interest_names[{i}][interest_type]"

                if name_en_key not in request.POST and name_ar_key not in request.POST:
                    break  # No more interest_names entries

                interest_data = {
                    "name_en": request.POST.get(name_en_key, "").strip(),
                    "name_ar": request.POST.get(name_ar_key, "").strip(),
                    "interest_type": request.POST.get(interest_type_key, "").strip().lower(),
                }
                manual_interest_names.append(interest_data)
                i += 1

            # Use manual_interest_names if available, otherwise fall back to validated_data
            interest_names = manual_interest_names or interest_names

            retranslate = request.query_params.get("retranslate", "false").lower() == "true"

            if retranslate:
                validated_data = translate_opportunity_data(
                    validated_data, source_lang=instance.primary_language
                )

            # Handle license_image_removed flag
            license_image_removed = request.POST.get("license_image_removed") == "true"
            if license_image_removed:
                # Explicitly set license_image to None when the flag is true
                instance.license_image = None
                # Remove from validated_data if it exists to prevent overwriting with None
                if "license_image" in validated_data:
                    del validated_data["license_image"]

            # Update instance fields
            for attr, value in validated_data.items():
                setattr(instance, attr, value)
            instance.save()

            if _interests is not None:
                instance._interests.set(_interests)

            # Update interests if provided, clear if not provided
            if interest_names is None or not interest_names:
                instance.interests.clear()
            else:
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
                        if interest.interest_type != interest_type:
                            interest.interest_type = interest_type
                            interest.save()
                        interests.append(interest)
                instance.interests.set(interests)

            # Handle opportunity images update based on status
            if instance.opportunity_status != "completed":
                # Get existing image IDs that should be kept
                existing_image_ids = request.POST.getlist("existing_image_ids", [])

                # Delete images that are not in the existing_image_ids list
                instance.opportunity_images.exclude(id__in=existing_image_ids).delete()

                # Add new images
                for key in request.FILES:
                    if key.startswith("new_opportunity_images_"):
                        OpportunityImage.objects.create(
                            learn_serve_opportunity=instance,
                            image=request.FILES[key],
                            is_after_completed=False,
                        )
            else:
                # For completed opportunities, handle differently
                # Get count of existing after-completed images
                current_after_completed_count = instance.opportunity_images.filter(
                    is_after_completed=True
                ).count()

                # Count new images being added
                new_after_completed_count = sum(
                    1 for key in request.FILES if key.startswith("new_opportunity_images_")
                )

                # Check if adding new images would exceed the limit
                if current_after_completed_count + new_after_completed_count > 10:
                    raise serializers.ValidationError(
                        {
                            "non_field_errors": {
                                "en": "Cannot have more than 10 images marked as after completion when opportunity is completed.",
                                "ar": "لا يمكن أن يكون هناك أكثر من 10 صور تم وضع علامة عليها بعد الانتهاء عندما تكون الفرصة مكتملة.",
                            }
                        }
                    )

                # For completed opportunities, keep existing images and add new ones
                for key in request.FILES:
                    if key.startswith("new_opportunity_images_"):
                        OpportunityImage.objects.create(
                            learn_serve_opportunity=instance,
                            image=request.FILES[key],
                            is_after_completed=True,
                        )

            # Handle sponsor images and update organization statistics
            if any(
                key.startswith("opportunity_sponsor_images_organization_")
                for key in request.POST
            ):
                # Extract sponsor-related keys from request.POST
                sponsor_keys = [
                    key
                    for key in request.POST
                    if key.startswith("opportunity_sponsor_images_organization_")
                ]

                # Collect new sponsor data from the form
                new_sponsor_data = []
                for key in sponsor_keys:
                    idx = key.split("_")[-1]
                    organization_id = request.POST.get(
                        f"opportunity_sponsor_images_organization_{idx}"
                    )
                    position = request.POST.get(f"opportunity_sponsor_images_position_{idx}")

                    if organization_id:  # Ensure organization_id is provided
                        new_sponsor_data.append(
                            {
                                "organization_id": int(organization_id),
                                "position": int(position) if position else None,
                            }
                        )

                # Get existing organization IDs from the opportunity's sponsor images
                existing_organization_ids = set(
                    instance.opportunity_sponsor_images.values_list(
                        "organization_id", flat=True
                    )
                )

                # Get new organization IDs from form data
                new_organization_ids = {data["organization_id"] for data in new_sponsor_data}

                # Identify added and removed organization IDs
                added_organization_ids = new_organization_ids - existing_organization_ids
                removed_organization_ids = existing_organization_ids - new_organization_ids

                # Update OrganizationStatistics for removed organizations (month-aware)
                event_date = getattr(instance, "start_date", None) or timezone.now().date()
                for org_id in removed_organization_ids:
                    try:
                        org_user = OrganizationProfile.objects.get(id=org_id).user
                        stats, created = OrganizationStatistics.objects.get_or_create(
                            user=org_user,
                            year=event_date.year,
                            month=event_date.month,
                            defaults={"sponsored": 0},
                        )
                        if (
                            not created and stats.sponsored > 0
                        ):  # Ensure sponsored doesn't go negative
                            stats.sponsored -= 1
                            stats.save()
                    except OrganizationProfile.DoesNotExist:
                        continue  # Skip if organization doesn't exist

                # Update OrganizationStatistics for added organizations (month-aware)
                for org_id in added_organization_ids:
                    try:
                        org_user = OrganizationProfile.objects.get(id=org_id).user
                        stats, created = OrganizationStatistics.objects.get_or_create(
                            user=org_user,
                            year=event_date.year,
                            month=event_date.month,
                            defaults={"sponsored": 0},
                        )
                        if not created:
                            stats.sponsored += 0
                            stats.save()
                    except OrganizationProfile.DoesNotExist:
                        continue  # Skip if organization doesn't exist

                # Update OpportunitySponsorImage records
                # Instead of deleting all, update existing and create new ones
                existing_sponsor_images = {
                    img.organization_id: img
                    for img in instance.opportunity_sponsor_images.all()
                }

                for data in new_sponsor_data:
                    org_id = data["organization_id"]
                    if org_id in existing_sponsor_images:
                        # Update existing sponsor image
                        sponsor_image = existing_sponsor_images[org_id]
                        sponsor_image.position = data["position"]
                        sponsor_image.save()
                    else:
                        # Create new sponsor image
                        OpportunitySponsorImage.objects.create(
                            learn_serve_opportunity=instance,
                            organization=OrganizationProfile.objects.get(id=org_id),
                            position=data["position"],
                            image=None,
                        )

                # Delete sponsor images for removed organizations
                instance.opportunity_sponsor_images.filter(
                    organization_id__in=removed_organization_ids
                ).delete()

                instance.refresh_from_db()

            return instance

        except ValidationError as e:  # noqa
            raise  # Re-raise to be caught by viewset
        except Exception as e:
            raise serializers.ValidationError(
                {
                    "non_field_errors": {
                        "en": str(e),
                        "ar": str(e),
                    }
                }
            )

    def to_representation(self, instance):
        representation = super().to_representation(instance)
        request = self.context.get("request")
        # Add opportunity_type and is_creator fields
        representation["opportunity_type"] = "learn_serve_opportunity"
        if request and request.user.is_authenticated:
            representation["is_creator"] = instance.created_by == request.user
        else:
            representation["is_creator"] = False
        return representation


class VolunteerOpportunityRoleSerializer(serializers.ModelSerializer):
    # Explicitly define opportunity as a PrimaryKeyRelatedField
    opportunity = serializers.PrimaryKeyRelatedField(
        queryset=VolunteerOpportunity.objects.filter(is_deleted=False), required=True
    )
    role_name_en = serializers.CharField(max_length=100, required=False, allow_blank=True)
    role_name_ar = serializers.CharField(max_length=100, required=False, allow_blank=True)

    total_participants_needed = serializers.SerializerMethodField()
    assigned_users = serializers.SerializerMethodField()
    remaining_slots = serializers.SerializerMethodField()
    opportunity_remaining_slots = serializers.SerializerMethodField()

    class Meta:
        model = VolunteerOpportunityRole
        fields = [
            "id",
            "opportunity",
            "role_name_en",
            "role_name_ar",
            "instructions_en",
            "instructions_ar",
            "participants_needed",
            "total_participants_needed",
            "assigned_users",
            "remaining_slots",
            "opportunity_remaining_slots",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "created_at",
            "updated_at",
            "total_participants_needed",
            "assigned_users",
            "remaining_slots",
            "opportunity_remaining_slots",
        ]
        # Remove unique_together validator to handle it manually with better error messages
        validators = []

    def get_total_participants_needed(self, obj):
        return obj.participants_needed

    def get_assigned_users(self, obj):
        return VolunteerOpportunityAssignment.objects.filter(
            role=obj,
            is_deleted=False,
            registration__is_deleted=False,
            registration__opportunity__is_deleted=False,
        ).count()

    def get_remaining_slots(self, obj):
        total_needed = self.get_total_participants_needed(obj)
        assigned = self.get_assigned_users(obj)
        return max(0, total_needed - assigned)

    def get_opportunity_remaining_slots(self, obj):
        opportunity = obj.opportunity
        if not opportunity or opportunity.is_deleted:
            return 0
        total_opportunity_needed = opportunity.participants_needed
        all_roles = VolunteerOpportunityRole.objects.filter(
            opportunity=opportunity, is_deleted=False
        )
        total_role_needs = sum(role.participants_needed for role in all_roles)
        return max(0, total_opportunity_needed - total_role_needs)

    def to_internal_value(self, data):
        data = data.copy()
        # No need to manually fetch opportunity here; PrimaryKeyRelatedField handles it
        role_name_en = data.get("role_name_en", "")
        role_name_ar = data.get("role_name_ar", "")
        if role_name_en and not role_name_ar:
            data["role_name_ar"] = (
                translate_opportunity_data(
                    {"title_en": role_name_en, "primary_language": "en"}
                )["title_ar"]
                or role_name_en
            )
        elif role_name_ar and not role_name_en:
            data["role_name_en"] = (
                translate_opportunity_data(
                    {"title_ar": role_name_ar, "primary_language": "ar"}
                )["title_en"]
                or role_name_ar
            )
        # Removed default name assignment; validation will enforce requirement on create

        instructions_en = data.get("instructions_en", "")
        instructions_ar = data.get("instructions_ar", "")
        if instructions_en and not instructions_ar:
            data["instructions_ar"] = (
                translate_opportunity_data(
                    {"description_en": instructions_en, "primary_language": "en"}
                )["description_ar"]
                or instructions_en
            )
        elif instructions_ar and not instructions_en:
            data["instructions_en"] = (
                translate_opportunity_data(
                    {"description_ar": instructions_ar, "primary_language": "ar"}
                )["description_en"]
                or instructions_ar
            )
        return super().to_internal_value(data)

    def validate(self, data):
        request = self.context.get("request")
        user = request.user if request else None
        opportunity = data.get(
            "opportunity", self.instance.opportunity if self.instance else None
        )

        if user and opportunity and opportunity.created_by != user and not user.is_staff:
            raise ValidationError(
                {
                    "opportunity": {
                        "en": "You can only create or update roles for opportunities you created.",
                        "ar": "يمكنك فقط إنشاء أو تحديث الأدوار للفرص التي أنشأتها.",
                    }
                }
            )

        # Ensure at least one role name is provided on create
        if not self.instance:  # Create case
            role_name_en_input = data.get("role_name_en", "")
            role_name_ar_input = data.get("role_name_ar", "")
            if not role_name_en_input and not role_name_ar_input:
                raise ValidationError(
                    {
                        "role_name": {
                            "en": "At least one role name (English or Arabic) is required.",
                            "ar": "مطلوب اسم دور واحد على الأقل (بالإنجليزية أو بالعربية).",
                        }
                    }
                )

        if "participants_needed" in data:
            if data["participants_needed"] < 0:
                raise ValidationError(
                    {
                        "participants_needed": {
                            "en": "Participants needed cannot be negative.",
                            "ar": "لا يمكن أن يكون عدد المشاركين المطلوبين سالبًا.",
                        }
                    }
                )

            # Validate total participants_needed against opportunity's limit
            new_participants_needed = data["participants_needed"]
            all_roles = VolunteerOpportunityRole.objects.filter(
                opportunity=opportunity, is_deleted=False
            )
            total_existing_needed = sum(role.participants_needed for role in all_roles)

            if self.instance:  # Update case
                current_role_needed = self.instance.participants_needed
                total_excluding_current = total_existing_needed - current_role_needed
                total_proposed_needed = total_excluding_current + new_participants_needed
                remaining = max(0, opportunity.participants_needed - total_excluding_current)
                if new_participants_needed > remaining:
                    raise ValidationError(
                        {
                            "participants_needed": {
                                "en": f"Cannot assign {new_participants_needed} participants. Only {remaining} participants remain available for this opportunity.",
                                "ar": f"لا يمكن تخصيص {new_participants_needed} مشاركين. فقط {remaining} مشاركين متاحين لهذه الفرصة.",
                            }
                        }
                    )
            else:  # Create case
                total_proposed_needed = total_existing_needed + new_participants_needed
                remaining = max(0, opportunity.participants_needed - total_existing_needed)
                if total_proposed_needed > opportunity.participants_needed:
                    raise ValidationError(
                        {
                            "participants_needed": {
                                "en": f"Cannot assign {new_participants_needed} participants. Only {remaining} participants remain available for this opportunity.",
                                "ar": f"لا يمكن تخصيص {new_participants_needed} مشاركين. فقط {remaining} مشاركين متاحين لهذه الفرصة.",
                            }
                        }
                    )

        # Check for duplicate role names with clear error messages
        instance = self.instance
        role_name_en = data.get("role_name_en")
        role_name_ar = data.get("role_name_ar")

        # Set up duplicate query
        duplicate_query = VolunteerOpportunityRole.objects.filter(
            opportunity=opportunity, is_deleted=False
        )

        if instance:
            duplicate_query = duplicate_query.exclude(id=instance.id)

        # Check if role with same English name exists
        if role_name_en and duplicate_query.filter(role_name_en=role_name_en).exists():
            raise ValidationError(
                {
                    "role_name_en": {
                        "en": f"A role with the name '{role_name_en}' already exists for this opportunity.",
                        "ar": f"يوجد بالفعل دور باسم '{role_name_en}' لهذه الفرصة.",
                    }
                }
            )

        # Check if role with same Arabic name exists
        if role_name_ar and duplicate_query.filter(role_name_ar=role_name_ar).exists():
            raise ValidationError(
                {
                    "role_name_ar": {
                        "en": f"A role with the name '{role_name_ar}' already exists for this opportunity.",
                        "ar": f"يوجد بالفعل دور باسم '{role_name_ar}' لهذه الفرصة.",
                    }
                }
            )

        return data

    def create(self, validated_data):
        return VolunteerOpportunityRole.objects.create(**validated_data)

    def update(self, instance, validated_data):
        retranslate = (
            self.context["request"].query_params.get("retranslate", "false").lower() == "true"
        )

        # Only update fields provided in validated_data
        if "role_name_en" in validated_data or "role_name_ar" in validated_data:
            role_name_en = validated_data.get("role_name_en", instance.role_name_en)
            role_name_ar = validated_data.get("role_name_ar", instance.role_name_ar)
            if retranslate:
                if "role_name_en" in validated_data and "role_name_ar" not in validated_data:
                    validated_data["role_name_ar"] = (
                        translate_opportunity_data(
                            {"title_en": role_name_en, "primary_language": "en"}
                        )["title_ar"]
                        or role_name_en
                    )
                elif "role_name_ar" in validated_data and "role_name_en" not in validated_data:
                    validated_data["role_name_en"] = (
                        translate_opportunity_data(
                            {"title_ar": role_name_ar, "primary_language": "ar"}
                        )["title_en"]
                        or role_name_ar
                    )

        if "instructions_en" in validated_data or "instructions_ar" in validated_data:
            if retranslate:
                if (
                    "instructions_en" in validated_data
                    and "instructions_ar" not in validated_data
                ):
                    validated_data["instructions_ar"] = (
                        translate_opportunity_data(
                            {
                                "description_en": validated_data["instructions_en"],
                                "primary_language": "en",
                            }
                        )["description_ar"]
                        or validated_data["instructions_en"]
                    )
                elif (
                    "instructions_ar" in validated_data
                    and "instructions_en" not in validated_data
                ):
                    validated_data["instructions_en"] = (
                        translate_opportunity_data(
                            {
                                "description_ar": validated_data["instructions_ar"],
                                "primary_language": "ar",
                            }
                        )["description_en"]
                        or validated_data["instructions_ar"]
                    )

        # Update only the fields present in validated_data
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        return instance


class VolunteerOpportunityRegistrationSerializer(serializers.ModelSerializer):
    user_email = serializers.EmailField(source="user.email", read_only=True)
    # user_contact_number = serializers.CharField(
    #     source="user.phone_number", read_only=True, allow_null=True
    # )
    # country_code = serializers.CharField(source="user.country_code", read_only=True)
    team = serializers.SerializerMethodField()
    role = serializers.SerializerMethodField()
    full_name = serializers.SerializerMethodField()
    user_contact_number = serializers.SerializerMethodField()
    user = CustomUserSerializer(read_only=True)
    qr_code_url = serializers.SerializerMethodField(read_only=True)
    volunteer_uuid = serializers.SerializerMethodField(read_only=True)
    is_attended = serializers.SerializerMethodField(read_only=True)
    date_wise_attended = serializers.SerializerMethodField(read_only=True)
    phone_number = serializers.IntegerField(source="user.phone_number", read_only=True)

    class Meta:
        model = VolunteerOpportunityRegistration
        fields = [
            "id",
            "opportunity",
            "user",
            "registration_date",
            "status",
            "full_name",
            "user_email",
            "team",
            "role",
            "user_contact_number",
            "qr_code_url",
            "volunteer_uuid",
            "is_attended",
            "date_wise_attended",
            "created_at",
            "phone_number",
        ]
        read_only_fields = [
            "id",
            "user",
            "registration_date",
            "status",
            "full_name",
            "user_email",
            "user_contact_number",
            "team",
            "role",
            "qr_code_url",
            "volunteer_uuid",
            "created_at",
            "phone_number",
        ]

    def get_date_wise_attended(self, obj):
        # Get the dates on which the user attended this opportunity
        attended_dates = VolunteerOpportunityAttendance.objects.filter(
            registration=obj, is_attended=True
        ).values_list("attended_date", flat=True)
        return list(attended_dates)

    def get_is_attended(self, obj):
        # Check if the user has attended today for this opportunity
        return VolunteerOpportunityAttendance.objects.filter(
            registration=obj, attended_date=date.today(), is_attended=True
        ).exists()

    def get_user_contact_number(self, obj):
        if not obj.user.country_code:
            return obj.user.phone_number
        return f"{obj.user.country_code}{obj.user.phone_number}"

    def get_full_name(self, obj):
        return obj.user.get_full_name() if obj.user else None

    def get_team(self, obj):
        assignment = getattr(obj, "assignments", None)
        if assignment and assignment.team:
            return {
                "id": assignment.team.id,
                "name_en": assignment.team.team_name_en,
                "name_ar": assignment.team.team_name_ar,
            }
        return None

    def get_role(self, obj):
        assignment = getattr(obj, "assignments", None)
        if assignment and assignment.role:
            return {
                "id": assignment.role.id,
                "name_en": assignment.role.role_name_en,
                "name_ar": assignment.role.role_name_ar,
            }
        return None

    def get_qr_code_url(self, obj):
        try:
            if hasattr(obj.user, "volunteer_profile") and obj.user.volunteer_profile.qr_code:
                return obj.user.volunteer_profile.qr_code.url
            return None
        except Exception:
            return None

    def get_volunteer_uuid(self, obj):
        try:
            if hasattr(obj.user, "volunteer_profile"):
                return str(obj.user.volunteer_profile.uuid)
            return None
        except Exception:
            return None

    @classmethod
    def generate_excel(cls, queryset, opportunity_id, mark_attendance=False, attendance_date=None):
        
        headers = [
            "Volunteer Name",
            "Email",
            "Contact Number",
            "Team",
            "Role",
            "Civil ID",
            "Emergency Contact Name",
            "Emergency Contact Phone",
            "Emergency Contact Civil ID",
            "Relationship",
        ]
        if mark_attendance:
            headers.append("Attendance Status")

        column_widths = {
            "A": 20, "B": 30, "C": 30, "D": 25, "E": 25,
            "F": 15, "G": 25, "H": 25, "I": 25, "J": 20,
        }
        if mark_attendance:
            column_widths["K"] = 20

        filename = f"List of Registered Volunteers - {attendance_date}.xlsx"
        
        return generate_excel_download_url(
            queryset=queryset,
            serializer_instance=cls(),
            opportunity_id=opportunity_id,
            headers=headers,
            column_widths=column_widths,
            filename=filename,
            storage_folder="volunteer_opportunity_sheets",
            export_row_kwargs={
                "mark_attendance": mark_attendance,
                "attendance_date": attendance_date,
            }
        )

    def get_export_row(self, obj, mark_attendance=False, attendance_date=None):
        user = obj.user
        assignment = getattr(obj, "assignments", None)
        team_name = (
            assignment.team.team_name_en if assignment and assignment.team else "Not Assigned"
        )
        role_name = (
            assignment.role.role_name_en if assignment and assignment.role else "Not Assigned"
        )

        row = [
            user.get_full_name() or user.username,
            user.email,
            (user.country_code or "") + " " + (user.phone_number or ""),
            team_name,
            role_name,
        ] + get_volunteer_emergency_contact_row(user, obj)

        if mark_attendance:
            attendance_qs = VolunteerOpportunityAttendance.objects.filter(
                registration=obj,
                is_deleted=False,
            )
            is_attended = attendance_qs.filter(
                attended_date=attendance_date,
                is_attended=True,
            ).exists()
            row.append("Attended" if is_attended else "Not Attended")
        return row

    def to_representation(self, instance):
        representation = super().to_representation(instance)
        request = self.context.get("request")
        user = instance.user
        if user.is_social_login:
            if user.profile_pic:
                representation["user"]["profile_pic"] = (
                    request.build_absolute_uri(user.profile_pic.url)
                    if request
                    else user.profile_pic.url
                )
            elif user.social_profile_pic_url:
                representation["user"]["profile_pic"] = user.social_profile_pic_url
            else:
                representation["user"]["profile_pic"] = None
        else:
            if user.profile_pic:
                representation["user"]["profile_pic"] = (
                    request.build_absolute_uri(user.profile_pic.url)
                    if request
                    else user.profile_pic.url
                )
            else:
                representation["user"]["profile_pic"] = None
        return representation

    def validate(self, data):
        try:
            request = self.context.get("request")
            user = request.user
            opportunity = data.get("opportunity")

            if request.method == "POST":
                if user.is_banned:
                    raise ValidationError(
                        {
                            "user": {
                                "en": "Your account has been suspended due to repeated non-attendance. Please contact support for assistance.",
                                "ar": "تم تعليق حسابك بسبب التغيب المتكرر. يرجى التواصل مع الدعم للحصول على المساعدة",
                            }
                        }
                    )

                # 1. Check if user is a volunteer
                if user.user_type != "volunteer":
                    raise ValidationError(
                        {
                            "user_type": {
                                "en": "Only volunteers can register.",
                                "ar": "يمكن للمتطوعين فقط التسجيل.",
                            }
                        }
                    )

                if user.volunteer_profile.is_verified == False:  # noqa
                    raise ValidationError(
                        {
                            "user_type": {
                                "en": "Your volunteer profile is not verified.",
                                "ar": "لم يتم التحقق من ملفك الشخصي كمتطوع.",
                            }
                        }
                    )

                # 2. Check if user is the opportunity creator
                if opportunity.created_by == user:
                    raise ValidationError(
                        {
                            "opportunity": {
                                "en": "Opportunity creators cannot register for their own opportunities.",
                                "ar": "لا يمكن لمنشئي الفرص التسجيل في الفرص الخاصة بهم.",
                            }
                        }
                    )

                # 3. Check if opportunity is active
                if opportunity.is_deleted:
                    raise ValidationError(
                        {
                            "opportunity": {
                                "en": "Cannot register for a deleted opportunity.",
                                "ar": "لا يمكن التسجيل في فرصة محذوفة.",
                            }
                        }
                    )

                if opportunity.due_date:
                    due_date_only = opportunity.due_date.date()
                    current_date = timezone.now().date()
                    if due_date_only < current_date:
                        raise ValidationError(
                            {
                                "opportunity": {
                                    "en": f"Registration is closed. The due date ({due_date_only}) has passed.",
                                    "ar": f"تم إغلاق التسجيل. لقد انتهى تاريخ الاستحقاق ({due_date_only}).",
                                }
                            }
                        )

                # 4. Check total registrations against participants_needed
                total_registrations = VolunteerOpportunityRegistration.objects.filter(
                    opportunity=opportunity, is_deleted=False
                ).count()
                if total_registrations >= opportunity.participants_needed:
                    raise ValidationError(
                        {
                            "opportunity": {
                                "en": "No remaining slots available for this opportunity.",
                                "ar": "لا توجد فتحات متبقية لهذه الفرصة.",
                            }
                        }
                    )

                # 5. Check for duplicate registration in the same opportunity
                if VolunteerOpportunityRegistration.objects.filter(
                    user=user, opportunity=opportunity, is_deleted=False
                ).exists():
                    raise ValidationError(
                        {
                            "registration": {
                                "en": "You are already registered for this opportunity.",
                                "ar": "أنت مسجل بالفعل لهذه الفرصة.",
                            }
                        }
                    )

                # Ensure the user has a volunteer profile
                if not hasattr(user, "volunteer_profile") or not user.volunteer_profile:
                    raise ValidationError(
                        {
                            "volunteer_profile": {
                                "en": "Volunteer profile is missing. Please complete your profile.",
                                "ar": "ملف المتطوع مفقود. يرجى إكمال ملفك الشخصي.",
                            }
                        }
                    )

                # Ensure the user's gender is set
                user_gender = (
                    user.volunteer_profile._gender.value_en.lower()
                    if user.volunteer_profile._gender
                    else None
                )
                if not user_gender:
                    raise ValidationError(
                        {
                            "gender": {
                                "en": "Your gender is not set in your profile. Please update your profile.",
                                "ar": "لم يتم تحديد جنسك في ملفك الشخصي. يرجى تحديث ملفك الشخصي.",
                            }
                        }
                    )

                # Validate opportunity gender
                opportunity_gender = (
                    opportunity._gender.value_en.lower() if opportunity._gender else None
                )
                if (
                    opportunity_gender
                    and user_gender
                    and opportunity_gender != "both"
                    and opportunity_gender != user_gender
                ):
                    raise ValidationError(
                        {
                            "gender": {
                                "en": "Your gender does not match the required gender for this opportunity.",
                                "ar": "جنسك لا يتطابق مع الجنس المطلوب لهذه الفرصة.",
                            }
                        }
                    )

                # 6. Check for conflicts with other opportunities (registrations)
                existing_registrations = VolunteerOpportunityRegistration.objects.filter(
                    user=user, is_deleted=False
                ).exclude(opportunity=opportunity)

                new_start_date = opportunity.start_date
                new_end_date = opportunity.end_date
                new_start_time = opportunity.start_time
                new_end_time = opportunity.end_time

                if existing_registrations.exists():
                    for registration in existing_registrations:
                        existing_opportunity = registration.opportunity
                        if (
                            existing_opportunity.opportunity_status
                            == OpportunityStatusChoices.UPCOMING
                        ):
                            existing_start_date = existing_opportunity.start_date
                            existing_end_date = existing_opportunity.end_date
                            existing_start_time = existing_opportunity.start_time
                            existing_end_time = existing_opportunity.end_time

                            # Check if date ranges overlap
                            if (
                                new_end_date < existing_start_date
                                or existing_end_date < new_start_date
                            ):
                                continue  # No date overlap, skip to next registration

                            # Date ranges overlap, now check time conflict
                            if (
                                new_start_time
                                and new_end_time
                                and existing_start_time
                                and existing_end_time
                            ):
                                # Find overlapping days
                                overlap_start = max(new_start_date, existing_start_date)
                                # For simplicity, assume time applies uniformly across all days
                                if (
                                    new_start_time < existing_end_time
                                    and new_end_time > existing_start_time
                                ):
                                    conflicting_date = overlap_start
                                    raise ValidationError(
                                        {
                                            "conflict": {
                                                "en": (
                                                    f"You are already registered for another opportunity : {existing_opportunity.title_en} "
                                                    f"that conflicts with this one on {conflicting_date}. "
                                                    f"Time conflict: {new_start_time} to {new_end_time} overlaps with "
                                                    f"{existing_start_time} to {existing_end_time}."
                                                ),
                                                "ar": (
                                                    f"أنت مسجل بالفعل لفرصة أخرى : {existing_opportunity.title_ar} "
                                                    f"تتعارض مع هذه الفرصة في {conflicting_date}. "
                                                    f"تعارض الوقت: {new_start_time} إلى {new_end_time} يتداخل مع "
                                                    f"{existing_start_time} إلى {existing_end_time}."
                                                ),
                                            }
                                        }
                                    )

                # 7. Check for conflicts with opportunities CREATED by the user
                created_opps = VolunteerOpportunity.objects.filter(
                    created_by=user, is_deleted=False
                ).exclude(id=opportunity.id)
                for opp in created_opps:
                    if (
                        not opp.start_date
                        or not opp.end_date
                        or not opp.start_time
                        or not opp.end_time
                    ):
                        continue
                    # Date overlap
                    if new_end_date < opp.start_date or opp.end_date < new_start_date:
                        continue
                    # Time overlap
                    if new_start_time < opp.end_time and new_end_time > opp.start_time:
                        raise ValidationError(
                            {
                                "conflict": {
                                    "en": f"You cannot register for this opportunity due to a time conflict with another opportunity you created: {opp.title_en}.",
                                    "ar": f"لا يمكنك التسجيل في هذه الفرصة بسبب تعارض الوقت مع فرصة أخرى أنشأتها: {opp.title_ar}.",
                                }
                            }
                        )

            return data

        except ValidationError as e:  # noqa
            raise  # Re-raise to be caught by viewset
        except Exception as e:
            raise ValidationError(
                {
                    "non_field_errors": {
                        "en": str(e),
                        "ar": str(e),
                    }
                }
            )

    def create(self, validated_data):
        validated_data["user"] = self.context["request"].user
        registrations = VolunteerOpportunityRegistration.objects.create(**validated_data)
        user = validated_data["user"]
        if user.user_type == "volunteer":
            user.volunteer_profile.total_opportunities += 0
            user.volunteer_profile.save()

            event_date = getattr(registrations, "opportunity", None)
            event_date = getattr(event_date, "start_date", None) or timezone.now().date()
            stats, created = VolunteerStatistics.objects.get_or_create(
                user=user,
                year=event_date.year,
                month=event_date.month,
                defaults={"opportunities_participated": 0},
            )

            if not created:
                stats.opportunities_participated += 0
                stats.save()

        return registrations


class VolunteerOpportunityTeamSerializer(serializers.ModelSerializer):
    team_name_en = serializers.CharField(max_length=255, required=False, allow_blank=True)
    team_name_ar = serializers.CharField(max_length=255, required=False, allow_blank=True)

    class Meta:
        model = VolunteerOpportunityTeam
        fields = [
            "id",
            "opportunity",
            "team_name_en",
            "team_name_ar",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]
        # Remove unique_together validator to handle it manually with better error messages
        validators = []

    def validate(self, data):
        request = self.context.get("request")
        user = request.user

        # Determine the opportunity to validate
        if self.instance:  # Update operation
            opportunity = self.instance.opportunity
        else:  # Create operation
            opportunity = data.get("opportunity")

        # Check if the opportunity exists
        if opportunity is None:
            raise ValidationError(
                {
                    "opportunity": {
                        "en": "This team is not associated with a valid opportunity.",
                        "ar": "هذه الفريق غير مرتبط بفرصة صالحة.",
                    }
                }
            )

        # Check if the opportunity is soft-deleted
        if opportunity.is_deleted:
            raise ValidationError(
                {
                    "opportunity": {
                        "en": "The associated opportunity has been deleted.",
                        "ar": "تم حذف الفرصة المرتبطة.",
                    }
                }
            )

        # Check if the user is the creator of the opportunity
        if opportunity.created_by != user:
            raise ValidationError(
                {
                    "opportunity": {
                        "en": "You can only create or update teams for opportunities you created.",
                        "ar": "يمكنك فقط إنشاء أو تحديث الفرق للفرص التي أنشأتها.",
                    }
                }
            )

        # Ensure at least one team name is provided
        team_name_en = data.get("team_name_en")
        team_name_ar = data.get("team_name_ar")
        if not team_name_en and not team_name_ar:
            raise ValidationError(
                {
                    "team_name": {
                        "en": "At least one team name (English or Arabic) is required.",
                        "ar": "مطلوب اسم فريق واحد على الأقل (بالإنجليزية أو بالعربية).",
                    }
                }
            )

        # Check for duplicate team names with clear error messages
        instance = self.instance

        # Set up duplicate query
        duplicate_query = VolunteerOpportunityTeam.objects.filter(
            opportunity=opportunity, is_deleted=False
        )

        if instance:
            duplicate_query = duplicate_query.exclude(id=instance.id)

        # Check if team with same English name exists
        if team_name_en and duplicate_query.filter(team_name_en=team_name_en).exists():
            raise ValidationError(
                {
                    "team_name_en": {
                        "en": f"A team with the name '{team_name_en}' already exists for this opportunity.",
                        "ar": f"يوجد بالفعل فريق باسم '{team_name_en}' لهذه الفرصة.",
                    }
                }
            )

        # Check if team with same Arabic name exists
        if team_name_ar and duplicate_query.filter(team_name_ar=team_name_ar).exists():
            raise ValidationError(
                {
                    "team_name_ar": {
                        "en": f"A team with the name '{team_name_ar}' already exists for this opportunity.",
                        "ar": f"يوجد بالفعل فريق باسم '{team_name_ar}' لهذه الفرصة.",
                    }
                }
            )

        return data

    def to_internal_value(self, data):
        # Convert incoming data to internal representation, ensuring both names are populated
        data = data.copy()  # Make mutable copy of QueryDict
        opportunity = data.get("opportunity")

        # If opportunity is provided as an ID, fetch it
        if opportunity and isinstance(opportunity, (int, str)):
            try:
                opportunity = VolunteerOpportunity.objects.get(
                    id=opportunity, is_deleted=False
                )
            except VolunteerOpportunity.DoesNotExist:
                raise serializers.ValidationError(
                    {
                        "opportunity": {
                            "en": "Invalid or deleted opportunity ID.",
                            "ar": "معرف الفرصة غير صالح أو محذوف.",
                        }
                    }
                )

        # Use the instance's opportunity during updates if opportunity is not in data
        if not opportunity and self.instance:
            opportunity = self.instance.opportunity

        # Handle team names: ensure both are set before validation
        team_name_en = data.get("team_name_en", "")
        team_name_ar = data.get("team_name_ar", "")

        if team_name_en and not team_name_ar:
            data["team_name_ar"] = (
                translate_opportunity_data(
                    {"title_en": team_name_en, "primary_language": "en"}
                )["title_ar"]
                or "Translated Arabic Team Name"
            )
        elif team_name_ar and not team_name_en:
            data["team_name_en"] = (
                translate_opportunity_data(
                    {"title_ar": team_name_ar, "primary_language": "ar"}
                )["title_en"]
                or "Translated English Team Name"
            )
        elif not team_name_en and not team_name_ar:
            # This will be caught in validate, but we set defaults to avoid field errors
            data["team_name_en"] = "Default English Team Name"
            data["team_name_ar"] = "Default Arabic Team Name"

        return super().to_internal_value(data)

    def create(self, validated_data):
        return VolunteerOpportunityTeam.objects.create(**validated_data)

    def update(self, instance, validated_data):
        retranslate = (
            self.context["request"].query_params.get("retranslate", "false").lower() == "true"
        )

        # Handle team names during update
        if "team_name_en" in validated_data or "team_name_ar" in validated_data:
            team_name_en = validated_data.get("team_name_en", instance.team_name_en)
            team_name_ar = validated_data.get("team_name_ar", instance.team_name_ar)

            if retranslate:
                if team_name_en and not team_name_ar:
                    validated_data["team_name_ar"] = (
                        translate_opportunity_data(
                            {"title_en": team_name_en, "primary_language": "en"}
                        )["title_ar"]
                        or "Translated Arabic Team Name"
                    )
                elif team_name_ar and not team_name_en:
                    validated_data["team_name_en"] = (
                        translate_opportunity_data(
                            {"title_ar": team_name_ar, "primary_language": "ar"}
                        )["title_en"]
                        or "Translated English Team Name"
                    )

        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        return instance


class VolunteerOpportunityAssignmentSerializer(serializers.ModelSerializer):
    registration = serializers.PrimaryKeyRelatedField(
        queryset=VolunteerOpportunityRegistration.objects.filter(is_deleted=False)
    )
    team = serializers.PrimaryKeyRelatedField(
        queryset=VolunteerOpportunityTeam.objects.filter(is_deleted=False),
        allow_null=True,
    )
    role = serializers.PrimaryKeyRelatedField(
        queryset=VolunteerOpportunityRole.objects.filter(is_deleted=False),
        allow_null=True,
    )
    user = UserSerializer(
        source="registration.user", read_only=True
    )  # Include user details for listing
    team_details = serializers.SerializerMethodField()
    role_details = serializers.SerializerMethodField()

    class Meta:
        model = VolunteerOpportunityAssignment
        fields = [
            "id",
            "registration",
            "team",
            "role",
            "user",  # Added for listing registered users
            "team_details",  # Added team details
            "role_details",  # Added role details
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def get_team_details(self, obj):
        if obj.team:
            return {
                "id": obj.team.id,
                "name_en": obj.team.team_name_en,
                "name_ar": obj.team.team_name_ar,
            }
        return None

    def get_role_details(self, obj):
        if obj.role:
            return {
                "id": obj.role.id,
                "name_en": obj.role.role_name_en,
                "name_ar": obj.role.role_name_ar,
            }
        return None

    def validate(self, data):
        request = self.context.get("request")
        user = request.user
        registration = data.get("registration")
        team = data.get("team")
        role = data.get("role")

        # Ensure the opportunity associated with the registration exists and is not soft-deleted
        if registration.opportunity.is_deleted:
            raise serializers.ValidationError(
                {
                    "registration": {
                        "en": "The associated opportunity has been deleted.",
                        "ar": "تم حذف الفرصة المرتبطة.",
                    }
                }
            )

        # Only the opportunity creator can create or update assignments
        if registration.opportunity.created_by != user:
            raise serializers.ValidationError(
                {
                    "registration": {
                        "en": "You can only assign roles and teams for opportunities you created.",
                        "ar": "يمكنك فقط تعيين الأدوار والفرق للفرص التي أنشأتها.",
                    }
                }
            )

        # Validate that the team belongs to the same opportunity as the registration
        if team and team.opportunity != registration.opportunity:
            raise serializers.ValidationError(
                {
                    "team": {
                        "en": "The team must belong to the same opportunity as the registration.",
                        "ar": "يجب أن ينتمي الفريق إلى نفس الفرصة مثل التسجيل.",
                    }
                }
            )

        # Validate that the role belongs to the same opportunity as the registration
        if role and role.opportunity != registration.opportunity:
            raise serializers.ValidationError(
                {
                    "role": {
                        "en": "The role must belong to the same opportunity as the registration.",
                        "ar": "يجب أن ينتمي الدور إلى نفس الفرصة مثل التسجيل.",
                    }
                }
            )

        return data


def calculate_age(birth_year):
    """
    Calculate age based on birth_year (integer).
    Returns None if birth_year is not provided or invalid.
    """
    if not birth_year or not isinstance(birth_year, int):  # Ensure birth_year is an integer
        return None
    current_year = timezone.now().year
    age = current_year - birth_year
    return age


class LearnServeOpportunityRegistrationSerializer(serializers.ModelSerializer):
    time_slot_id = serializers.IntegerField(required=False, allow_null=True, write_only=True)

    class Meta:
        model = LearnServeOpportunityRegistration
        fields = [
            "opportunity",
            "time_slot_id",
            "user",
            "registration_date",
            "status",
            "is_attended",
            "is_certified",
        ]
        read_only_fields = [
            "user",
            "registration_date",
            "status",
            "is_attended",
            "is_certified",
        ]

    def validate(self, data):
        try:
            user = self.context["request"].user
            opportunity = data.get("opportunity")
            time_slot_id = data.get("time_slot_id")
            time_slot = None

            # 1. Check if user is a volunteer
            if user.is_banned:
                raise ValidationError(
                    {
                        "user": {
                            "en": "Your account has been suspended due to repeated non-attendance. Please contact support for assistance.",
                            "ar": "تم تعليق حسابك بسبب التغيب المتكرر. يرجى التواصل مع الدعم للحصول على المساعدة",
                        }
                    }
                )

            if user.user_type != UserType.VOLUNTEERS:
                raise serializers.ValidationError(
                    {
                        "user_type": {
                            "en": "Only volunteers can register for opportunities.",
                            "ar": "يمكن للمتطوعين فقط التسجيل في الفرص.",
                        }
                    }
                )

            if user.volunteer_profile.is_verified == False:  # noqa
                raise serializers.ValidationError(
                    {
                        "user_type": {
                            "en": "Your volunteer profile is not verified.",
                            "ar": "لم يتم التحقق من ملفك الشخصي كمتطوع.",
                        }
                    }
                )

            # 2. Check if user is not the opportunity creator
            if opportunity.created_by == user:
                raise serializers.ValidationError(
                    {
                        "opportunity": {
                            "en": "Opportunity creator cannot register as a volunteer.",
                            "ar": "لا يمكن لمنشئ الفرصة التسجيل كمتطوع.",
                        }
                    }
                )

            # 3. Check if opportunity_status is "upcoming"
            # if opportunity.opportunity_status != OpportunityStatusChoices.UPCOMING:
            #     raise serializers.ValidationError("Can only register for upcoming opportunities.")

            # 4. Check total registrations against participants_needed
            total_registrations = LearnServeOpportunityRegistration.objects.filter(
                opportunity=opportunity
            ).count()
            if total_registrations >= opportunity.participants_needed:
                raise serializers.ValidationError(
                    {
                        "participants_needed": {
                            "en": "No remaining slots available for this opportunity.",
                            "ar": "لا توجد فتحات متبقية لهذه الفرصة.",
                        }
                    }
                )

            # 6. Check if due_date has passed
            if opportunity.due_date:
                due_date_only = opportunity.due_date.date()
                current_date = timezone.now().date()
                if due_date_only < current_date:
                    raise serializers.ValidationError(
                        {
                            "due_date": {
                                "en": "Cannot register for an opportunity past its due date.",
                                "ar": "لا يمكن التسجيل في فرصة بعد تاريخ استحقاقها.",
                            }
                        }
                    )

            if LearnServeOpportunityRegistration.objects.filter(
                user=user, opportunity=opportunity
            ).exists():
                raise serializers.ValidationError(
                    {
                        "registration": {
                            "en": "You are already registered for this opportunity.",
                            "ar": "أنت مسجل بالفعل لهذه الفرصة.",
                        }
                    }
                )

            # 8. Validate time_slot_id if provided and check if it belongs to the opportunity
            if time_slot_id:
                try:
                    time_slot = LearnServeOpportuntiyTimeSlot.objects.get(id=time_slot_id)
                    if time_slot.opportunity != opportunity:
                        raise serializers.ValidationError(
                            {
                                "time_slot_id": {
                                    "en": "The provided time_slot_id does not belong to the specified opportunity.",
                                    "ar": "معرف الفترة الزمنية المقدمة لا ينتمي إلى الفرصة المحددة.",
                                }
                            }
                        )
                except LearnServeOpportuntiyTimeSlot.DoesNotExist:
                    raise serializers.ValidationError(
                        {
                            "time_slot_id": {
                                "en": "Invalid time_slot_id.",
                                "ar": "معرف الفترة الزمنية غير صالح.",
                            }
                        }
                    )

            # 5. Check for conflicts with other opportunities (registrations)
            existing_registrations = (
                LearnServeOpportunityRegistration.objects.filter(user=user, is_deleted=False)
                .exclude(opportunity=opportunity)
                .select_related("opportunity")
            )

            new_start_date = opportunity.start_date
            new_end_date = opportunity.end_date
            new_start_time = opportunity.start_time
            new_end_time = opportunity.end_time

            if existing_registrations.exists():
                for registration in existing_registrations:
                    existing_opportunity = registration.opportunity
                    # Only check conflicts with upcoming opportunities
                    if (
                        existing_opportunity.opportunity_status
                        == OpportunityStatusChoices.UPCOMING
                    ):
                        existing_start_date = existing_opportunity.start_date
                        existing_end_date = existing_opportunity.end_date
                        existing_start_time = existing_opportunity.start_time
                        existing_end_time = existing_opportunity.end_time

                        # Check if date ranges overlap
                        if (
                            new_end_date < existing_start_date
                            or existing_end_date < new_start_date
                        ):
                            continue  # No date overlap, skip to next registration

                        # Date ranges overlap, now check time conflict
                        if (
                            new_start_time
                            and new_end_time
                            and existing_start_time
                            and existing_end_time
                        ):
                            overlap_start = max(new_start_date, existing_start_date)
                            if (
                                new_start_time < existing_end_time
                                and new_end_time > existing_start_time
                            ):
                                conflicting_date = overlap_start
                                raise serializers.ValidationError(
                                    {
                                        "conflict": {
                                            "en": (
                                                f"You are already registered for another opportunity : {existing_opportunity.title_en} "
                                                f"that conflicts with this one on {conflicting_date}. "
                                                f"Time conflict: {new_start_time} to {new_end_time} overlaps with "
                                                f"{existing_start_time} to {existing_end_time}."
                                            ),
                                            "ar": (
                                                f"أنت مسجل بالفعل لفرصة أخرى : {existing_opportunity.title_ar}) "
                                                f"تتعارض مع هذه الفرصة في {conflicting_date}. "
                                                f"تعارض الوقت: {new_start_time} إلى {new_end_time} يتداخل مع "
                                                f"{existing_start_time} إلى {existing_end_time}."
                                            ),
                                        }
                                    }
                                )

            # 6. Check for conflicts with opportunities CREATED by the user
            created_opps = LearnServeOpportunity.objects.filter(
                created_by=user, is_deleted=False
            ).exclude(id=opportunity.id)
            for opp in created_opps:
                if (
                    not opp.start_date
                    or not opp.end_date
                    or not opp.start_time
                    or not opp.end_time
                ):
                    continue
                # Date overlap
                if new_end_date < opp.start_date or opp.end_date < new_start_date:
                    continue
                # Time overlap
                if new_start_time < opp.end_time and new_end_time > opp.start_time:
                    raise serializers.ValidationError(
                        {
                            "conflict": {
                                "en": f"You cannot register for this opportunity due to a time conflict with another opportunity you created: {opp.title_en}.",
                                "ar": f"لا يمكنك التسجيل في هذه الفرصة بسبب تعارض الوقت مع فرصة أخرى أنشأتها: {opp.title_ar}.",
                            }
                        }
                    )

            # 7. Add age validation (ensure age meets or exceeds required age)
            user_age = calculate_age(user.birth_year)

            if user_age is None:
                raise serializers.ValidationError(
                    {
                        "age": {
                            "en": "Your birth year is not available. Please update your profile.",
                            "ar": "سنة ميلادك غير متوفرة. يرجى تحديث ملفك الشخصي.",
                        }
                    }
                )

            required_age_from = opportunity.from_age
            required_age_to = opportunity.to_age

            # If from_age is not specified, it means no minimum age requirement
            if required_age_from is None:
                required_age_from = 7  # Default minimum age if not specified

            if required_age_to is None:
                # If to_age is not specified, check if user_age is above or equal to from_age
                if user_age < required_age_from:
                    raise ValidationError(
                        {
                            "age": {
                                "en": "Sorry, you cannot register. This opportunity is restricted to a different age group.",
                                "ar": "عذرًا، لا يمكنك التسجيل. هذه الفرصة مخصصة لفئة عمرية مختلفة.",
                            }
                        }
                    )
            else:
                # If to_age is specified, check if user_age is within the range
                if user_age < required_age_from or user_age > required_age_to:
                    raise ValidationError(
                        {
                            "age": {
                                "en": "Sorry, you cannot register. This opportunity is restricted to a different age group.",
                                "ar": "عذرًا، لا يمكنك التسجيل. هذه الفرصة مخصصة لفئة عمرية مختلفة.",
                            }
                        }
                    )

            return data

        except ValidationError as e:  # noqa
            raise  # Re-raise to be caught by view
        except Exception as e:
            raise serializers.ValidationError(
                {
                    "non_field_errors": {
                        "en": str(e),
                        "ar": str(e),
                    }
                }
            )

    def create(self, validated_data):
        try:
            time_slot_id = validated_data.pop("time_slot_id", None)
            user = self.context["request"].user
            registration = LearnServeOpportunityRegistration.objects.create(
                user=user, **validated_data
            )

            # Create LearnServeOpportunityAssignment if time_slot_id is provided
            if time_slot_id:
                # At this point, time_slot_id has been validated in validate()
                time_slot = LearnServeOpportuntiyTimeSlot.objects.get(id=time_slot_id)
                LearnServeOpportunityAssignment.objects.create(
                    registration=registration, time_slot=time_slot
                )

            return registration
        except Exception as e:
            raise serializers.ValidationError(
                {
                    "non_field_errors": {
                        "en": str(e),
                        "ar": str(e),
                    }
                }
            )

    def to_representation(self, instance):
        # Override to include time_slot_id in the response
        representation = super().to_representation(instance)
        assignment = getattr(instance, "learn_serve_assignments", None)
        if assignment and assignment.time_slot:
            representation["time_slot_id"] = assignment.time_slot.id
        return representation


class LearnServeUnregisterSerializer(serializers.Serializer):
    opportunity_id = serializers.UUIDField(write_only=True)
    user_id = serializers.IntegerField(write_only=True)

    class Meta:
        fields = ["opportunity_id", "user_id"]

    def validate(self, data):
        request_user = self.context["request"].user

        # Fetch opportunity
        try:
            opportunity = LearnServeOpportunity.objects.get(id=data["opportunity_id"])
        except LearnServeOpportunity.DoesNotExist:
            raise serializers.ValidationError(
                {
                    "opportunity": {
                        "en": "Opportunity not found.",
                        "ar": "لم يتم العثور على الفرصة.",
                    }
                }
            )

        data["opportunity"] = opportunity

        # Only Owner Can Remove
        if opportunity.created_by != request_user:
            raise serializers.ValidationError(
                {
                    "permission": {
                        "en": "Only opportunity owner can remove volunteers.",
                        "ar": "يمكن لمالك الفرصة فقط إزالة المتطوعين.",
                    }
                }
            )

        # Fetch volunteer user
        try:
            volunteer = User.objects.get(id=data["user_id"])
        except User.DoesNotExist:
            raise serializers.ValidationError(
                {
                    "user": {
                        "en": "Volunteer not found.",
                        "ar": "لم يتم العثور على المتطوع.",
                    }
                }
            )

        data["volunteer"] = volunteer

        # Check registration exists
        try:
            registration = LearnServeOpportunityRegistration.objects.get(
                opportunity=opportunity,
                user=volunteer,
                is_deleted=False,
            )
        except LearnServeOpportunityRegistration.DoesNotExist:
            raise serializers.ValidationError(
                {
                    "registration": {
                        "en": "User is not registered for this opportunity.",
                        "ar": "المستخدم غير مسجل في هذه الفرصة.",
                    }
                }
            )

        data["registration"] = registration
        return data

    def save(self, **kwargs):
        registration = self.validated_data["registration"]
        volunteer = self.validated_data["volunteer"]
        opportunity = self.validated_data["opportunity"]

        # Check if the user was certified before deleting
        was_certified = registration.is_certified
        is_attended = registration.is_attended

        # Remove time-slot assignment if exists
        LearnServeOpportunityAssignment.objects.filter(registration=registration).delete()

        registration.delete()

        # Decrement certificate count if the user was certified
        if was_certified and is_attended and volunteer.user_type == "volunteer":
            volunteer_profile = getattr(volunteer, "volunteer_profile", None)
            if volunteer_profile and volunteer_profile.total_certificates > 0:
                volunteer_profile.total_certificates -= 1
                volunteer_profile.save(update_fields=["total_certificates"])

        #  SEND EMAIL TO REMOVED USER (ONLY USER, NOT CREATOR)
        context = {
            "user": volunteer,
            "opportunity": opportunity,
        }

        send_dynamic_email(
            template_name="learnserve_unregister_notification",
            user=volunteer,
            context=context,
        )

        #  SEND NOTIFICATION TO REMOVED USER ONLY
        # NOTIFICATION_KEY: YOU_HAVE_BEEN_REMOVED_FROM
        create_notification_for_users(
            title_en=f"You've been unregistered from Learn & Share '{opportunity.title_en}' by the organizer",
            title_ar=f"تم إلغاء تسجيلك في '{opportunity.title_ar}' من قبل المنظم",
            message_en=(
                f"The organizer has unregistered you from the  \"Learn & Share\" opportunity'{opportunity.title_en}'."
                f"If you believe this was a mistake, please contact the organizer."
            ),
            message_ar=(
                f"قام المنظم بإلغاء تسجيلك بفرصة \"تعلم وشارك\" '{opportunity.title_ar}'. "
                "إذا كنت تعتقد أن هذا تم بالخطأ، يرجى التواصل مع المنظم."
            ),
            user_ids=[volunteer.id],
        )

        return {
            "removed_user_id": volunteer.id,
            "opportunity_id": opportunity.id,
        }


class LearnServeOpportunityListRegistrationSerializer(serializers.ModelSerializer):
    user_full_name = serializers.SerializerMethodField()
    time_slot = serializers.SerializerMethodField()
    user = CustomUserSerializer(read_only=True)
    user_contact_number = serializers.SerializerMethodField()

    class Meta:
        model = LearnServeOpportunityRegistration
        fields = [
            "id",
            "opportunity",
            "user",
            "user_full_name",
            "registration_date",
            "status",
            "is_attended",
            "is_certified",
            "time_slot",
            "user_contact_number",
        ]

    def get_user_contact_number(self, obj):
        if not obj.user.country_code:
            return obj.user.phone_number
        return f"{obj.user.country_code}{obj.user.phone_number}"

    def get_user_full_name(self, obj):
        # Assuming CustomUser has first_name and last_name fields inherited from AbstractUser
        return f"{obj.user.first_name} {obj.user.last_name}".strip()

    def get_time_slot(self, obj):
        # Fetch time slot details if an assignment exists
        assignment = getattr(obj, "learn_serve_assignments", None)
        if assignment and assignment.time_slot:
            return {
                "id": assignment.time_slot.id,
                "date": assignment.time_slot.date,
                "start_time": assignment.time_slot.start_time,
                "end_time": assignment.time_slot.end_time,
                "participants_needed": assignment.time_slot.participants_needed,
            }
        return None

    @classmethod
    def generate_excel(cls, queryset, opportunity_id, all_data=False):
        if all_data:
            headers = [
                "Volunteer Name", "Contact Number", "Email", "Civil ID",
                "Emergency Contact Name", "Emergency Contact Phone",
                "Emergency Contact Civil ID", "Relationship",
            ]
            column_widths = {
                "A": 20, "B": 20, "C": 25, "D": 15,
                "E": 25, "F": 25, "G": 25, "H": 20,
            }
        else:
            headers = [
                "Volunteer Name", "Attendance", "Civil ID",
                "Emergency Contact Name", "Emergency Contact Phone",
                "Emergency Contact Civil ID", "Relationship",
            ]
            column_widths = {
                "A": 20, "B": 15, "C": 15, "D": 25,
                "E": 25, "F": 25, "G": 20,
            }

        filename = "List of Registered Volunteers.xlsx"
        
        return generate_excel_download_url(
            queryset=queryset,
            serializer_instance=cls(),
            opportunity_id=opportunity_id,
            headers=headers,
            column_widths=column_widths,
            filename=filename,
            storage_folder="learn_serve_opportunity_sheets",
            export_row_kwargs={"all_data": all_data}
        )

    def get_export_row(self, obj, all_data=False):
        user = obj.user
        if all_data:
            row = [
                user.get_full_name() or user.username,
                (user.country_code or "") + " " + (user.phone_number or ""),
                user.email,
            ]
        else:
            row = [
                user.get_full_name() or user.username,
                "Attended" if obj.is_attended else "Not Attended",
            ]
        return row + get_volunteer_emergency_contact_row(user, obj)


class UpdateAttendanceSerializer(serializers.Serializer):
    registration_ids = serializers.ListField(child=serializers.IntegerField(), required=False)
    mark_all = serializers.BooleanField(default=False)
    is_attended = serializers.BooleanField(required=True)

    def validate(self, data):
        registration_ids = data.get("registration_ids")
        mark_all = data.get("mark_all")

        # Ensure either registration_ids or mark_all is provided, but not both
        if not mark_all and not registration_ids:
            raise serializers.ValidationError(
                {
                    "attendance": {
                        "en": "Either 'registration_ids' or 'mark_all' must be provided.",
                        "ar": "يجب تقديم إما 'registration_ids' أو 'mark_all'.",
                    }
                }
            )
        if mark_all and registration_ids:
            raise serializers.ValidationError(
                {
                    "attendance": {
                        "en": "Cannot provide both 'registration_ids' and 'mark_all'.",
                        "ar": "لا يمكن تقديم كل من 'registration_ids' و 'mark_all'.",
                    }
                }
            )

        # If registration_ids are provided, validate they exist for the opportunity
        if registration_ids:
            opportunity_id = self.context["view"].kwargs.get("opportunity_id")
            existing_ids = LearnServeOpportunityRegistration.objects.filter(
                opportunity_id=opportunity_id, id__in=registration_ids
            ).values_list("id", flat=True)
            invalid_ids = set(registration_ids) - set(existing_ids)
            if invalid_ids:
                raise serializers.ValidationError(
                    {
                        "registration_ids": {
                            "en": f"Invalid registration IDs: {invalid_ids} do not belong to this opportunity.",
                            "ar": f"معرفات التسجيل غير صالحة: {invalid_ids} لا تنتمي إلى هذه الفرصة.",
                        }
                    }
                )

        return data


class OpportunityFeedbackSerializer(serializers.ModelSerializer):
    user = CustomUserSerializer(read_only=True)
    likes_count = serializers.SerializerMethodField(read_only=True)
    user_liked = serializers.SerializerMethodField(read_only=True)
    user_feedback = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = OpportunityFeedback
        fields = [
            "id",
            "user",
            "learn_serve_opportunity",
            "rating",
            "comment_en",
            "comment_ar",
            "primary_language",
            "likes_count",
            "user_liked",
            "user_feedback",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "user", "created_at", "updated_at"]

    # need to check whether the user has already provided feedback
    def get_user_feedback(self, obj):
        user = self.context["request"].user
        if not user.is_authenticated:
            return False
        return OpportunityFeedback.objects.filter(
            user=user, learn_serve_opportunity=obj.learn_serve_opportunity
        ).exists()

    def validate(self, data):
        user = self.context["request"].user
        opportunity = data.get("learn_serve_opportunity")

        # Ensure the user has attended the opportunity, also make sure that opportunity creator can provide feedbacks

        if not LearnServeOpportunityRegistration.objects.filter(
            user=user,
            opportunity=opportunity,
        ).exists():
            raise serializers.ValidationError(
                {
                    "feedback": {
                        "en": "You can only provide feedback for opportunities you have attended.",
                        "ar": "يمكنك فقط تقديم ملاحظات للفرص التي حضرتها.",
                    }
                }
            )

        return data

    def get_user_liked(self, obj):
        user = self.context["request"].user
        if not user.is_authenticated:
            return False
        return obj.opportunity_likes.filter(user=user, is_liked=True).exists()

    def get_likes_count(self, obj):
        return obj.opportunity_likes.filter(is_liked=True).count()

    def create(self, validated_data):
        primary_language = validated_data.get("primary_language")
        comment_en = validated_data.get("comment_en", "")
        comment_ar = validated_data.get("comment_ar", "")

        # Translate the comment based on the primary language
        if primary_language == "en" and not comment_ar:
            validated_data["comment_ar"] = translate_opportunity_data(
                {"description_en": comment_en, "primary_language": "en"}
            )["description_ar"]
        elif primary_language == "ar" and not comment_en:
            validated_data["comment_en"] = translate_opportunity_data(
                {"description_ar": comment_ar, "primary_language": "ar"}
            )["description_en"]

        return super().create(validated_data)


class FeedbackLikeSerializer(serializers.ModelSerializer):
    class Meta:
        model = FeedbackLike
        fields = ["id", "user", "feedback", "is_liked", "created_at", "updated_at"]
        read_only_fields = ["id", "user", "created_at", "updated_at"]


class VolunteerOpportunityAttendanceSerializer(serializers.ModelSerializer):
    volunteer_uuid = serializers.CharField(write_only=True, required=True)
    opportunity_id = serializers.IntegerField(write_only=True, required=True)
    attendance_type = serializers.ChoiceField(
        choices=[
            (AttendanceStatusChoices.ENTRY, "Entry"),
            (AttendanceStatusChoices.EXIT, "Exit"),
        ],
        write_only=True,
        required=False,
    )
    volunteer_name = serializers.SerializerMethodField(read_only=True)
    opportunity_title = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = VolunteerOpportunityAttendance
        fields = [
            "id",
            "registration",
            "volunteer_uuid",
            "volunteer_name",
            "opportunity_id",
            "opportunity_title",
            "attended_date",
            "total_hours",
            "attendance_type",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "registration",
            "volunteer_name",
            "opportunity_title",
            "total_hours",
            "attendance_status",
            "attended_date",
            "created_at",
            "updated_at",
        ]

    def get_volunteer_name(self, obj):
        if obj.registration and obj.registration.user:
            user = obj.registration.user
            return user.get_full_name() or user.email
        return None

    def get_opportunity_title(self, obj):
        if obj.registration and obj.registration.opportunity:
            return (
                obj.registration.opportunity.title_en or obj.registration.opportunity.title_ar
            )
        return None

    def validate(self, data):
        volunteer_uuid = data.get("volunteer_uuid")
        opportunity_id = data.get("opportunity_id")

        try:
            volunteer = VolunteerProfile.objects.get(uuid=volunteer_uuid)
        except VolunteerProfile.DoesNotExist:
            raise serializers.ValidationError(
                {
                    "volunteer_uuid": {
                        "en": "Volunteer with this UUID does not exist.",
                        "ar": "المتطوع بهذا المعرف UUID غير موجود.",
                    }
                }
            )

        try:
            opportunity = VolunteerOpportunity.objects.get(id=opportunity_id, is_deleted=False)
        except VolunteerOpportunity.DoesNotExist:
            raise serializers.ValidationError(
                {
                    "opportunity_id": {
                        "en": "Opportunity with this ID does not exist.",
                        "ar": "الفرصة بهذا المعرف ID غير موجودة.",
                    }
                }
            )

        # Check if volunteer is registered for this opportunity with approved status
        try:
            registration = VolunteerOpportunityRegistration.objects.get(
                opportunity=opportunity, user=volunteer.user, is_deleted=False
            )

            # Check if registration is approved
            # if registration.status != OrganizationStatusChoices.APPROVED:
            #     raise serializers.ValidationError(
            #         {
            #             "registration": {
            #                 "en": f"Volunteer registration has not been approved. Current status: {registration.status}",
            #                 "ar": f"لم يتم الموافقة على تسجيل المتطوع. الحالة الحالية: {registration.status}",
            #             }
            #         }
            #     )

        except VolunteerOpportunityRegistration.DoesNotExist:
            raise serializers.ValidationError(
                {
                    "registration": {
                        "en": "This volunteer is not registered for this opportunity. Please register before checking in.",
                        "ar": "هذا المتطوع غير مسجل لهذه الفرصة. يرجى التسجيل قبل تسجيل الدخول.",
                    }
                }
            )

        data["registration"] = registration
        return data

    def create(self, validated_data):
        registration = validated_data.get("registration")
        # If attendance_type is not provided, automatically determine it
        attendance_type = validated_data.pop("attendance_type", None)
        validated_data.pop("volunteer_uuid", None)
        validated_data.pop("opportunity_id", None)

        today = timezone.now().date()
        current_time = timezone.now()

        # Try to get attendance records for today - use filter() instead of get() to handle multiple records
        attendance_records = VolunteerOpportunityAttendance.objects.filter(
            registration=registration, attended_date=today, is_deleted=False
        ).order_by(
            "-created_at"
        )  # Get the most recent one first

        # If attendance records exist for today
        if attendance_records.exists():
            # Get the most recent attendance record
            attendance = attendance_records.first()

            # If attendance_type is explicitly provided, use it
            if attendance_type:
                if attendance_type == AttendanceStatusChoices.ENTRY:
                    attendance.entry_time = current_time
                    attendance.attendance_status = AttendanceStatusChoices.ENTRY
                elif attendance_type == AttendanceStatusChoices.EXIT and attendance.entry_time:
                    attendance.exit_time = current_time
                    attendance.attendance_status = AttendanceStatusChoices.COMPLETED
            else:
                # Auto-determine entry/exit based on current record state
                if not attendance.entry_time:
                    # No entry time, set it
                    attendance.entry_time = current_time
                    attendance.attendance_status = AttendanceStatusChoices.ENTRY
                elif not attendance.exit_time:
                    # Has entry but no exit, set exit time
                    attendance.exit_time = current_time
                    attendance.attendance_status = AttendanceStatusChoices.COMPLETED
                else:
                    # Both entry and exit are set, create a new record
                    # First, update volunteer statistics from the completed record
                    self._update_volunteer_statistics(registration, attendance)

                    # Create a new attendance record for a new session
                    attendance = VolunteerOpportunityAttendance.objects.create(
                        registration=registration,
                        entry_time=current_time,
                        attended_date=today,
                        attendance_status=AttendanceStatusChoices.ENTRY,
                    )
                    return attendance

            attendance.save()

            # Update volunteer statistics if the attendance is complete
            if attendance.entry_time and attendance.exit_time:
                self._update_volunteer_statistics(registration, attendance)

            return attendance
        else:
            # No record exists for today, create a new one with entry time
            attendance = VolunteerOpportunityAttendance.objects.create(
                registration=registration,
                entry_time=current_time,
                attended_date=today,
                attendance_status=AttendanceStatusChoices.ENTRY,
            )
            return attendance

    def _update_volunteer_statistics(self, registration, attendance):
        """Update volunteer statistics with the hours from the completed attendance"""
        if not attendance.entry_time or not attendance.exit_time:
            return

        volunteer = registration.user.volunteer_profile
        hours_contributed = attendance.total_hours or 0

        if hours_contributed <= 0:
            return

        # Update volunteer profile statistics
        if volunteer.current_year_hours is not None:
            volunteer.current_year_hours += hours_contributed
        else:
            volunteer.current_year_hours = hours_contributed

        if volunteer.total_volunteer_hours is not None:
            volunteer.total_volunteer_hours += hours_contributed
        else:
            volunteer.total_volunteer_hours = hours_contributed

        # Update opportunity count if this is the first completed attendance for this registration
        if (
            not VolunteerOpportunityAttendance.objects.filter(
                registration=registration,
                attendance_status=AttendanceStatusChoices.COMPLETED,
                is_deleted=False,
            )
            .exclude(id=attendance.id)
            .exists()
        ):
            # This is the first completed attendance, increment total_opportunities
            if volunteer.total_opportunities is not None:
                volunteer.total_opportunities += 0
            else:
                volunteer.total_opportunities = 0

        volunteer.save()

        # Update month-aware statistics using the attendance date
        att_date = getattr(attendance, "attended_date", None) or timezone.now().date()
        stats, created = VolunteerStatistics.objects.get_or_create(
            user=volunteer.user,
            year=att_date.year,
            month=att_date.month,
            defaults={
                "volunteer_hours": hours_contributed,
                "opportunities_participated": (
                    1
                    if not VolunteerOpportunityAttendance.objects.filter(
                        registration__user=volunteer.user,
                        registration__opportunity=registration.opportunity,
                        attendance_status=AttendanceStatusChoices.COMPLETED,
                        is_deleted=False,
                    )
                    .exclude(id=attendance.id)
                    .exists()
                    else 0
                ),
            },
        )

        if not created:  # If not created
            # Always add the hours
            stats.volunteer_hours += hours_contributed

            # Increment opportunities count only if this is the first completed attendance for this opportunity
            if (
                not VolunteerOpportunityAttendance.objects.filter(
                    registration__user=volunteer.user,
                    registration__opportunity=registration.opportunity,
                    attendance_status=AttendanceStatusChoices.COMPLETED,
                    is_deleted=False,
                )
                .exclude(id=attendance.id)
                .exists()
            ):
                stats.opportunities_participated += 0

            stats.save()


class EventOpportunityAttendanceSerializer(serializers.ModelSerializer):
    volunteer_uuid = serializers.CharField(write_only=True, required=True)
    event_id = serializers.IntegerField(write_only=True, required=True)
    attendance_type = serializers.ChoiceField(
        choices=[
            (AttendanceStatusChoices.ENTRY, "Entry"),
            (AttendanceStatusChoices.EXIT, "Exit"),
        ],
        write_only=True,
        required=False,
    )
    volunteer_name = serializers.SerializerMethodField(read_only=True)
    event_title = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = EventOpportunityAttendance
        fields = [
            "id",
            "registration",
            "volunteer_uuid",
            "volunteer_name",
            "event_id",
            "event_title",
            "entry_time",
            "exit_time",
            "attended_date",
            "total_hours",
            "attendance_status",
            "attendance_type",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "registration",
            "volunteer_name",
            "event_title",
            "total_hours",
            "attendance_status",
            "attended_date",
            "created_at",
            "updated_at",
            "entry_time",
            "exit_time",
        ]

    def get_volunteer_name(self, obj):
        if obj.registration and obj.registration.user:
            user = obj.registration.user
            return user.get_full_name() or user.email
        return None

    def get_event_title(self, obj):
        if obj.registration and hasattr(obj.registration, "event") and obj.registration.event:
            return obj.registration.event.title_en or obj.registration.event.title_ar
        return None

    def validate(self, data):
        from apps.volunteerprofile.models import VolunteerProfile
        from apps.event.models import Event, EventRegistration

        volunteer_uuid = data.get("volunteer_uuid")
        event_id = data.get("event_id")

        try:
            volunteer = VolunteerProfile.objects.get(uuid=volunteer_uuid)
        except VolunteerProfile.DoesNotExist:
            raise serializers.ValidationError(
                {
                    "volunteer_uuid": {
                        "en": "Volunteer with this UUID does not exist.",
                        "ar": "المتطوع بهذا المعرف UUID غير موجود.",
                    }
                }
            )

        try:
            event = Event.objects.get(id=event_id, is_deleted=False)
        except Event.DoesNotExist:
            raise serializers.ValidationError(
                {
                    "event_id": {
                        "en": "Event with this ID does not exist.",
                        "ar": "الحدث بهذا المعرف ID غير موجود.",
                    }
                }
            )

        # Check if volunteer is registered for this event
        try:
            registration = EventRegistration.objects.get(event=event, user=volunteer.user)
        except EventRegistration.DoesNotExist:
            raise serializers.ValidationError(
                {
                    "registration": {
                        "en": "This volunteer is not registered for this event. Please register before checking in.",
                        "ar": "هذا المتطوع غير مسجل لهذا الحدث. يرجى التسجيل قبل تسجيل الدخول.",
                    }
                }
            )

        data["registration"] = registration
        return data

    def create(self, validated_data):
        from apps.event.models import EventOpportunityAttendance

        registration = validated_data.get("registration")
        attendance_type = validated_data.pop("attendance_type", None)
        validated_data.pop("volunteer_uuid", None)
        validated_data.pop("event_id", None)

        today = timezone.now().date()
        current_time = timezone.now()

        attendance_records = EventOpportunityAttendance.objects.filter(
            registration=registration, attended_date=today
        ).order_by("-created_at")

        if attendance_records.exists():
            attendance = attendance_records.first()
            if attendance_type:
                if attendance_type == AttendanceStatusChoices.ENTRY:
                    attendance.entry_time = current_time
                    attendance.attendance_status = AttendanceStatusChoices.ENTRY
                elif attendance_type == AttendanceStatusChoices.EXIT and attendance.entry_time:
                    attendance.exit_time = current_time
                    attendance.attendance_status = AttendanceStatusChoices.COMPLETED
                    attendance.total_hours = (
                        attendance.calculate_hours()
                        if hasattr(attendance, "calculate_hours")
                        else None
                    )
            else:
                if not attendance.entry_time:
                    attendance.entry_time = current_time
                    attendance.attendance_status = AttendanceStatusChoices.ENTRY
                elif not attendance.exit_time:
                    attendance.exit_time = current_time
                    attendance.attendance_status = AttendanceStatusChoices.COMPLETED
                    attendance.total_hours = (
                        attendance.calculate_hours()
                        if hasattr(attendance, "calculate_hours")
                        else None
                    )
                else:
                    attendance = EventOpportunityAttendance.objects.create(
                        registration=registration,
                        entry_time=current_time,
                        attended_date=today,
                        attendance_status=AttendanceStatusChoices.ENTRY,
                    )
                    return attendance
            attendance.save()
            return attendance
        else:
            attendance = EventOpportunityAttendance.objects.create(
                registration=registration,
                entry_time=current_time,
                attended_date=today,
                attendance_status=AttendanceStatusChoices.ENTRY,
            )
            return attendance


class ScanPermissionBulkSerializer(serializers.Serializer):
    user_ids = serializers.ListField(
        child=serializers.IntegerField(),
        allow_empty=False,
        write_only=True,
        help_text="List of user IDs to grant/revoke scan permission.",
    )
    is_allowed = serializers.BooleanField()
    opportunity_id = serializers.IntegerField(required=False)
    event_id = serializers.IntegerField(required=False)

    def validate(self, attrs):
        opportunity_id = attrs.get("opportunity_id")
        event_id = attrs.get("event_id")
        if not opportunity_id and not event_id:
            raise serializers.ValidationError(
                {
                    "non_field_errors": {
                        "en": "Either opportunity_id or event_id is required.",
                        "ar": "مطلوب معرف الفرصة أو معرف الحدث.",
                    }
                }
            )
        if opportunity_id and event_id:
            raise serializers.ValidationError(
                {
                    "non_field_errors": {
                        "en": "Provide only one of opportunity_id or event_id, not both.",
                        "ar": "يرجى تقديم معرف واحد فقط: الفرصة أو الحدث.",
                    }
                }
            )
        # Validate existence
        if opportunity_id:
            try:
                opportunity = VolunteerOpportunity.objects.get(id=opportunity_id)
                attrs["opportunity"] = opportunity
            except VolunteerOpportunity.DoesNotExist:
                raise serializers.ValidationError(
                    {
                        "opportunity_id": {
                            "en": "Opportunity does not exist.",
                            "ar": "الفرصة غير موجودة.",
                        }
                    }
                )
        if event_id:
            try:
                event = Event.objects.get(id=event_id)
                attrs["event"] = event
            except Event.DoesNotExist:
                raise serializers.ValidationError(
                    {
                        "event_id": {
                            "en": "Event does not exist.",
                            "ar": "الحدث غير موجود.",
                        }
                    }
                )
        # Validate users
        user_ids = attrs["user_ids"]
        users = list(User.objects.filter(id__in=user_ids))
        if len(users) != len(user_ids):
            found_ids = {u.id for u in users}
            missing = [uid for uid in user_ids if uid not in found_ids]
            raise serializers.ValidationError(
                {
                    "user_ids": {
                        "en": f"User(s) not found: {missing}",
                        "ar": f"المستخدمون غير موجودين: {missing}",
                    }
                }
            )
        attrs["users"] = users
        return attrs

    def create(self, validated_data):
        users = validated_data["users"]
        is_allowed = validated_data["is_allowed"]
        opportunity = validated_data.get("opportunity")
        event = validated_data.get("event")
        results = []
        for user in users:
            obj, _ = ScanPermission.objects.update_or_create(
                user=user,
                opportunity=opportunity if opportunity else None,
                event=event if event else None,
                defaults={"is_allowed": is_allowed},
            )
            results.append(
                {
                    "user_id": user.id,
                    "is_allowed": obj.is_allowed,
                    "opportunity_id": opportunity.id if opportunity else None,
                    "event_id": event.id if event else None,
                }
            )
        return results
