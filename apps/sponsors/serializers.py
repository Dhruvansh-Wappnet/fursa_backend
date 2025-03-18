from __future__ import annotations

from rest_framework import serializers

from .models import Sponsor
from .models import SponsorDocument


class SponsorDocumentSerializer(serializers.ModelSerializer):
    class Meta:
        model = SponsorDocument
        fields = ["id", "document"]


class SponsorSerializer(serializers.ModelSerializer):
    sponsor_documents = SponsorDocumentSerializer(many=True, read_only=True)  # For response
    new_sponsor_documents = serializers.ListField(  # For create/update
        child=serializers.FileField(), write_only=True, required=False
    )

    class Meta:
        model = Sponsor
        fields = [
            "id",
            "sponsor_type",
            "org_name",
            "org_type",
            "person_name",
            "email",
            "phone_number",
            "type_of_support",
            "sponsorship_details",
            "why_interested",
            "resources_expected",
            "sponsor_logo",
            "approval_status",
            "created_at",
            "updated_at",
            "sponsor_documents",
            "new_sponsor_documents",
        ]
        read_only_fields = ["created_at", "updated_at"]

    def create(self, validated_data):
        new_sponsor_documents = validated_data.pop("new_sponsor_documents", [])
        sponsor = Sponsor.objects.create(**validated_data)

        for document in new_sponsor_documents:
            SponsorDocument.objects.create(partner=sponsor, document=document)

        return sponsor

    def update(self, instance, validated_data):
        new_sponsor_documents = validated_data.pop("new_sponsor_documents", [])

        # Update Sponsor fields
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()

        # Remove existing documents and add new ones
        if new_sponsor_documents:
            instance.sponsor_documents.all().delete()
            for document in new_sponsor_documents:
                SponsorDocument.objects.create(partner=instance, document=document)

        return instance
