from __future__ import annotations

from rest_framework import serializers

from apps.authentication.models import Interest
from apps.authentication.serializers import InterestSerializer
from apps.base.models import MasterChoice
from apps.base.serializers import MasterChoiceSerializer
from apps.volunteerprofile.models import VolunteerProfile


class VolunteerProfileSerializer(serializers.ModelSerializer):
    dob = serializers.DateField(source="user.dob", required=False)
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
        source="user.nationality", required=False
    )  # Add nationality

    socialMedia = serializers.SerializerMethodField()
    gender = serializers.PrimaryKeyRelatedField(
        queryset=MasterChoice.objects.filter(choice_type__name="gender"),
        source="_gender",
        write_only=True,
        required=False,
    )

    # Returns full gender details in the response
    gender_display = serializers.SerializerMethodField()

    # For response: Nested InterestSerializer (id + name)
    interests = InterestSerializer(source="user.interests", many=True, read_only=True)

    # For request: Accepts only a list of interest names
    interest_names = serializers.ListField(
        child=serializers.CharField(), write_only=True, required=False
    )

    is_public = serializers.BooleanField(required=False)
    is_verified = serializers.BooleanField(required=False)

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
            "dob",
            "instagram_link",
            "whatsapp_link",
            "linkedin_link",
            "facebook_link",
            "twitter_link",
            "socialMedia",  # For response
            "user",  # For request (with ID & name)"
            "interests",  # For response (with ID & name)
            "interest_names",  # For request (only names)
            "nationality",  # Add nationality
        ]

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
        interest_names = validated_data.pop(
            "interest_names", None
        )  # Get interest names from request

        # Update VolunteerProfile fields
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()

        # Update User fields
        user = instance.user
        for attr, value in user_data.items():
            setattr(user, attr, value)
        user.save()

        # Normalize and update interests
        if interest_names is not None:
            normalized_names = [
                name.strip().lower() for name in interest_names
            ]  # Convert to lowercase
            interests = [
                Interest.objects.get_or_create(name_en=name, name_ar=name)[0]
                for name in normalized_names
            ]
            user.interests.set(interests)

        return instance
