from __future__ import annotations

from rest_framework import serializers

from apps.authentication.models import Interest
from apps.authentication.serializers import InterestSerializer
from apps.volunteerprofile.models import VolunteerProfile


class VolunteerProfileSerializer(serializers.ModelSerializer):
    dob = serializers.DateField(source="user.dob", required=False)
    instagram_link = serializers.URLField(
        source="user.instagram_link", required=False, allow_null=True
    )
    whatsapp_link = serializers.URLField(
        source="user.whatsapp_link", required=False, allow_null=True
    )
    linkedin_link = serializers.URLField(
        source="user.linkedin_link", required=False, allow_null=True
    )
    facebook_link = serializers.URLField(
        source="user.facebook_link", required=False, allow_null=True
    )
    twitter_link = serializers.URLField(
        source="user.twitter_link", required=False, allow_null=True
    )

    socialMedia = serializers.SerializerMethodField()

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
        ]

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
                Interest.objects.get_or_create(name=name)[0] for name in normalized_names
            ]
            user.interests.set(interests)

        return instance
