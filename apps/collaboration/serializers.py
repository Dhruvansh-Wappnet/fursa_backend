from __future__ import annotations

from rest_framework import serializers

from .models import Organization
from .models import Role
from .models import Task
from apps.authentication.models import CustomUser as User


class UserBasicSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = [
            "id",
            "first_name",
            "last_name",
            "dob",
            "email",
            "user_type",
            "profile_picture",
        ]


class OrganizationSerializer(serializers.ModelSerializer):
    creator = UserBasicSerializer(read_only=True, required=False)

    class Meta:
        model = Organization
        fields = [
            "id",
            "name",
            "org_type",
            "creator",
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


class RoleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Role
        fields = [
            "id",
            "name",
            "instructions",
            "whatsapp_number",
            "whatsapp_group_link",
        ]


class TaskSerializer(serializers.ModelSerializer):
    roles = serializers.StringRelatedField(many=True, required=False)

    class Meta:
        model = Task
        fields = [
            "id",
            "title",
            "description",
            "deadline",
            "task_status",
            "task_priority",
            "roles",
        ]
