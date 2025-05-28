from __future__ import annotations

from rest_framework import serializers

from apps.authentication.models import Interest
from apps.authentication.serializers import InterestSerializer
from apps.base.models import MasterChoice
from apps.base.serializers import MasterChoiceSerializer
from apps.volunteerprofile.models import Badge
from apps.volunteerprofile.models import VolunteerProfile
from apps.volunteerprofile.models import VolunteerStatistics


class VolunteerProfileSerializer(serializers.ModelSerializer):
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

    # badge_info = serializers.SerializerMethodField()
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
            # "badge_info",
            "statistics",
            "_interests",
            "interest_display",
            "dob",
            "email",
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
                from datetime import datetime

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

    # def get_badge_info(self, obj):
    #     if not obj.current_badge:
    #         return None

    #     badge_details = {
    #         "GOLD": {
    #             "color": "#FFD700",
    #             "icon": "gold-medal",
    #             "description": "Top performer with 100+ volunteer hours",
    #         },
    #         "SILVER": {
    #             "color": "#C0C0C0",
    #             "icon": "silver-medal",
    #             "description": "Outstanding volunteer with 50+ hours",
    #         },
    #         "BRONZE": {
    #             "color": "#CD7F32",
    #             "icon": "bronze-medal",
    #             "description": "Active volunteer with 20+ hours",
    #         },
    #     }

    #     return badge_details.get(obj.current_badge, None)

    def get_statistics(self, obj):
        return {
            "current_year": {
                "hours": obj.current_year_hours,
                "rank": obj.current_rank,
                # "badge": obj.current_badge,
            },
            "all_time": {
                "total_hours": obj.total_volunteer_hours,
                "total_opportunities": obj.total_opportunities,
                "total_certificates": obj.total_certificates,
                "opportunities_organized": obj.opportunities_organized,
            },
        }


class TopVolunteerSerializer(serializers.ModelSerializer):
    user_name = serializers.SerializerMethodField()
    user_profile_pic = serializers.SerializerMethodField()
    user_nickname = serializers.SerializerMethodField()
    badge_info = serializers.SerializerMethodField()
    rank = serializers.SerializerMethodField()

    class Meta:
        model = VolunteerStatistics
        fields = [
            "user_name",
            "user_profile_pic",
            "user_nickname",
            "volunteer_hours",
            "opportunities_participated",
            "opportunities_organized",
            "certificates_earned",
            "rank",
            "badge",
            "badge_info",
        ]

    def get_user_name(self, obj):
        return obj.user.get_full_name() or obj.user.email

    def get_user_profile_pic(self, obj):
        if hasattr(obj.user, "volunteer_profile") and obj.user.volunteer_profile.profile_pic:
            return obj.user.volunteer_profile.profile_pic.url
        return None

    def get_user_nickname(self, obj):
        if hasattr(obj.user, "volunteer_profile"):
            return obj.user.volunteer_profile.nickname
        return None

    def get_rank(self, obj):
        return getattr(obj, "computed_rank", obj.rank)

    def get_badge_info(self, obj):
        if not obj.badge:
            return None

        badge_details = {
            "GOLD": {
                "color": "#FFD700",
                "icon": "gold-medal",
                "description": "Top performer with 100+ volunteer hours",
            },
            "SILVER": {
                "color": "#C0C0C0",
                "icon": "silver-medal",
                "description": "Outstanding volunteer with 50+ hours",
            },
            "BRONZE": {
                "color": "#CD7F32",
                "icon": "bronze-medal",
                "description": "Active volunteer with 20+ hours",
            },
        }

        return badge_details.get(obj.badge, None)


class BadgeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Badge
        fields = ["id", "name", "description", "min_hours", "max_hours", "priority"]


class VolunteerStatisticsSerializer(serializers.ModelSerializer):
    user_details = serializers.SerializerMethodField()
    badge = BadgeSerializer(read_only=True)
    badge_details = serializers.SerializerMethodField()

    class Meta:
        model = VolunteerStatistics
        fields = [
            "id",
            "user_details",
            "year",
            "volunteer_hours",
            "opportunities_participated",
            "opportunities_organized",
            "certificates_earned",
            "badge",
            "badge_details",
            "rank",
        ]

    def get_user_details(self, obj):
        user = obj.user
        profile = getattr(user, "volunteer_profile", None) or getattr(
            user, "organization_profile", None
        )

        details = {
            "id": user.id,
            "email": user.email,
            "user_type": user.user_type,
            "profile_picture": None,
            "nickname": None,
        }

        if profile:
            # Check which type of profile image field is available (profile_picture or profile_pic)
            if hasattr(profile, "profile_picture") and profile.profile_picture:
                details["profile_picture"] = profile.profile_picture.url
            elif hasattr(profile, "profile_pic") and profile.profile_pic:
                details["profile_picture"] = profile.profile_pic.url

            details["nickname"] = profile.nickname if hasattr(profile, "nickname") else None

        return details

    def get_badge_details(self, obj):
        if not obj.badge:
            return None

        # Hard-coded badge details since they're not in the database
        badge_details = {
            "GOLD": {
                "color": "#FFD700",
                "icon": "gold-medal",
                "description": "Top performer with 100+ volunteer hours",
            },
            "SILVER": {
                "color": "#C0C0C0",
                "icon": "silver-medal",
                "description": "Outstanding volunteer with 50+ hours",
            },
            "BRONZE": {
                "color": "#CD7F32",
                "icon": "bronze-medal",
                "description": "Active volunteer with 20+ hours",
            },
        }

        # Use the badge name as the key if it exists in the mapping
        return badge_details.get(obj.badge.name, None)


class VolunteerStatsSummarySerializer(serializers.Serializer):
    total_hours = serializers.FloatField()
    total_opportunities = serializers.IntegerField()
    total_certificates = serializers.IntegerField()
    total_organized = serializers.IntegerField()
    yearly_stats = VolunteerStatisticsSerializer(many=True)
    top_volunteers = TopVolunteerSerializer(many=True)
