# faq/serializers.py
from __future__ import annotations

from rest_framework import serializers

from .models import FAQ


class FAQSerializer(serializers.ModelSerializer):
    class Meta:
        model = FAQ
        fields = [
            "id",
            "question_en",
            "question_ar",
            "answer_en",
            "answer_ar",
            "created_at",
            "updated_at",
            "is_deleted",
            "deleted_at",
        ]
