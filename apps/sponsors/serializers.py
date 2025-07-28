from __future__ import annotations

from rest_framework import serializers

from .models import Sponsor
from .models import SponsorDocument
from apps.base.models import MasterChoice
from apps.base.serializers import MasterChoiceSerializer


class SponsorDocumentSerializer(serializers.ModelSerializer):
    class Meta:
        model = SponsorDocument
        fields = ["id", "document"]


class SponsorSerializer(serializers.ModelSerializer):
    sponsor_documents = SponsorDocumentSerializer(many=True, read_only=True)  # For response
    new_sponsor_documents = serializers.ListField(  # For create/update
        child=serializers.FileField(), write_only=True, required=False
    )

    _sponsor_type = serializers.SerializerMethodField()
    _org_type = serializers.SerializerMethodField()
    _type_of_support = serializers.SerializerMethodField()

    _sponsor_type_id = serializers.PrimaryKeyRelatedField(
        queryset=MasterChoice.objects.filter(choice_type__name="sponsor_type"),
        source="_sponsor_type",
        write_only=True,
        required=False,
    )
    _org_type_id = serializers.PrimaryKeyRelatedField(
        queryset=MasterChoice.objects.filter(choice_type__name="org_type"),
        source="_org_type",
        write_only=True,
        required=False,
    )
    _type_of_support_id = serializers.PrimaryKeyRelatedField(
        queryset=MasterChoice.objects.filter(choice_type__name="type_of_support"),
        source="_type_of_support",
        write_only=True,
        required=False,
    )

    class Meta:
        model = Sponsor
        fields = [
            "id",
            "_sponsor_type",
            "_sponsor_type_id",
            "org_name",
            "_org_type",
            "_org_type_id",
            "person_name",
            "email",
            "country_code",
            "phone_number",
            "_type_of_support",
            "_type_of_support_id",
            "sponsorship_details",
            "why_interested",
            "resources_expected",
            "sponsor_logo",
            "approval_status",
            "created_at",
            "updated_at",
            "sponsor_documents",
            "new_sponsor_documents",
            "preferred_language",
        ]
        read_only_fields = ["created_at", "updated_at"]

    def get__sponsor_type(self, obj):
        return MasterChoiceSerializer(obj._sponsor_type).data if obj._sponsor_type else None

    def get__org_type(self, obj):
        return MasterChoiceSerializer(obj._org_type).data if obj._org_type else None

    def get__type_of_support(self, obj):
        return (
            MasterChoiceSerializer(obj._type_of_support).data if obj._type_of_support else None
        )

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
