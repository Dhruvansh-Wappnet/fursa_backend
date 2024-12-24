from __future__ import annotations

from rest_framework import serializers

from .models import Organization
from apps.authentication.models import CustomUser as User


class UserBasicSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = [
            "first_name",
            "last_name",
            "dob",
            "email",
            "user_type",
        ]


class OrganizationSerializer(serializers.ModelSerializer):
    creator = UserBasicSerializer(read_only=True)  # To include the creator details

    class Meta:
        model = Organization
        fields = [
            "id",
            "name",
            "org_type",
            "creator",  # Include the creator's full details
            "about",
            "email",
            "website",
            "phone_number",
            "address",
            "country",
            "state",
            "city",
            "postal_code",
        ]
