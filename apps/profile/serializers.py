from __future__ import annotations

from rest_framework import serializers

from .models import Achievement
from .models import Interest
from .models import Skill
from .models import Volunteer
from apps.profile.constants import Gender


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
    nickname = serializers.CharField(required=False)
    fursa_badge = serializers.CharField(required=False)
    gender = serializers.ChoiceField(choices=Gender.choices, required=False)
    occupation = serializers.CharField(required=False)
    experience_field = serializers.CharField(required=False)
    causes = serializers.CharField(required=False)
    health_concerns = serializers.CharField(required=False)
    total_volunteer_hours = serializers.FloatField(required=False)
    attended_workshops = serializers.IntegerField(required=False)
    total_opportunities_participated = serializers.IntegerField(required=False)
    total_offered_services = serializers.IntegerField(required=False)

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
            "attended_workshops",
            "total_opportunities_participated",
            "total_offered_services",
            "achievements",
            "skills",
            "interests",
            "profile_picture",
            "bio",
            "nickname",
            "fursa_badge",
            "gender",
            "occupation",
            "experience_field",
            "causes",
            "health_concerns",
        ]
        read_only_fields = ["profile_picture", "user", "volunteer_role"]
