from __future__ import annotations

from rest_framework import serializers

from apps.achievement.models import Achievement


class AchievementSerializer(serializers.ModelSerializer):
    class Meta:
        model = Achievement
        fields = "__all__"
