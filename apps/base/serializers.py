from __future__ import annotations

from rest_framework import serializers

from .models import BannerImage
from .models import MasterChoice


class MasterChoiceSerializer(serializers.ModelSerializer):
    choice_type = serializers.CharField(source="choice_type.name")

    class Meta:
        model = MasterChoice
        fields = ["id", "choice_type", "value_en", "value_ar"]


class BannerImageSerializer(serializers.ModelSerializer):
    """
    Serializer for BannerImage model.
    """

    class Meta:
        model = BannerImage
        fields = ["id", "name", "image", "created_at"]
