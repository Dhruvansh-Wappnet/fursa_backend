# from rest_framework import serializers
# from apps.organizationprofile.models import OrganizerProfile
# from apps.authentication.serializers import InterestSerializer
# from apps.authentication.models import Interest
# class OrganizerProfileSerializer(serializers.ModelSerializer):
#     """
#     Serializer for the OrganizerProfile model.
#     """
#     interests = InterestSerializer(many=True, read_only=True)
#     interest_ids = serializers.ListField(
#         child=serializers.IntegerField(), write_only=True, required=False
#     )
#     class Meta:
#         model = OrganizerProfile
#         fields = ["company_name", "field", "interests", "interest_ids"]
#     def update(self, instance, validated_data):
#         """
#         Update the organizer profile, including interests.
#         """
#         interests = validated_data.pop('interest_ids', None)
#         if interests is not None:
#             instance.interests.set(Interest.objects.filter(id__in=interests))
#         instance.company_name = validated_data.get('company_name', instance.company_name)
#         instance.field = validated_data.get('field', instance.field)
#         instance.instagram_link = validated_data.get('instagram_link', instance.instagram_link)
#         instance.whatsapp_link = validated_data.get('whatsapp_link', instance.whatsapp_link)
#         instance.linkedin_link = validated_data.get('linkedin_link', instance.linkedin_link)
#         instance.facebook_link = validated_data.get('facebook_link', instance.facebook_link)
#         instance.twitter_link = validated_data.get('twitter_link', instance.twitter_link)
#         instance.save()
#         return instance
from __future__ import annotations
