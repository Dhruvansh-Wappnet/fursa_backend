from __future__ import annotations

from django.db.models import Sum
from django.utils import timezone
from rest_framework import serializers

from apps.authentication.models import Interest
from apps.authentication.serializers import InterestSerializer
from apps.base.models import MasterChoice
from apps.base.serializers import MasterChoiceSerializer
from apps.organizationprofile.models import OrganizationDocument
from apps.organizationprofile.models import OrganizationProfile


class OrganizationDocumentSerializer(serializers.ModelSerializer):
    """
    Serializer for Organization Documents.
    Allows file uploads and updates.
    """

    class Meta:
        model = OrganizationDocument
        fields = ["id", "document", "uploaded_at"]


class OrganizationDocumentsUpdateSerializer(serializers.Serializer):
    """
    Handles updating the document set for an OrganizationProfile.

    Fields:
      - existing_ids   : IDs of currently stored documents to KEEP.
                         Accepts a repeated field or a single comma-separated string.
                         Any stored document whose ID is absent here will be deleted.
      - new_documents  : New files to upload and attach.

    Usage:
        serializer = OrganizationDocumentsUpdateSerializer(data=request.data, context={"request": request, "profile": profile})
        serializer.is_valid(raise_exception=True)
        docs = serializer.save()
        # docs == list of OrganizationDocumentSerializer representations
    """

    existing_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        required=False,
        default=list,
    )
    new_documents = serializers.ListField(
        child=serializers.FileField(),
        required=False,
        default=list,
    )

    def to_internal_value(self, data):
        """
        Override to support both repeated fields and comma-separated strings
        for existing_ids, and to pull new_documents from request.FILES.
        """
        # --- Normalise existing_ids ---------------------------------------------
        raw_ids = data.getlist("existing_ids") if hasattr(data, "getlist") else data.get("existing_ids", [])
        if isinstance(raw_ids, str):
            raw_ids = [raw_ids]

        parsed_ids = []
        for item in raw_ids:
            for part in str(item).split(","):
                part = part.strip()
                if part.isdigit():
                    parsed_ids.append(int(part))

        # --- Normalise new_documents -------------------------------------------
        request = self.context.get("request")
        if request is not None:
            new_docs = request.FILES.getlist("new_documents")
        else:
            raw_docs = data.getlist("new_documents") if hasattr(data, "getlist") else data.get("new_documents", [])
            new_docs = raw_docs if isinstance(raw_docs, list) else [raw_docs]

        mutable = {"existing_ids": parsed_ids, "new_documents": new_docs}
        return super().to_internal_value(mutable)

    def validate_existing_ids(self, value):
        """Ensure the supplied IDs actually belong to this profile."""
        profile = self.context.get("profile")
        if not value or profile is None:
            return value
        valid_ids = set(profile.documents.filter(id__in=value).values_list("id", flat=True))
        invalid = set(value) - valid_ids
        if invalid:
            raise serializers.ValidationError(
                f"Document ID(s) {sorted(invalid)} do not belong to this profile."
            )
        return value

    def save(self):
        profile = self.context["profile"]
        existing_ids = self.validated_data.get("existing_ids", [])
        new_documents = self.validated_data.get("new_documents", [])

        # Delete every stored document not in existing_ids
        profile.documents.exclude(id__in=existing_ids).delete()

        # Upload new documents
        for doc_file in new_documents:
            OrganizationDocument.objects.create(
                organizer_profile=profile, document=doc_file
            )

        request = self.context.get("request")
        return OrganizationDocumentSerializer(
            profile.documents.all(), many=True, context={"request": request}
        ).data


