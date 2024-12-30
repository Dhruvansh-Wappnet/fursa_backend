# from __future__ import annotations
from __future__ import annotations

from rest_framework import serializers

from .models import Volunteer
from .models import VolunteerRegistration
from apps.collaboration.models import Role
from apps.event.serializers import OpportunitySerializer
from apps.profile.constants import Gender

# from .models import Achievement


# class AchievementSerializer(serializers.ModelSerializer):
#     class Meta:
#         model = Achievement
#         fields = "__all__"


class VolunteerSerializer(serializers.ModelSerializer):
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


class VolunteerRegistrationSerializer(serializers.ModelSerializer):
    class Meta:
        model = VolunteerRegistration
        fields = ["id", "opportunity", "volunteer", "role", "created_at"]
        read_only_fields = ["created_at"]
