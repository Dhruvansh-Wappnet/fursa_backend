from __future__ import annotations

from rest_framework import serializers

from .models import Organization
from .models import Task
from .models import Team
from .models import TeamMember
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
    creator = UserBasicSerializer(
        read_only=True, required=False
    )  # To include the creator details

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


class TeamSerializer(serializers.ModelSerializer):
    organization = OrganizationSerializer(read_only=True)
    organization_id = serializers.PrimaryKeyRelatedField(
        queryset=Organization.objects.all(), source="organization", write_only=True
    )
    leader = UserBasicSerializer(read_only=True)
    leader_id = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(), source="leader", write_only=True
    )

    class Meta:
        model = Team
        fields = [
            "id",
            "name",
            "organization",
            "organization_id",
            "leader",
            "leader_id",
            "description",
        ]


class TeamMemberSerializer(serializers.ModelSerializer):
    user = UserBasicSerializer(read_only=True)
    user_id = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(), source="user", write_only=True
    )
    team = TeamSerializer(read_only=True)
    team_id = serializers.PrimaryKeyRelatedField(
        queryset=Team.objects.all(), source="team", write_only=True
    )

    class Meta:
        model = TeamMember
        fields = ["id", "team", "team_id", "user", "user_id", "role"]


class TaskSerializer(serializers.ModelSerializer):
    class Meta:
        model = Task
        fields = [
            "id",
            "title",
            "description",
            "due_date",
            "status",
            "priority",
            "assignee",
            "team",
            "created_by",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["created_by", "created_at", "updated_at"]

    def create(self, validated_data):
        validated_data["created_by"] = self.context["request"].user
        return super().create(validated_data)
