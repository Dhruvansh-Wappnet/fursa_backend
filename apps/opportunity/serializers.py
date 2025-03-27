from __future__ import annotations

import uuid

from django.core.exceptions import ObjectDoesNotExist
from googletrans import Translator
from rest_framework import serializers

from .models import Interest
from .models import LearnServeOpportunity
from .models import OpportunityImage
from .models import OpportunitySponsorImage
from .models import VolunteerOpportunity
from apps.authentication.models import UserTypeApproval
from apps.authentication.serializers import InterestSerializer
from apps.opportunity.constants import LanguageChoices
from apps.organizationprofile.constants import OrganizationStatusChoices
from apps.organizationprofile.models import OrganizationProfile

translator = Translator()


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
    if source == LanguageChoices.ENGLISH:
        translated_data["title_ar"] = (
            translator.translate(title_source, src=source, dest=target).text
            if title_source
            else None
        )
        translated_data["description_ar"] = (
            translator.translate(desc_source, src=source, dest=target).text
            if desc_source
            else None
        )
    else:
        translated_data["title_en"] = (
            translator.translate(title_source, src=source, dest=target).text
            if title_source
            else None
        )
        translated_data["description_en"] = (
            translator.translate(desc_source, src=source, dest=target).text
            if desc_source
            else None
        )
    return translated_data


# Translation helper for interest names
def translate_interest_name(name, source_lang="en", target_lang="ar"):
    if source_lang == LanguageChoices.ENGLISH:
        return translator.translate(name, src="en", dest="ar").text
    return translator.translate(name, src="ar", dest="en").text


class OpportunityImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = OpportunityImage
        fields = ["id", "image", "is_after_completed"]


class OpportunitySponsorImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = OpportunitySponsorImage
        fields = ["id", "image", "organization", "position"]