class OrganizerProfileSerializer(serializers.ModelSerializer):
    instagram_link = serializers.URLField(
        source="user.instagram_link", required=False, allow_null=True, allow_blank=True
    )
    whatsapp_link = serializers.URLField(
        source="user.whatsapp_link", required=False, allow_null=True, allow_blank=True
    )
    linkedin_link = serializers.URLField(
        source="user.linkedin_link", required=False, allow_null=True, allow_blank=True
    )
    facebook_link = serializers.URLField(
        source="user.facebook_link", required=False, allow_null=True, allow_blank=True
    )
    twitter_link = serializers.URLField(
        source="user.twitter_link", required=False, allow_null=True, allow_blank=True
    )

    socialMedia = serializers.SerializerMethodField()

    organizer_type = serializers.PrimaryKeyRelatedField(
        queryset=MasterChoice.objects.filter(choice_type__name="org_type"),
        source="_organizer_type",
        write_only=True,
        required=False,
    )

    # Returns full details of `_organizer_type` in responses
    organizer_type_display = serializers.SerializerMethodField()

    sector = serializers.PrimaryKeyRelatedField(
        queryset=MasterChoice.objects.filter(choice_type__name="sector"),
        write_only=True,
        required=False,
        allow_null=True,
    )

    # Returns full details of `_organizer_type` in responses
    sector_display = serializers.SerializerMethodField()

    # For response: Nested InterestSerializer (id + name)
    interests = InterestSerializer(source="user.interests", many=True, read_only=True)

    # For request: Accepts only a list of interest names
    interest_names = serializers.ListField(
        child=serializers.CharField(), write_only=True, required=False
    )

    _interests = serializers.PrimaryKeyRelatedField(
        queryset=MasterChoice.objects.filter(choice_type__name="user_interest"),
        source="user._interests",
        many=True,
        write_only=True,
        required=False,
    )

    interest_display = serializers.SerializerMethodField()

    documents = OrganizationDocumentSerializer(many=True, read_only=True)

    new_documents = serializers.ListField(
        child=serializers.FileField(), write_only=True, required=False
    )

    badge_info = serializers.SerializerMethodField()

    # statistics
    organization_hours = serializers.SerializerMethodField(read_only=True)
    learn_opportunity_organized = serializers.SerializerMethodField(read_only=True)
    vol_opportunity_organized = serializers.SerializerMethodField(read_only=True)
    sponsored_count = serializers.SerializerMethodField(read_only=True)

    nationality = serializers.CharField(
        source="user.nationality", required=False
    )  # Add nationality

    is_volunteer_team = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = OrganizationProfile
        fields = [
            "id",
            "nickname",
            "company_name",
            "sector",
            "sector_display",
            "organizer_type",
            "organizer_type_display",
            "registration_number",
            "license_number",
            "instagram_link",
            "whatsapp_link",
            "linkedin_link",
            "facebook_link",
            "twitter_link",
            "socialMedia",
            "interests",
            "interest_names",
            "documents",
            "badge_info",
            "new_documents",
            "longitude",
            "latitude",
            "nationality",
            "interest_display",
            "_interests",
            "is_volunteer_team",
            "organization_hours",
            "learn_opportunity_organized",
            "vol_opportunity_organized",
            "sponsored_count",
        ]

    def get_badge_info(self, obj):
        """
        Return current year's badge info from OrganizationStatistics.
        Fetches from the year-level record (month=NULL) for the current year.
        """
        current_year = timezone.now().year

        # Get current year's badge from OrganizationStatistics year-level record
        year_stats = obj.user.organization_statistics.filter(
            year=current_year, month__isnull=True  # Year-level record contains the badge
        ).first()

        if year_stats and year_stats.badge:
            return {"id": year_stats.badge.id, "name": year_stats.badge.name}

        # Fallback to user.badge if no year-level record exists yet
        badge = getattr(obj.user, "badge", None)
        if badge:
            return {"id": badge.id, "name": badge.name}

        return None

    def get_organization_hours(self, obj):
        """
        Sum organization hours from monthly records only.
        Excludes year-level records (month=NULL) to avoid double-counting.
        """
        stats = obj.user.organization_statistics.filter(
            month__isnull=False  # Only monthly records
        ).aggregate(total_hours=Sum("organization_hours"))
        # round to 2 decimal places
        if stats["total_hours"]:
            return round(stats["total_hours"], 2)
        return stats["total_hours"] or 0

    def get_learn_opportunity_organized(self, obj):
        """
        Sum learn opportunities from monthly records only.
        Excludes year-level records (month=NULL) to avoid double-counting.
        """
        stats = obj.user.organization_statistics.filter(
            month__isnull=False  # Only monthly records
        ).aggregate(total_learn=Sum("learn_opportunity_organized"))
        return round(stats["total_learn"], 2) if stats["total_learn"] else 0

    def get_vol_opportunity_organized(self, obj):
        """
        Sum volunteer opportunities from monthly records only.
        Excludes year-level records (month=NULL) to avoid double-counting.
        """
        stats = obj.user.organization_statistics.filter(
            month__isnull=False  # Only monthly records
        ).aggregate(total_vol=Sum("vol_opportunity_organized"))
        return round(stats["total_vol"], 2) if stats["total_vol"] else 0

    def get_sponsored_count(self, obj):
        """
        Sum sponsored count from monthly records only.
        Excludes year-level records (month=NULL) to avoid double-counting.
        """
        stats = obj.user.organization_statistics.filter(
            month__isnull=False  # Only monthly records
        ).aggregate(total_sponsored=Sum("sponsored"))
        return round(stats["total_sponsored"], 2) if stats["total_sponsored"] else 0

    def get_is_volunteer_team(self, obj):
        """Return True if the organization is a volunteer team."""
        if obj._organizer_type and obj._organizer_type.value_en == "Volunteer Team":
            return True
        return False

    def get_interest_display(self, obj):
        """Return the serialized interest details in response."""
        if obj.user._interests.exists():
            return MasterChoiceSerializer(obj.user._interests.all(), many=True).data
        return None

    def get_organizer_type_display(self, obj):
        """Return the serialized `_organizer_type` details in response."""
        return (
            MasterChoiceSerializer(obj._organizer_type).data if obj._organizer_type else None
        )

    def get_sector_display(self, obj):
        """Return the serialized `_organizer_type` details in response."""
        return MasterChoiceSerializer(obj.sector).data if obj.sector else None

    def get_socialMedia(self, obj):
        """Aggregate social media links into a list of dictionaries for response."""
        social_media_links = [
            {"platform": "instagram", "link": obj.user.instagram_link},
            {"platform": "whatsapp", "link": obj.user.whatsapp_link},
            {"platform": "linkedin", "link": obj.user.linkedin_link},
            {"platform": "facebook", "link": obj.user.facebook_link},
            {"platform": "twitter", "link": obj.user.twitter_link},
        ]
        # Filter out entries where the link is None or empty
        return [entry for entry in social_media_links if entry["link"]]

    def to_internal_value(self, data):
        """Convert empty strings to None for social media link fields."""
        # Call the parent method to get the initial validated data
        validated_data = super().to_internal_value(data)

        if "user" in validated_data:
            user_data = validated_data["user"]
            # List of fields to check
            social_media_fields = [
                "instagram_link",
                "whatsapp_link",
                "linkedin_link",
                "facebook_link",
                "twitter_link",
            ]
            # Replace "" with None for each social media field
            for field in social_media_fields:
                if field in user_data and user_data[field] == "":
                    user_data[field] = None

        return validated_data

    def update(self, instance, validated_data):
        """Update both `OrganizationProfile` and `CustomUser` fields."""
        user_data = validated_data.pop("user", {})
        interest_names = validated_data.pop(
            "interest_names", None
        )  # Get interest names from request
        new_documents = validated_data.pop("new_documents", None)

        # Explicitly handle organizer_type (matches UserSerializer pattern: organizer_type -> _organizer_type)
        organizer_type = validated_data.pop("_organizer_type", None)
        if organizer_type is not None:
            instance._organizer_type = organizer_type

        # Update remaining OrganizationProfile fields
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()

        # Update User fields
        user = instance.user
        for attr, value in user_data.items():
            if attr == "_interests":
                user._interests.set(value)
            else:
                setattr(user, attr, value)

        # If company_name updated on the organization profile and no explicit first_name/last_name
        # provided in the user payload, populate user.first_name and user.last_name from it.
        company_name = getattr(instance, "company_name", None)
        if company_name and not (user_data.get("first_name") or user_data.get("last_name")):
            parts = company_name.strip().split(None, 1)
            user.first_name = parts[0]
            user.last_name = parts[1] if len(parts) > 1 else ""

        user.save()

        # Normalize and update interests
        if interest_names is not None:
            normalized_names = [
                name.strip().lower() for name in interest_names
            ]  # Convert to lowercase
            interests = [
                Interest.objects.get_or_create(name_en=name, name_ar=name)[0]
                for name in normalized_names
            ]
            user.interests.set(interests)

        # **Handle Document Uploads**
        if new_documents:
            # Delete existing documents
            instance.documents.all().delete()
            for doc_file in new_documents:
                OrganizationDocument.objects.create(
                    organizer_profile=instance, document=doc_file
                )

        return instance


class OrganizationProfileListSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = OrganizationProfile
        fields = ["id", "full_name"]

    def get_full_name(self, obj):
        return obj.company_name
