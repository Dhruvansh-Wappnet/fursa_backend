from __future__ import annotations

from rest_framework import serializers

from .models import Sponsor
from .models import Tag


class TagSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tag
        fields = ["id", "name", "description"]


class SponsorSerializer(serializers.ModelSerializer):
    logo = serializers.ImageField(required=False)

    class Meta:
        model = Sponsor
        fields = [
            "id",
            "name",
            "description",
            "website",
            "logo",
        ]
