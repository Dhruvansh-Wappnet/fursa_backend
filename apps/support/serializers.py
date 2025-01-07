from __future__ import annotations

from rest_framework import serializers

from .models import ContactAttachment
from .models import ContactFormSubmission


class ContactAttachmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = ContactAttachment
        fields = ["file"]


class ContactFormSubmissionSerializer(serializers.ModelSerializer):
    files = ContactAttachmentSerializer(many=True, required=False)

    class Meta:
        model = ContactFormSubmission
        fields = ["user", "message", "files"]
        read_only_fields = ["id", "user", "created_at"]

    def create(self, validated_data):
        request = self.context.get("request")
        files_data = request.FILES.getlist("files") if request else []
        contact_submission = ContactFormSubmission.objects.create(**validated_data)

        for file_data in files_data:
            ContactAttachment.objects.create(contact_form=contact_submission, file=file_data)

        return contact_submission
