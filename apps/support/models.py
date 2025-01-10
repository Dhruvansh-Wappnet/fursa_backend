from __future__ import annotations

from django.db import models

from apps.authentication.models import CustomUser as User
from apps.base.models import BaseModel
from apps.base.utils import get_support_file_path


# Create your models here.
class ContactFormSubmission(BaseModel):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    message = models.TextField()  # Long text input

    def __str__(self):
        return f"Contact form by {self.user.email} on {self.created_at}"

    class Meta:
        verbose_name = "Contact Us"
        verbose_name_plural = "Contact Us"


# Contact Attachment Model
class ContactAttachment(BaseModel):
    contact_form = models.ForeignKey(
        ContactFormSubmission, on_delete=models.CASCADE, related_name="attachments"
    )
    file = models.FileField(upload_to=get_support_file_path)

    def __str__(self):
        return f"Attachment {self.file.name} uploaded at {self.created_at}"
