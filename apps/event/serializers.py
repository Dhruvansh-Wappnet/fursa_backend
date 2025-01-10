from __future__ import annotations

from rest_framework import serializers

from .models import Opportunity
from .models import OpportunityImage
from .models import Workshop
from .models import WorkshopImage
from .models import WorkshopInstructor
from apps.collaboration.models import Organization
from apps.collaboration.serializers import OrganizationSerializer
from apps.marketing.models import Sponsor
from apps.marketing.models import Tag
from apps.marketing.serializers import SponsorSerializer
from apps.marketing.serializers import TagSerializer
from apps.profile.serializers import VolunteerSerializer


class OpportunityImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = OpportunityImage
        fields = ["id", "title", "image"]


class OpportunitySerializer(serializers.ModelSerializer):
    start_datetime = serializers.DateTimeField(required=True)
    end_datetime = serializers.DateTimeField(required=True)
    organizer = serializers.PrimaryKeyRelatedField(queryset=Organization.objects.all())
    tags = serializers.PrimaryKeyRelatedField(
        queryset=Tag.objects.all(), many=True, required=False
    )
    sponsors = serializers.PrimaryKeyRelatedField(
        queryset=Sponsor.objects.all(), many=True, required=False
    )
    opportunity_images = OpportunityImageSerializer(many=True, required=False)

    class Meta:
        model = Opportunity
        fields = [
            "id",
            "title",
            "description",
            "event_type",
            "event_status",
            "start_datetime",
            "end_datetime",
            "location",
            "qr_code",
            "max_attendees",
            "min_attendees",
            "registration_deadline",
            "event_instructions",
            "tags",
            "sponsors",
            "organizer",
            "skills_required",
            "pre_plan",
            "volunteering_time",
            "volunteers_needed",
            "causes",
            "is_published",
            "publish_datetime",
            "high_visibility",
            "opportunity_images",
            "created_at",
        ]

    def to_representation(self, instance):
        """
        Override the to_representation method to customize the way the data is represented
        in the response.
        """
        # Get the default representation
        representation = super().to_representation(instance)

        # Add the full details of the organizer
        organizer = instance.organizer
        if organizer:
            # Serialize the 'organizer' field using OrganizationSerializer
            organization_serializer = OrganizationSerializer(organizer)
            representation["organizer"] = organization_serializer.data

        # Add the full details of the tags
        tags = instance.tags.all()  # Retrieve all related tags
        representation["tags"] = TagSerializer(tags, many=True).data

        # Add the full details of the sponsors
        sponsors = instance.sponsors.all()  # Retrieve all related sponsors
        representation["sponsors"] = SponsorSerializer(sponsors, many=True).data

        return representation

    def validate(self, data):
        """
        You can add any custom validation logic here if necessary.
        For example, validate that start_datetime is before end_datetime.
        """
        if (
            data["start_datetime"]
            and data["end_datetime"]
            and data["start_datetime"] > data["end_datetime"]
        ):
            raise serializers.ValidationError("Start datetime must be before end datetime.")
        return data

    def create(self, validated_data):
        request = self.context.get("request")
        images_data = request.FILES.getlist("opportunity_images") if request else []
        tags_data = validated_data.pop("tags", [])
        sponsors_data = validated_data.pop("sponsors", [])

        opportunity = Opportunity.objects.create(**validated_data)

        if tags_data:
            opportunity.tags.set(tags_data)

        if sponsors_data:
            opportunity.sponsors.set(sponsors_data)

        for image_file in images_data:
            OpportunityImage.objects.create(opportunity=opportunity, image=image_file)

        return opportunity

    def update(self, instance, validated_data):
        request = self.context.get("request")
        images_data = request.FILES.getlist("opportunity_images") if request else []
        tags_data = validated_data.pop("tags", [])
        sponsors_data = validated_data.pop("sponsors", [])

        instance = super().update(instance, validated_data)

        if tags_data:
            instance.tags.set(tags_data)

        if sponsors_data:
            instance.sponsors.set(sponsors_data)

        # Delete existing images if needed (optional)
        instance.opportunity_images.all().delete()

        for image_file in images_data:
            OpportunityImage.objects.create(opportunity=instance, image=image_file)

        return instance


class WorkshopImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = WorkshopImage
        fields = ["id", "workshop", "title", "image", "file"]


class WorkshopInstructorSerializer(serializers.ModelSerializer):
    profile_picture = serializers.ImageField(required=False)

    class Meta:
        model = WorkshopInstructor
        fields = [
            "id",
            "name",
            "qualifications",
            "qualifications_links",
            "workshop",
            "profile_picture",
        ]


class WorkshopSerializer(serializers.ModelSerializer):
    start_datetime = serializers.DateTimeField(required=True)
    end_datetime = serializers.DateTimeField(required=True)
    tags = serializers.PrimaryKeyRelatedField(
        queryset=Tag.objects.all(), many=True, required=False
    )
    sponsors = serializers.PrimaryKeyRelatedField(
        queryset=Sponsor.objects.all(), many=True, required=False
    )
    workshop_images = WorkshopImageSerializer(many=True, required=False)
    workshop_instructors = WorkshopInstructorSerializer(
        read_only=True, many=True, required=False
    )

    class Meta:
        model = Workshop
        fields = [
            "id",
            "title",
            "workshop_type",
            "workshop_format",
            "is_published",
            "publish_datetime",
            "insurance_price",
            "prerequisites_health_conditions",
            "files_upload",
            "tags",
            "sponsors",
            "workshop_images",
            "workshop_instructors",
            "organizer",
            "location",
            "event_status",
            "event_type",
            "start_datetime",
            "end_datetime",
            "created_at",
        ]

    def to_representation(self, instance):
        """
        Override the to_representation method to customize the way the data is represented
        in the response.
        """
        # Get the default representation
        representation = super().to_representation(instance)

        # Add the full details of the organizer
        organizer = instance.organizer
        if organizer:
            # Serialize the 'organizer' field using OrganizationSerializer
            volunteer_serializer = VolunteerSerializer(organizer)
            representation["organizer"] = volunteer_serializer.data

        # Add the full details of the tags
        tags = instance.tags.all()  # Retrieve all related tags
        representation["tags"] = TagSerializer(tags, many=True).data

        # Add the full details of the sponsors
        sponsors = instance.sponsors.all()  # Retrieve all related sponsors
        representation["sponsors"] = SponsorSerializer(sponsors, many=True).data

        # Add the full details of the instructor if present
        workshop_instructor = instance.workshop_instructors
        if workshop_instructor:
            instructor_serializer = WorkshopInstructorSerializer(
                workshop_instructor, many=True
            )
            representation["workshop_instructors"] = instructor_serializer.data

        return representation

    def create(self, validated_data):
        request = self.context.get("request")
        images_data = request.FILES.getlist("workshop_images") if request else []
        files_data = request.FILES.getlist("workshop_files") if request else []

        tags_data = validated_data.pop("tags", [])
        sponsors_data = validated_data.pop("sponsors", [])

        # Create Workshop instance
        workshop = Workshop.objects.create(**validated_data)

        # Handle tags and sponsors
        if tags_data:
            workshop.tags.set(tags_data)
        if sponsors_data:
            workshop.sponsors.set(sponsors_data)

        # Handle image uploads
        for image_file in images_data:
            WorkshopImage.objects.create(workshop=workshop, image=image_file)

        # Handle file uploads
        for file in files_data:
            WorkshopImage.objects.create(workshop=workshop, file=file)

        return workshop

    def update(self, instance, validated_data):
        request = self.context.get("request")

        # Extract and update images, files, tags, and sponsors
        images_data = request.FILES.getlist("workshop_images") if request else []
        files_data = request.FILES.getlist("workshop_files") if request else []
        tags_data = validated_data.pop("tags", [])
        sponsors_data = validated_data.pop("sponsors", [])

        # Update base instance fields
        instance = super().update(instance, validated_data)

        # Update tags and sponsors
        if tags_data:
            instance.tags.set(tags_data)
        if sponsors_data:
            instance.sponsors.set(sponsors_data)

        # Clear existing images and files if required (optional)
        instance.workshop_images.all().delete()

        # Handle new image uploads
        for image_file in images_data:
            WorkshopImage.objects.create(workshop=instance, image=image_file)

        # Handle new file uploads
        for file in files_data:
            WorkshopImage.objects.create(workshop=instance, file=file)

        return instance
