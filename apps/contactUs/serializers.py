from __future__ import annotations

import requests
from django.conf import settings
from rest_framework import serializers

from .models import ContactUsModel


class ContactUsSerializer(serializers.ModelSerializer):
    class Meta:
        model = ContactUsModel
        fields = [
            "id",
            "name_en",
            "name_ar",
            "email",
            "message_en",
            "message_ar",
            "primary_language",
        ]
        read_only_fields = ["created_at", "updated_at", "deleted_at", "is_deleted"]

    def translate_contact_data(self, data):
        source_lang = data.get("primary_language", "en")
        if source_lang == "en":
            source, target = "en", "ar"
            name_source = data.get("name_en")
            message_source = data.get("message_en")
        else:
            source, target = "ar", "en"
            name_source = data.get("name_ar")
            message_source = data.get("message_ar")

        translated_data = data.copy()

        def translate_text(text, source, target):
            if not text:
                return None
            try:
                response = requests.post(
                    f"https://translation.googleapis.com/language/translate/v2?key={settings.GOOGLE_TRANSLATE_API_KEY}",
                    headers={"Content-Type": "application/json"},
                    json={"q": text, "source": source, "target": target, "format": "text"},
                )
                response.raise_for_status()
                return response.json()["data"]["translations"][0]["translatedText"]
            except Exception as e:  # noqa
                # Log error and return original text as fallback
                return text

        if source == "en":
            translated_data["name_ar"] = translate_text(name_source, source, target)
            translated_data["message_ar"] = translate_text(message_source, source, target)
        else:
            translated_data["name_en"] = translate_text(name_source, source, target)
            translated_data["message_en"] = translate_text(message_source, source, target)

        return translated_data

    def create(self, validated_data):
        translated_data = self.translate_contact_data(validated_data)
        return ContactUsModel.objects.create(**translated_data)

    def update(self, instance, validated_data):
        translated_data = self.translate_contact_data(validated_data)
        for attr, value in translated_data.items():
            setattr(instance, attr, value)
        instance.save()
        return instance
