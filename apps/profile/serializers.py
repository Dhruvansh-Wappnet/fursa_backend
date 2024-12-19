from __future__ import annotations

from rest_framework import serializers

from .models import Achievement
from .models import Interest
from .models import Skill
from .models import Volunteer


class AchievementSerializer(serializers.ModelSerializer):
    class Meta:
        model = Achievement
        fields = "__all__"


class SkillSerializer(serializers.ModelSerializer):
    class Meta:
        model = Skill
        fields = "__all__"


class InterestSerializer(serializers.ModelSerializer):
    class Meta:
        model = Interest
        fields = "__all__"


class VolunteerSerializer(serializers.ModelSerializer):
    achievements = serializers.PrimaryKeyRelatedField(
        queryset=Achievement.objects.all(), many=True, required=False
    )
    skills = serializers.PrimaryKeyRelatedField(
        queryset=Skill.objects.all(), many=True, required=False
    )
    interests = serializers.PrimaryKeyRelatedField(
        queryset=Interest.objects.all(), many=True, required=False
    )
    profile_picture = serializers.ImageField(source="user.profile_picture", required=False)
    bio = serializers.CharField(source="user.bio", required=False)

    def to_representation(self, instance):
        """
        Customize the representation of the response to include detailed information
        while still allowing only IDs in the request body.
        """
        representation = super().to_representation(instance)
        representation["achievements"] = AchievementSerializer(
            instance.achievements.all(), many=True
        ).data
        representation["skills"] = SkillSerializer(instance.skills.all(), many=True).data
        representation["interests"] = InterestSerializer(
            instance.interests.all(), many=True
        ).data
        return representation

    class Meta:
        model = Volunteer
        fields = [
            "id",
            "user",
            "volunteer_role",
            "total_volunteer_hours",
            "completed_workshops",
            "achievements",
            "skills",
            "interests",
            "profile_picture",
            "bio",
        ]
        read_only_fields = ["profile_picture", "user", "volunteer_role"]