class VolunteerOpportunitySerializer(serializers.ModelSerializer):
    opportunity_images = OpportunityImageSerializer(many=True, read_only=True)
    opportunity_sponsor_images = OpportunitySponsorImageSerializer(many=True, read_only=True)
    interests = InterestSerializer(many=True, read_only=True)
    interest_names = serializers.ListField(
        child=serializers.CharField(), write_only=True, required=False
    )
    license_image = serializers.ImageField(required=False, allow_null=True)
    user_type = serializers.CharField(source="created_by.user_type", read_only=True)
    registration_link = serializers.URLField(source="generated_link", read_only=True)

    class Meta:
        model = VolunteerOpportunity
        fields = [
            "id",
            "approval_status",
            "title_en",
            "title_ar",
            "description_en",
            "description_ar",
            "due_date",
            "start_date",
            "end_date",
            "participants_needed",
            "age",
            "start_time",
            "end_time",
            "latitude",
            "longitude",
            "link",
            "is_calendar",
            "primary_language",
            "volunteer_hours_per_day",
            "gender",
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
            "opportunity_status",
        ]
        read_only_fields = [
            "id",
            "created_by",
            "created_at",
            "updated_at",
            "interests",
            "user_type",
            "registration_link",
        ]

    def validate(self, data):
        # Ensure at least one title is provided
        if not data.get("title_en") and not data.get("title_ar"):
            instance = self.instance
            if instance and not (instance.title_en or instance.title_ar):
                raise serializers.ValidationError({"title": "At least one title is required."})
            if not instance:
                raise serializers.ValidationError({"title": "At least one title is required."})

        if "primary_language" not in data:
            raise serializers.ValidationError({"primary_language": "This field is required."})

        # Validate date range
        start_date = data.get("start_date")
        end_date = data.get("end_date")
        if start_date and end_date and start_date >= end_date:
            raise serializers.ValidationError(
                {"end_date": "End date must be after start date."}
            )

        # Validate sponsor image organization IDs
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
                                f"opportunity_sponsor_images_organization_{idx}": f"Invalid organization ID: {organization_id}"
                            }
                        )
        return data

    def create(self, validated_data):
        interest_names = validated_data.pop("interest_names", [])
        validated_data = translate_opportunity_data(validated_data)
        validated_data["created_by"] = self.context["request"].user

        # Create the opportunity instance
        opportunity = VolunteerOpportunity.objects.create(**validated_data)

        user_approval = UserTypeApproval.objects.filter(
            user_type=opportunity.created_by.user_type
        ).first()
        if not user_approval.requires_approval:
            opportunity.approval_status = OrganizationStatusChoices.APPROVED
            opportunity.save()

        # Generate registration link for private org opportunities
        request = self.context["request"]
        if opportunity.created_by.user_type == "organization" and not opportunity.is_public:
            org_profile = getattr(opportunity.created_by, "organizer_profile", None)
            if not org_profile:
                raise serializers.ValidationError(
                    {
                        "created_by": "User must have an associated OrganizationProfile for private opportunities."
                    }
                )

            session_key = f"registration_token_{opportunity.id}"
            token = request.session.get(session_key) or str(uuid.uuid4())
            request.session[session_key] = token
            base_url = request.build_absolute_uri("/")[:-1]
            registration_link = f"{base_url}/volunteer/register/{opportunity.id}/{token}/?org_id={org_profile.id}"
            opportunity.generated_link = registration_link

            opportunity.save()

        # Handle interests
        if interest_names:
            interests = []
            input_lang = validated_data["primary_language"]
            for name in interest_names:
                normalized_name = name.strip().lower()
                if input_lang == "en":
                    name_en = normalized_name
                    name_ar = translate_interest_name(normalized_name, "en", "ar")
                else:
                    name_ar = normalized_name
                    name_en = translate_interest_name(normalized_name, "ar", "en")
                interest, _ = Interest.objects.get_or_create(
                    name_en=name_en, defaults={"name_ar": name_ar}
                )
                interests.append(interest)
            opportunity.interests.set(interests)

        # Handle file uploads
        request = self.context["request"]
        for key in request.FILES:
            if key.startswith("opportunity_images_"):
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
            elif key.startswith("opportunity_sponsor_images_"):
                idx = key.split("_")[-1]
                organization_id = request.POST.get(
                    f"opportunity_sponsor_images_organization_{idx}"
                )
                position = request.POST.get(f"opportunity_sponsor_images_position_{idx}")
                OpportunitySponsorImage.objects.create(
                    volunteer_opportunity=opportunity,
                    image=request.FILES[key],
                    organization=OrganizationProfile.objects.get(id=organization_id)
                    if organization_id
                    else None,
                    position=int(position) if position else None,
                )

        return opportunity

    def update(self, instance, validated_data):
        interest_names = validated_data.pop("interest_names", None)
        retranslate = (
            self.context["request"].query_params.get("retranslate", "false").lower() == "true"
        )

        if retranslate:
            validated_data = translate_opportunity_data(
                validated_data, source_lang=instance.primary_language
            )

        for attr, value in validated_data.items():
            setattr(instance, attr, value)

        # Regenerate registration link if needed
        request = self.context["request"]
        if instance.created_by.user_type == "organization" and not instance.is_public:
            org_profile = getattr(instance.created_by, "organizer_profile", None)
            if not org_profile:
                raise serializers.ValidationError(
                    {
                        "created_by": "User must have an associated OrganizationProfile for private opportunities."
                    }
                )
            session_key = f"registration_token_{instance.id}"
            token = request.session.get(session_key, str(uuid.uuid4()))
            request.session[session_key] = token
            base_url = request.build_absolute_uri("/")[:-1]
            instance.generated_link = (
                f"{base_url}/volunteer/register/{instance.id}/{token}/?org_id={org_profile.id}"
            )

        instance.save()

        # Update interests if provided
        if interest_names is not None:
            interests = []
            input_lang = instance.primary_language
            for name in interest_names:
                normalized_name = name.strip().lower()
                if input_lang == "en":
                    name_en = normalized_name
                    name_ar = translate_interest_name(normalized_name, "en", "ar")
                else:
                    name_ar = normalized_name
                    name_en = translate_interest_name(normalized_name, "ar", "en")
                interest, _ = Interest.objects.get_or_create(
                    name_en=name_en, defaults={"name_ar": name_ar}
                )
                interests.append(interest)
            instance.interests.set(interests)

        # Handle file updates
        request = self.context["request"]
        if any(key.startswith("opportunity_images_") for key in request.FILES):
            instance.opportunity_images.all().delete()
            for key in request.FILES:
                if key.startswith("opportunity_images_"):
                    idx = key.split("_")[-1]
                    is_after_completed = (
                        request.POST.get(
                            f"opportunity_images_is_after_completed_{idx}", "false"
                        ).lower()
                        == "true"
                    )
                    OpportunityImage.objects.create(
                        volunteer_opportunity=instance,
                        image=request.FILES[key],
                        is_after_completed=is_after_completed,
                    )

        if any(key.startswith("opportunity_sponsor_images_") for key in request.FILES):
            instance.opportunity_sponsor_images.all().delete()
            for key in request.FILES:
                if key.startswith("opportunity_sponsor_images_"):
                    idx = key.split("_")[-1]
                    organization_id = request.POST.get(
                        f"opportunity_sponsor_images_organization_{idx}"
                    )
                    position = request.POST.get(f"opportunity_sponsor_images_position_{idx}")
                    OpportunitySponsorImage.objects.create(
                        volunteer_opportunity=instance,
                        image=request.FILES[key],
                        organization=OrganizationProfile.objects.get(id=organization_id)
                        if organization_id
                        else None,
                        position=int(position) if position else None,
                    )

        return instance


