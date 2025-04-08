from __future__ import annotations

from django.core.exceptions import ObjectDoesNotExist
from googletrans import Translator
from rest_framework import serializers

from .models import Event
from .models import EventImage
from .models import EventSponsorImage
from apps.authentication.models import Interest
from apps.authentication.serializers import InterestSerializer
from apps.opportunity.constants import LanguageChoices
from apps.organizationprofile.models import OrganizationProfile

translator = Translator()


def translate_event_data(data, source_lang="en"):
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


def translate_interest_name(name, source_lang="en", target_lang="ar"):
    if source_lang == LanguageChoices.ENGLISH:
        return translator.translate(name, src="en", dest="ar").text
    return translator.translate(name, src="ar", dest="en").text


class EventImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = EventImage
        fields = ["id", "image"]


class EventSponsorImageSerializer(serializers.ModelSerializer):
    organization = serializers.PrimaryKeyRelatedField(
        queryset=OrganizationProfile.objects.all(), allow_null=True
    )

    class Meta:
        model = EventSponsorImage
        fields = ["id", "image", "organization", "position"]


class EventSerializer(serializers.ModelSerializer):
    event_images = EventImageSerializer(many=True, read_only=True)
    event_sponsor_images = EventSponsorImageSerializer(many=True, read_only=True)
    interests = InterestSerializer(many=True, read_only=True)
    created_by = serializers.PrimaryKeyRelatedField(
        queryset=OrganizationProfile.objects.all(), required=False  # Set by view
    )
    license_image = serializers.ImageField(allow_null=True, required=False)
    interest_names = serializers.ListField(
        child=serializers.CharField(), write_only=True, required=False
    )

    class Meta:
        model = Event
        fields = [
            "id",
            "title_en",
            "title_ar",
            "event_type",
            "due_date",
            "start_date",
            "end_date",
            "start_time",
            "end_time",
            "registration_required",
            "participants_needed",
            "paid_registration",
            "registration_fee",
            "latitude",
            "longitude",
            "description_en",
            "description_ar",
            "interests",
            "interest_names",
            "created_by",
            "license_image",
            "event_images",
            "event_sponsor_images",
        ]

    def validate(self, data):
        if not data.get("title_en") and not data.get("title_ar"):
            instance = self.instance
            if instance and not (instance.title_en or instance.title_ar):
                raise serializers.ValidationError({"title": "At least one title is required."})
            if not instance:
                raise serializers.ValidationError({"title": "At least one title is required."})

        start_date = data.get("start_date")
        end_date = data.get("end_date")
        if start_date and end_date and start_date >= end_date:
            raise serializers.ValidationError(
                {"end_date": "End date must be after start date."}
            )

        request = self.context["request"]
        for key in request.FILES:
            if key.startswith("event_sponsor_images_"):
                idx = key.split("_")[-1]
                organization_id = request.POST.get(f"sponsor_images_organization_{idx}")
                if organization_id:
                    try:
                        OrganizationProfile.objects.get(id=organization_id)
                    except ObjectDoesNotExist:
                        raise serializers.ValidationError(
                            {
                                f"sponsor_images_organization_{idx}": f"Invalid organization ID: {organization_id}"
                            }
                        )
        return data

    def create(self, validated_data):
        interest_names = validated_data.pop("interest_names", [])
        source_lang = validated_data.get("source_language", "en")
        translated_data = translate_event_data(validated_data, source_lang)

        # Create the event with all validated data, including created_by
        event = Event.objects.create(**translated_data)

        # Handle interests from interest_names
        if interest_names:
            interests = []
            input_lang = source_lang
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
            event.interests.set(interests)

        # Handle event images and sponsor images
        request = self.context["request"]
        for key in request.FILES:
            if key.startswith("event_images_"):
                idx = key.split("_")[-1]
                event_image = EventImage.objects.create(  # noqa
                    event=event, image=request.FILES[key]
                )  # noqa
            elif key.startswith("event_sponsor_images_"):
                idx = key.split("_")[-1]
                organization_id = request.POST.get(f"event_sponsor_images_organization_{idx}")
                position = request.POST.get(f"event_sponsor_images_position_{idx}")
                sponsor_image = EventSponsorImage.objects.create(  # noqa
                    event=event,
                    image=request.FILES[key],
                    organization=OrganizationProfile.objects.get(id=organization_id)
                    if organization_id
                    else None,
                    position=int(position) if position else None,
                )

        # Refresh the event to include related fields in the response
        event.refresh_from_db()
        return event

    def update(self, instance, validated_data):
        interest_names = validated_data.pop("interest_names", None)
        source_lang = validated_data.get("source_language", "en")
        translated_data = translate_event_data(validated_data, source_lang)

        for attr, value in translated_data.items():
            setattr(instance, attr, value)
        instance.save()

        if interest_names is not None:
            interests = []
            input_lang = source_lang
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

        request = self.context["request"]
        if any(key.startswith("event_images_") for key in request.FILES):
            instance.event_images.all().delete()
            for key in request.FILES:
                if key.startswith("event_images_"):
                    idx = key.split("_")[-1]
                    EventImage.objects.create(event=instance, image=request.FILES[key])

        if any(key.startswith("event_sponsor_images_") for key in request.FILES):
            instance.event_sponsor_images.all().delete()
            for key in request.FILES:
                if key.startswith("event_sponsor_images_"):
                    idx = key.split("_")[-1]
                    organization_id = request.POST.get(
                        f"event_sponsor_images_organization_{idx}"
                    )
                    position = request.POST.get(f"event_sponsor_images_position_{idx}")
                    EventSponsorImage.objects.create(
                        event=instance,
                        image=request.FILES[key],
                        organization=OrganizationProfile.objects.get(id=organization_id)
                        if organization_id
                        else None,
                        position=int(position) if position else None,
                    )

        instance.refresh_from_db()
        return instance
