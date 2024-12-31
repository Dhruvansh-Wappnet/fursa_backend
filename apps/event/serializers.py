# # serializers.py
# from __future__ import annotations
# from django.utils import timezone
# from rest_framework import serializers
# # from .constants import ApplicationStatus as aps
# # from .models import Application
# from .models import Event
# from .models import Image
# from .models import Interest
# from .models import Opportunity
# from .models import Skill
# # from .models import VolunteerInstructions
# from apps.authentication.serializers import UserSerializer
# from apps.collaboration.serializers import OrganizationSerializer
# from apps.marketing.models import Sponsor
# from apps.marketing.models import Tag
# from apps.marketing.serializers import SponsorSerializer
# from apps.marketing.serializers import TagSerializer
# from apps.profile.serializers import InterestSerializer
# from apps.profile.serializers import SkillSerializer
# class ImageSerializer(serializers.ModelSerializer):
#     class Meta:
#         model = Image
#         fields = ["id", "image", "event", "opportunity"]
# class OpportunitySerializer(serializers.ModelSerializer):
#     skills_required = serializers.PrimaryKeyRelatedField(
#         queryset=Skill.objects.all(), many=True, required=False
#     )
#     interests_required = serializers.PrimaryKeyRelatedField(
#         queryset=Interest.objects.all(), many=True, required=False
#     )
#     images = ImageSerializer(many=True, required=False)
#     opportunity_tags = TagSerializer(many=True, read_only=True)
#     tag_ids = serializers.PrimaryKeyRelatedField(
#         queryset=Tag.objects.all(), many=True, write_only=True, required=False
#     )
#     class Meta:
#         model = Opportunity
#         fields = [
#             "id",
#             "event",
#             "organizer",
#             "opportunity_title",
#             "opportunity_description",
#             "skills_required",
#             "interests_required",
#             "instructions",
#             "pre_plan",
#             "images",
#             "volunteering_time",
#             "volunteers_needed",
#             "causes",
#             "opportunity_tags",
#             "tag_ids",
#             "created_at",
#         ]
#         read_only_fields = ["created_at"]
#     def create(self, validated_data):
#         images_data = self.context["request"].FILES.getlist("images")
#         skills_data = validated_data.pop("skills_required", [])
#         interests_data = validated_data.pop("interests_required", [])
#         tag_ids = validated_data.pop("tag_ids", [])
#         # Create the opportunity instance
#         opportunity = Opportunity.objects.create(**validated_data)
#         # Handle associated images
#         for image_file in images_data:
#             Image.objects.create(opportunity=opportunity, image=image_file)
#         # Handle the many-to-many relationships
#         if tag_ids:
#             opportunity.opportunity_tags.set(tag_ids)
#         if skills_data:
#             opportunity.skills_required.set(skills_data)
#         if interests_data:
#             opportunity.interests_required.set(interests_data)
#         return opportunity
#     def update(self, instance, validated_data):
#         # Update basic fields
#         for attr, value in validated_data.items():
#             if attr not in ["skills_required", "interests_required"]:
#                 setattr(instance, attr, value)
#         instance.save()
#         # Clear existing images
#         instance.images.all().delete()
#         # Handle images
#         if "images" in self.context["request"].FILES:
#             # Store new images from the request
#             for image_file in self.context["request"].FILES.getlist("images"):
#                 Image.objects.create(opportunity=instance, image=image_file)
#         # Handle many-to-many relationships
#         if "skills_required" in validated_data:
#             skills_data = validated_data.pop("skills_required")
#             instance.skills_required.set(skills_data)
#         if "interests_required" in validated_data:
#             interests_data = validated_data.pop("interests_required")
#             instance.interests_required.set(interests_data)
#         if "tag_ids" in validated_data:
#             tag_ids = validated_data.pop("tag_ids")
#             instance.opportunity_tags.set(tag_ids)
#         return instance
#     def to_representation(self, instance):
#         # Get the default representation
#         representation = super().to_representation(instance)
#         event = instance.event
#         representation["event"] = EventSerializer(event).data
#         # Add full Organizer details
#         organizer = instance.organizer
#         representation["organizer"] = OrganizationSerializer(organizer).data
#         representation["skills_required"] = SkillSerializer(
#             instance.skills_required.all(), many=True
#         ).data
#         representation["interests_required"] = InterestSerializer(
#             instance.interests_required.all(), many=True
#         ).data
#         return representation
# class EventSerializer(serializers.ModelSerializer):
#     created_by = UserSerializer(read_only=True)
#     tags = TagSerializer(many=True, read_only=True)
#     sponsors = SponsorSerializer(many=True, read_only=True)
#     # Fields for adding tags and sponsors by ID
#     tag_ids = serializers.PrimaryKeyRelatedField(
#         queryset=Tag.objects.all(), many=True, write_only=True, required=False
#     )
#     sponsor_ids = serializers.PrimaryKeyRelatedField(
#         queryset=Sponsor.objects.all(), many=True, write_only=True, required=False
#     )
#     class Meta:
#         model = Event
#         fields = [
#             "id",
#             "title",
#             "description",
#             "event_type",
#             "event_status",
#             "created_by",
#             "start_datetime",
#             "end_datetime",
#             "location",
#             "qr_code",
#             "communication_room_link",
#             "whatsapp_group_link",
#             "whatsapp_group_number",
#             "max_attendees",
#             "registration_deadline",
#             "event_instructions",
#             "tags",
#             "sponsors",
#             "tag_ids",
#             "sponsor_ids",
#         ]
#     def create(self, validated_data):
#         # Extract tag and sponsor IDs from validated data
#         tag_ids = validated_data.pop("tag_ids", [])
#         sponsor_ids = validated_data.pop("sponsor_ids", [])
#         # Create the Event object
#         event = super().create(validated_data)
#         # Add tags and sponsors to the event
#         if tag_ids:
#             event.tags.set(tag_ids)
#         if sponsor_ids:
#             event.sponsors.set(sponsor_ids)
#         return event
#     def update(self, instance, validated_data):
#         # Extract tag and sponsor IDs from validated data
#         tag_ids = validated_data.pop("tag_ids", [])
#         sponsor_ids = validated_data.pop("sponsor_ids", [])
#         # Check if the title is being updated
#         title_changed = (
#             "title" in validated_data and validated_data["title"] != instance.title
#         )
#         # Update the Event object
#         event = super().update(instance, validated_data)
#         # Update tags and sponsors
#         if tag_ids:
#             event.tags.set(tag_ids)
#         if sponsor_ids:
#             event.sponsors.set(sponsor_ids)
#         # If title has changed, regenerate the QR code
#         if title_changed:
#             event.generate_qr_code()
#         return event
# # class ApplicationSerializer(serializers.ModelSerializer):
# #     volunteer = serializers.PrimaryKeyRelatedField(queryset=Volunteer.objects.all())
# #     event = serializers.PrimaryKeyRelatedField(queryset=Event.objects.all())
# #     application_status = serializers.CharField()
# #     class Meta:
# #         model = Application
# #         fields = [
# #             "id",
# #             "volunteer",
# #             "event",
# #             "application_status",
# #             "applied_at",
# #             "attendance_confirmed",
# #             "is_announced",
# #         ]
# #     def create(self, validated_data):
# #
# #         application = Application.objects.create(**validated_data)
# #         return application
# # class ApplicationSerializer(serializers.ModelSerializer):
# #     class Meta:
# #         model = Application
# #         fields = [
# #             "id",
# #             "volunteer",
# #             "event",
# #             "application_status",
# #             "applied_at",
# #             "attendance_confirmed",
# #             "is_announced",
# #             "reminder_sent",
# #         ]
# #         read_only_fields = ["applied_at"]
# #     def validate(self, data):
# #         print("data: ", data)
# #         # Ensure the volunteer applies only once for the same event during creation
# #         if self.instance is None:  # Validation only for creation
# #             if "volunteer" in data and "event" in data:
# #                 if Application.objects.filter(
# #                     volunteer=data["volunteer"], event=data["event"]
# #                 ).exists():
# #                     raise serializers.ValidationError(
# #                         "You have already applied for this event."
# #                     )
# #         # Validate event if present in the payload
# #         if "event" in data:
# #             event = data["event"]
# #             # Ensure the event status is 'upcoming'
# #             if event.event_status != "upcoming":
# #                 raise serializers.ValidationError(
# #                     "You can only apply for events with an 'upcoming' status."
# #                 )
# #             # Ensure the application is before the registration deadline (if present)
# #             if (
#               event.registration_deadline and timezone.now() > event.registration_deadline
#                  ):
# #                 raise serializers.ValidationError(
# #                     "The registration deadline for this event has passed."
# #                 )
# #         # Ensure the max attendees limit is not exceeded, excluding cancelled applications
# #         # active_applications_count = event.applications.exclude(
# #         #     application_status=aps.CANCELLED
# #         # ).count()
# #         # if (
# #         #     event.max_attendees is not None
# #         #     and active_applications_count >= event.max_attendees
# #         # ):
# #         #     raise serializers.ValidationError(
# #         #         "The maximum number of attendees for this event has been reached."
# #         #     )
# #         return data
# #     def create(self, validated_data):
# #         """
# #         Custom create method to handle post-save logic for the application.
# #         """
# #         instance = super().create(validated_data)
# #         # After passing all validations, automatically approve the application
# #         instance.application_status = aps.APPROVED
# #         instance.save()
# #         # Check if the event is full and update its status
# #         instance.event.update_status_if_full()
# #         return instance
# # class VolunteerInstructionsSerializer(serializers.ModelSerializer):
# #     class Meta:
# #         model = VolunteerInstructions
# #         fields = [
# #             "id",
# #             "opportunity",
# #             "volunteer",
# #             "role",
# #             "volunteer_instructions",
# #             "whatsapp_group_link",
# #             "whatsapp_number",
# #         ]
# #         extra_kwargs = {
# #             "opportunity": {"required": True},
# #             "role": {"required": True},
# #         }
# serializers.py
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
from apps.profile.serializers import VolunteerSerializer


class OpportunityImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = OpportunityImage
        fields = ["id", "title", "image"]


class OpportunitySerializer(serializers.ModelSerializer):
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
        instance.images.all().delete()

        for image_file in images_data:
            OpportunityImage.objects.create(opportunity=instance, image=image_file)

        return instance


class WorkshopImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = WorkshopImage
        fields = ["id", "title", "image"]


class InstructorSerializer(serializers.ModelSerializer):
    class Meta:
        model = WorkshopInstructor
        fields = ["id", "name", "qualifications", "qualifications_links"]


class WorkshopSerializer(serializers.ModelSerializer):
    tags = serializers.PrimaryKeyRelatedField(
        queryset=Tag.objects.all(), many=True, required=False
    )
    sponsors = serializers.PrimaryKeyRelatedField(
        queryset=Sponsor.objects.all(), many=True, required=False
    )
    workshop_images = WorkshopImageSerializer(many=True, required=False)
    workshop_instructors = InstructorSerializer(many=True, required=False)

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
            organization_serializer = VolunteerSerializer(organizer)
            representation["organizer"] = organization_serializer.data

        return representation

    def create(self, validated_data):
        request = self.context.get("request")

        # Extract images and instructors from the request and validated_data
        images_data = request.FILES.getlist("workshop_images") if request else []
        instructors_data = validated_data.pop("workshop_instructors", [])
        tags_data = validated_data.pop("tags", [])
        sponsors_data = validated_data.pop("sponsors", [])

        # Create the Workshop instance
        workshop = Workshop.objects.create(**validated_data)

        # Handle tags
        if tags_data:
            workshop.tags.set(tags_data)

        # Handle sponsors
        if sponsors_data:
            workshop.sponsors.set(sponsors_data)

        # Handle images
        for image_file in images_data:
            WorkshopImage.objects.create(workshop=workshop, image=image_file)

        # Handle instructors
        for instructor_data in instructors_data:
            WorkshopInstructor.objects.create(workshop=workshop, **instructor_data)

        return workshop

    def update(self, instance, validated_data):
        # Extract and update images, instructors, tags, and sponsors
        images_data = validated_data.pop("workshop_images", [])
        instructors_data = validated_data.pop("workshop_instructors", [])
        tags_data = validated_data.pop("tags", [])
        sponsors_data = validated_data.pop("sponsors", [])

        # Update Workshop instance fields
        instance.title = validated_data.get("title", instance.title)
        instance.workshop_type = validated_data.get("workshop_type", instance.workshop_type)
        instance.workshop_format = validated_data.get(
            "workshop_format", instance.workshop_format
        )
        instance.is_published = validated_data.get("is_published", instance.is_published)
        instance.publish_datetime = validated_data.get(
            "publish_datetime", instance.publish_datetime
        )
        instance.insurance_price = validated_data.get(
            "insurance_price", instance.insurance_price
        )
        instance.prerequisites_health_conditions = validated_data.get(
            "prerequisites_health_conditions", instance.prerequisites_health_conditions
        )
        instance.files_upload = validated_data.get("files_upload", instance.files_upload)
        instance.save()

        # Update tags
        if tags_data:
            instance.tags.set(tags_data)

        # Update sponsors
        if sponsors_data:
            instance.sponsors.set(sponsors_data)

        # Handle images
        for image_file in images_data:
            WorkshopImage.objects.create(workshop=instance, image=image_file)

        # Update instructors: create new or update existing
        for instructor_data in instructors_data:
            instructor_id = instructor_data.get("id")
            if instructor_id:
                instructor = WorkshopInstructor.objects.get(id=instructor_id)
                instructor.name = instructor_data.get("name", instructor.name)
                instructor.qualifications = instructor_data.get(
                    "qualifications", instructor.qualifications
                )
                instructor.qualifications_links = instructor_data.get(
                    "qualifications_links", instructor.qualifications_links
                )
                instructor.save()
            else:
                WorkshopInstructor.objects.create(workshop=instance, **instructor_data)

        return instance