def translate_opportunity_data_(data, source_lang=None):
    if source_lang is None:
        source_lang = data.get("primary_language", LanguageChoices.ENGLISH)

    if source_lang == LanguageChoices.ENGLISH:
        source, target = "en", "ar"
        title_source = data.get("title_en")
        desc_source = data.get("description_en")
    else:
        source, target = "ar", "en"
        title_source = data.get("title_ar")
        desc_source = data.get("description_ar")

    translated_data = data.copy()
    if source == LanguageChoices.ENGLISH:
        translated_data["title_ar"] = (
            translator.translate(title_source, src=source, dest=target).text
            if title_source
            else None
        )
        translated_data["description_ar"] = (
            translator.translate(desc_source, src=source, dest=target).text
            if desc_source
            else None
        )
    else:
        translated_data["title_en"] = (
            translator.translate(title_source, src=source, dest=target).text
            if title_source
            else None
        )
        translated_data["description_en"] = (
            translator.translate(desc_source, src=source, dest=target).text
            if desc_source
            else None
        )

    return translated_data


def translate_interest_name_(name, source_lang="en"):
    if source_lang == "en":
        return translator.translate(name, src="en", dest="ar").text
    return translator.translate(name, src="ar", dest="en").text


class LearnServeOpportunitySerializer(serializers.ModelSerializer):
    opportunity_images = OpportunityImageSerializer(many=True, read_only=True)
    opportunity_sponsor_images = OpportunitySponsorImageSerializer(many=True, read_only=True)
    interests = InterestSerializer(many=True, read_only=True)
    interest_names = serializers.ListField(
        child=serializers.CharField(), write_only=True, required=False
    )

    class Meta:
        model = LearnServeOpportunity
        fields = [
            "id",
            "approval_status",
            "title_en",
            "title_ar",
            "description_en",
            "description_ar",
            "due_date",
            "start_date",
            "end_date",
            "participants_needed",
            "age",
            "start_time",
            "end_time",
            "latitude",
            "longitude",
            "link",
            "is_calendar",
            "primary_language",
            "created_by",
            "learning_type",
            "format",
            "certificate_type",
            "interests",
            "interest_names",
            "opportunity_images",
            "opportunity_sponsor_images",
        ]
        read_only_fields = ["id", "created_by", "interests"]

    def validate(self, data):
        self._validate_titles(data)
        self._validate_dates(data)
        self._validate_organization_ids()
        return data

    def _validate_titles(self, data):
        if not data.get("title_en") and not data.get("title_ar"):
            instance = self.instance
            if instance and not (instance.title_en or instance.title_ar):
                raise serializers.ValidationError({"title": "At least one title is required."})
            if not instance:
                raise serializers.ValidationError({"title": "At least one title is required."})

    def _validate_dates(self, data):
        start_date = data.get("start_date")
        end_date = data.get("end_date")
        if start_date and end_date and start_date >= end_date:
            raise serializers.ValidationError(
                {"end_date": "End date must be after start date."}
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
                    self._check_organization_exists(organization_id, idx)

    def _check_organization_exists(self, organization_id, idx):
        try:
            OrganizationProfile.objects.get(id=organization_id)
        except ObjectDoesNotExist:
            raise serializers.ValidationError(
                {
                    f"opportunity_sponsor_images_organization_{idx}": f"OrganizationProfile with id {organization_id} does not exist."
                }
            )

    def create(self, validated_data):
        interest_names = validated_data.pop("interest_names", [])
        print("interest_names: ", interest_names)

        # Take primary_language directly from payload, default to ENGLISH if not provided
        validated_data["primary_language"] = validated_data.get(
            "primary_language", LanguageChoices.ENGLISH
        )

        validated_data = translate_opportunity_data_(validated_data)
        validated_data["created_by"] = self.context["request"].user

        opportunity = LearnServeOpportunity.objects.create(**validated_data)

        # Handle interests
        if interest_names:
            self._handle_interests(
                opportunity, interest_names, validated_data["primary_language"]
            )

        # Handle opportunity images from request.FILES
        self._handle_opportunity_images(opportunity)

        return opportunity

    def _handle_interests(self, opportunity, interest_names, input_lang):
        interests = []
        for name in interest_names:
            normalized_name = name.strip().lower()
            if input_lang == LanguageChoices.ENGLISH:
                name_en = normalized_name
                name_ar = translate_interest_name_(normalized_name, "en")
            else:
                name_ar = normalized_name
                name_en = translate_interest_name_(normalized_name, "ar")
            interest, _ = Interest.objects.get_or_create(
                name_en=name_en, defaults={"name_ar": name_ar}
            )
            interests.append(interest)
        opportunity.interests.set(interests)

    def _handle_opportunity_images(self, opportunity):
        request = self.context["request"]
        for key in request.FILES:
            if key.startswith("opportunity_images_"):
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
            elif key.startswith("opportunity_sponsor_images_"):
                idx = key.split("_")[-1]
                organization_id = request.POST.get(
                    f"opportunity_sponsor_images_organization_{idx}"
                )
                position = request.POST.get(f"opportunity_sponsor_images_position_{idx}")
                OpportunitySponsorImage.objects.create(
                    learn_serve_opportunity=opportunity,
                    image=request.FILES[key],
                    organization=OrganizationProfile.objects.get(id=organization_id)
                    if organization_id
                    else None,
                    position=int(position) if position else None,
                )

    def update(self, instance, validated_data):
        interest_names = validated_data.pop("interest_names", None)
        retranslate = (
            self.context["request"].query_params.get("retranslate", "false").lower() == "true"
        )

        if retranslate:
            validated_data = translate_opportunity_data_(
                validated_data, source_lang=instance.primary_language
            )

        self._update_instance_fields(instance, validated_data)
        self._update_interests(instance, interest_names)
        self._handle_opportunity_images_update(instance)
        self._handle_sponsor_images_update(instance)

        return instance

    def _update_instance_fields(self, instance, validated_data):
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()

    def _update_interests(self, instance, interest_names):
        if interest_names is not None:
            interests = []
            input_lang = instance.primary_language
            for name in interest_names:
                normalized_name = name.strip().lower()
                if input_lang == LanguageChoices.ENGLISH:
                    name_en = normalized_name
                    name_ar = translate_interest_name(normalized_name, "en")
                else:
                    name_ar = normalized_name
                    name_en = translate_interest_name(normalized_name, "ar")
                interest, _ = Interest.objects.get_or_create(
                    name_en=name_en, defaults={"name_ar": name_ar}
                )
                interests.append(interest)
            instance.interests.set(interests)

    def _handle_opportunity_images_update(self, instance):
        request = self.context["request"]
        if any(key.startswith("opportunity_images_") for key in request.FILES):
            instance.opportunity_images.all().delete()
            for key in request.FILES:
                if key.startswith("opportunity_images_"):
                    idx = key.split("_")[-1]
                    is_after_completed = (
                        request.POST.get(
                            f"opportunity_images_is_after_completed_{idx}", "false"
                        ).lower()
                        == "true"
                    )
                    OpportunityImage.objects.create(
                        learn_serve_opportunity=instance,
                        image=request.FILES[key],
                        is_after_completed=is_after_completed,
                    )

    def _handle_sponsor_images_update(self, instance):
        request = self.context["request"]
        if any(key.startswith("opportunity_sponsor_images_") for key in request.FILES):
            instance.opportunity_sponsor_images.all().delete()
            for key in request.FILES:
                if key.startswith("opportunity_sponsor_images_"):
                    idx = key.split("_")[-1]
                    organization_id = request.POST.get(
                        f"opportunity_sponsor_images_organization_{idx}"
                    )
                    position = request.POST.get(f"opportunity_sponsor_images_position_{idx}")
                    OpportunitySponsorImage.objects.create(
                        learn_serve_opportunity=instance,
                        image=request.FILES[key],
                        organization=OrganizationProfile.objects.get(id=organization_id)
                        if organization_id
                        else None,
                        position=int(position) if position else None,
                    )

    def to_representation(self, instance):
        # Simply return the default representation without overriding title and description
        representation = super().to_representation(instance)
        return representation
