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
    feedback_rating_display = serializers.CharField(
        source="get_feedback_rating_display", read_only=True
    )

    class Meta:
        model = VolunteerRegistration
        fields = [
            "id",
            "opportunity",
            "volunteer",
            "role",
            "attendance",
            "attendance_time",
            "certificate",
            "is_certificate",
            "feedback_rating",
            "feedback_rating_display",
            "feedback_comment",
            "feedback_shared",
            "workshop",
            "created_at",
        ]
        read_only_fields = ["certificate", "is_certificate", "created_at"]

    def to_representation(self, instance):
        # This is an alternative method that will replace the numeric value
        # with the label in the feedback_rating field
        representation = super().to_representation(instance)

        # Only process if feedback_rating has a value
        if representation["feedback_rating"] is not None:
            representation["feedback_rating"] = {
                "value": representation["feedback_rating"],
                "label": instance.get_feedback_rating_display(),
            }
        return representation


class FeedbackSerializer(serializers.ModelSerializer):
    opportunity_id = serializers.IntegerField(write_only=True, required=False)
    workshop_id = serializers.IntegerField(write_only=True, required=False)

    class Meta:
        model = VolunteerRegistration
        fields = [
            "opportunity_id",
            "workshop_id",
            "feedback_rating",
            "feedback_comment",
            "feedback_shared",
        ]

    def validate(self, data):
        request = self.context["request"]

        # Check if the user has a volunteer_profile
        try:
            request_volunteer_id = request.user.volunteer_profile.id
        except AttributeError:
            raise serializers.ValidationError(
                "The logged-in user does not have a volunteer profile."
            )

        opportunity_id = data.get("opportunity_id")
        workshop_id = data.get("workshop_id")

        # Ensure either opportunity_id or workshop_id is provided, but not both
        if not opportunity_id and not workshop_id:
            raise serializers.ValidationError(
                "Either opportunity_id or workshop_id must be provided."
            )

        if opportunity_id and workshop_id:
            raise serializers.ValidationError(
                "Provide only one of opportunity_id or workshop_id."
            )

        # Ensure the VolunteerRegistration exists
        try:
            registration = VolunteerRegistration.objects.get(
                volunteer_id=request_volunteer_id,
                opportunity_id=opportunity_id if opportunity_id else None,
                workshop_id=workshop_id if workshop_id else None,
            )
            print("registration: ", registration)
        except VolunteerRegistration.DoesNotExist:
            raise serializers.ValidationError("No matching VolunteerRegistration found.")

        data["registration"] = registration
        return data

    def create(self, validated_data):
        registration = validated_data.pop("registration")
        registration.feedback_rating = validated_data.get("feedback_rating")
        registration.feedback_comment = validated_data.get("feedback_comment")
        registration.feedback_shared = validated_data.get("feedback_shared")
        registration.save()
        return registration


class RegistrationCheckSerializer(serializers.Serializer):
    workshop_id = serializers.IntegerField(required=False)
    opportunity_id = serializers.IntegerField(required=False)

    def validate(self, data):
        workshop_id = data.get("workshop_id")
        opportunity_id = data.get("opportunity_id")

        request = self.context["request"]

        # Check if the user has a volunteer_profile
        try:
            volunteer_id = request.user.volunteer_profile.id
        except AttributeError:
            raise serializers.ValidationError(
                "The logged-in user does not have a volunteer profile."
            )

        # Ensure either workshop_id or opportunity_id is provided, not both
        if not workshop_id and not opportunity_id:
            raise serializers.ValidationError(
                "Either workshop_id or opportunity_id must be provided."
            )
        if workshop_id and opportunity_id:
            raise serializers.ValidationError(
                "Provide only one of workshop_id or opportunity_id."
            )

        # Check if the volunteer is registered for the given event
        try:
            if workshop_id:
                registration = VolunteerRegistration.objects.get(
                    volunteer_id=volunteer_id, workshop_id=workshop_id
                )
            else:
                registration = VolunteerRegistration.objects.get(  # noqa
                    volunteer_id=volunteer_id, opportunity_id=opportunity_id
                )
        except VolunteerRegistration.DoesNotExist:
            raise serializers.ValidationError("You are not registered for this event.")

        return data
