# from __future__ import annotations
from __future__ import annotations

from rest_framework import serializers

from .models import Volunteer
from .models import VolunteerRegistration
from apps.collaboration.serializers import UserBasicSerializer


class VolunteerSerializer(serializers.ModelSerializer):
    # profile_picture = serializers.ImageField(
    #     source="user.profile_picture", required=False
    # )
    bio = serializers.CharField(source="user.bio", required=False)
    user = UserBasicSerializer(read_only=True, required=False)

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
            # "profile_picture",
            "bio",
            "nickname",
            "fursa_badge",
            "gender",
            "occupation",
            "experience_field",
            "causes",
            "health_concerns",
            "qr_code",
        ]
        read_only_fields = ["profile_picture", "user", "volunteer_role"]

    def validate_total_volunteer_hours(self, value):
        if value < 0:
            raise serializers.ValidationError("Volunteer hours cannot be negative.")
        return value


class VolunteerRegistrationSerializer(serializers.ModelSerializer):
    class Meta:
        model = VolunteerRegistration
        fields = [
            "id",
            "opportunity",
            "volunteer",
            "role",
            "attendance",
            "attendance_time",
            "workshop",
            "created_at",
        ]
        read_only_fields = ["created_at"]
