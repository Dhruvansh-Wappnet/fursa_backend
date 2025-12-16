from __future__ import annotations

from rest_framework import serializers

from apps.authentication.constants import UserType
from apps.authentication.models import CustomUser
from apps.base.models import BannerImage
from apps.base.models import MasterChoice


class MasterChoiceSerializer(serializers.ModelSerializer):
    choice_type = serializers.CharField(source="choice_type.name")

    class Meta:
        model = MasterChoice
        fields = ["id", "choice_type", "value_en", "value_ar"]


class PlatformStatisticsSerializer(serializers.Serializer):
    """
    Serializer for platform statistics.
    """

    volunteer_count = serializers.SerializerMethodField()
    volunteer_team_count = serializers.SerializerMethodField()
    organization_count = serializers.SerializerMethodField()

    def get_volunteer_count(self, obj):
        # Count of users with user_type = volunteer
        return CustomUser.objects.filter(
            user_type=UserType.VOLUNTEERS, is_deleted=False
        ).count()

    def get_volunteer_team_count(self, obj):
        # Count of volunteer teams: user_type = organization and _organizer_type = volunteer_team
        volunteer_team_type = MasterChoice.objects.filter(
            choice_type__name="org_type", value_en="Volunteer Team"
        ).first()

        if volunteer_team_type:
            return CustomUser.objects.filter(
                user_type=UserType.ORGANIZATIONS,
                is_deleted=False,
                organizer_profile___organizer_type=volunteer_team_type,
            ).count()
        return 0

    def get_organization_count(self, obj):
        # Count of organizations: user_type = organization and _organizer_type is not volunteer_team
        volunteer_team_type = MasterChoice.objects.filter(
            choice_type__name="org_type", value_en="Volunteer Team"
        ).first()

        organizations = CustomUser.objects.filter(
            user_type=UserType.ORGANIZATIONS, is_deleted=False
        )

        if volunteer_team_type:
            organizations = organizations.exclude(
                organizer_profile___organizer_type=volunteer_team_type
            )

        return organizations.count()


class BannerImageSerializer(serializers.ModelSerializer):
    """
    Serializer for BannerImage model.
    """

    class Meta:
        model = BannerImage
        fields = ["id", "name", "image", "banner_url", "created_at"]


class BannerImageWithStatsResponseSerializer(serializers.Serializer):
    """
    Serializer that combines banner images with platform statistics.
    """

    banner_images = BannerImageSerializer(many=True)
    statistics = PlatformStatisticsSerializer()


class UserRoleLicenseRequirementSerializer(serializers.Serializer):
    """
    Serializer for checking if license image is required for a user role.
    """

    license_required = serializers.BooleanField(
        help_text="Indicates whether a license image is required for this user's role when creating opportunities."
    )
    user_role_display = serializers.CharField(
        help_text="Display name of the user's role (Volunteer, Organization, or Volunteer Team)."
    )
