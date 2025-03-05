# from rest_framework import serializers
# from apps.authentication.models import Interest  # adjust import path as needed
# from .models import VolunteerProfile
# class VolunteerProfileSerializer(serializers.ModelSerializer):
#     # User-related fields from the CustomUser model
#     instagram_link = serializers.URLField(source="user.instagram_link", required=False, allow_null=True)
#     whatsapp_link = serializers.URLField(source="user.whatsapp_link", required=False, allow_null=True)
#     linkedin_link = serializers.URLField(source="user.linkedin_link", required=False, allow_null=True)
#     facebook_link = serializers.URLField(source="user.facebook_link", required=False, allow_null=True)
#     twitter_link = serializers.URLField(source="user.twitter_link", required=False, allow_null=True)
#     # Interests will be provided as a list of interest names (strings)
#     interests = serializers.ListField(
#         child=serializers.CharField(),
#         required=False,
#         write_only=True,
#         help_text="List of interest names"
#     )
#     # For read operations, return a list of interest names
#     interests_names = serializers.SerializerMethodField(read_only=True)
#     class Meta:
#         model = VolunteerProfile
#         fields = [
#             "nickname",
#             "gender",
#             "occupation",
#             "experience",
#             "health_concerns",
#             "is_public",
#             "is_verified",  # Add this line
#             "instagram_link",
#             "whatsapp_link",
#             "linkedin_link",
#             "facebook_link",
#             "twitter_link",
#             "interests",         # write-only field for input
#             "interests_names",   # read-only field for output
#         ]
#     def get_interests_names(self, instance):
#         # Return a list of interest names related to the user
#         return [interest.name for interest in instance.user.interests.all()]
#     def update(self, instance, validated_data):
#         # Update VolunteerProfile fields
#         instance.nickname = validated_data.get("nickname", instance.nickname)
#         instance.gender = validated_data.get("gender", instance.gender)
#         instance.occupation = validated_data.get("occupation", instance.occupation)
#         instance.experience = validated_data.get("experience", instance.experience)
#         instance.health_concerns = validated_data.get("health_concerns", instance.health_concerns)
#         instance.is_public = validated_data.get("is_public", instance.is_public)
#         instance.save()
#         # Update related CustomUser fields
#         user = instance.user
#         # For the user-related fields, data is nested under "user" because of the source attribute
#         user_data = validated_data.get("user", {})
#         if "instagram_link" in user_data:
#             user.instagram_link = user_data["instagram_link"]
#         if "whatsapp_link" in user_data:
#             user.whatsapp_link = user_data["whatsapp_link"]
#         if "linkedin_link" in user_data:
#             user.linkedin_link = user_data["linkedin_link"]
#         if "facebook_link" in user_data:
#             user.facebook_link = user_data["facebook_link"]
#         if "twitter_link" in user_data:
#             user.twitter_link = user_data["twitter_link"]
#         # Handle interests (provided as a list of strings in the initial data)
#         interests_list = self.initial_data.get("interests", [])
#         if isinstance(interests_list, list):
#             interests_objs = []
#             for interest_name in interests_list:
#                 # Get or create the interest
#                 interest_obj, created = Interest.objects.get_or_create(name=interest_name)
#                 interests_objs.append(interest_obj)
#             user.interests.set(interests_objs)
#         user.save()
#         return instance
from __future__ import annotations

from rest_framework import serializers

from apps.volunteerprofile.models import VolunteerProfile


class VolunteerProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = VolunteerProfile
        fields = ["is_verified"]
