from __future__ import annotations

from googletrans import Translator
from rest_framework import serializers

from .models import ContactUsModel

translator = Translator()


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
        if source == "en":
            translated_data["name_ar"] = (
                translator.translate(name_source, src=source, dest=target).text
                if name_source
                else None
            )
            translated_data["message_ar"] = (
                translator.translate(message_source, src=source, dest=target).text
                if message_source
                else None
            )
        else:
            translated_data["name_en"] = (
                translator.translate(name_source, src=source, dest=target).text
                if name_source
                else None
            )
            translated_data["message_en"] = (
                translator.translate(message_source, src=source, dest=target).text
                if message_source
                else None
            )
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
