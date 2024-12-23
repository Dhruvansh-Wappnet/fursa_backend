# serializers.py
from __future__ import annotations

from rest_framework import serializers

from .models import Application
from .models import Event
from .models import Image
from .models import Interest
from .models import Opportunity
from .models import Skill
from apps.collaboration.serializers import OrganizationSerializer
from apps.profile.models import Volunteer
from apps.profile.serializers import InterestSerializer
from apps.profile.serializers import SkillSerializer


class OpportunitySerializer(serializers.ModelSerializer):
    skills_required = serializers.PrimaryKeyRelatedField(
        queryset=Skill.objects.all(), many=True, required=False
    )
    interests_required = serializers.PrimaryKeyRelatedField(
        queryset=Interest.objects.all(), many=True, required=False
    )

    class Meta:
        model = Opportunity
        fields = [
            "id",
            "event",
            "organizer",
            "skills_required",
            "interests_required",
            "instructions",
            "pre_plan",
        ]

    def to_representation(self, instance):
        # Get the default representation
        representation = super().to_representation(instance)

        event = instance.event
        representation["event"] = EventSerializer(event).data

        # Add full Organizer details
        organizer = instance.organizer
        representation["organizer"] = OrganizationSerializer(organizer).data
        representation["skills_required"] = SkillSerializer(
            instance.skills_required.all(), many=True
        ).data
        representation["interests_required"] = InterestSerializer(
            instance.interests_required.all(), many=True
        ).data

        return representation


class ImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = Image
        fields = ["id", "image"]


class EventSerializer(serializers.ModelSerializer):
    images = ImageSerializer(many=True, required=False)

    class Meta:
        model = Event
        fields = "__all__"
        read_only_fields = ["is_deleted", "deleted_at"]

    def create(self, validated_data):
        images_data = validated_data.pop("images", [])
        event = Event.objects.create(**validated_data)

        # Save images associated with the event
        for image_data in images_data:
            Image.objects.create(event=event, **image_data)

        return event

    def update(self, instance, validated_data):
        images_data = validated_data.pop("images", None)

        # Update the event instance fields
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()

        # Update the images only if provided in the request
        if images_data:
            for image_data in images_data:
                image_id = image_data.get("id")
                if image_id:
                    # Update existing image
                    image = Image.objects.filter(id=image_id, event=instance).first()
                    if image:
                        for key, value in image_data.items():
                            setattr(image, key, value)
                        image.save()
                else:
                    # Create new image
                    Image.objects.create(event=instance, **image_data)

        return instance


class ApplicationSerializer(serializers.ModelSerializer):
    volunteer = serializers.PrimaryKeyRelatedField(queryset=Volunteer.objects.all())
    event = serializers.PrimaryKeyRelatedField(queryset=Event.objects.all())
    application_status = serializers.CharField()

    class Meta:
        model = Application
        fields = [
            "id",
            "volunteer",
            "event",
            "application_status",
            "applied_at",
            "attendance_confirmed",
            "is_announced",
        ]

    def create(self, validated_data):
        # Handle creating application logic, including setting application status to PENDING
        application = Application.objects.create(**validated_data)
        return application
