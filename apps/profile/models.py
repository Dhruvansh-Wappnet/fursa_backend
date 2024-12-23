from __future__ import annotations

from django.db import models

from .constants import Gender
from apps.authentication.models import CustomUser as User
from apps.base.models import BaseModel
from apps.base.utils import get_volunteer_qr_code_path

# import qrcode
# from io import BytesIO
# from django.core.files.base import ContentFile


class Achievement(BaseModel):
    id = models.AutoField(primary_key=True)
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True, null=True)
    achieved_date = models.DateField(blank=True, null=True)

    def __str__(self):
        return self.title


class Skill(BaseModel):
    id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=50)
    description = models.TextField(blank=True, null=True)

    def __str__(self):
        return self.name


class Interest(BaseModel):
    id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=50)
    description = models.TextField(blank=True, null=True)

    def __str__(self):
        return self.name


class Volunteer(BaseModel):
    """
    Volunteer model stores details about volunteer-specific users.
    """

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="volunteer_profile",
    )
    volunteer_role = models.CharField(max_length=50, null=True, blank=True)
    total_volunteer_hours = models.FloatField(default=0.0)

    # Personal Info
    nickname = models.CharField(max_length=100, blank=True, null=True)
    fursa_badge = models.CharField(max_length=100, blank=True, null=True)
    gender = models.CharField(
        max_length=20,
        choices=Gender.choices,
        blank=True,
        null=True,
    )

    # Activities on Platform
    attended_workshops = models.IntegerField(default=0)
    total_opportunities_participated = models.PositiveIntegerField(
        default=0
    )  # Total number of opportunities attended
    total_offered_services = models.PositiveIntegerField(
        default=0
    )  # Total number of services/workshops offered

    # Background Info
    occupation = models.CharField(max_length=100, blank=True, null=True)
    experience_field = models.CharField(max_length=100, blank=True, null=True)
    interests = models.ManyToManyField(Interest, related_name="users", blank=True)
    causes = models.TextField(blank=True, null=True)
    health_concerns = models.TextField(blank=True, null=True)

    qr_code = models.ImageField(upload_to=get_volunteer_qr_code_path, blank=True, null=True)
    # Many-to-Many Relationships
    achievements = models.ManyToManyField(Achievement, related_name="users", blank=True)
    skills = models.ManyToManyField(Skill, related_name="users", blank=True)

    def __str__(self):
        return f"{self.user.email} - {self.volunteer_role}"

    # def generate_qr_code(self):
    #     # Data to be encoded into the QR code (you can change this to any string you want)
    #     data = f"Volunteer: {self.user.email}, Role: {self.volunteer_role}"

    #     # Create the QR code instance
    #     qr = qrcode.QRCode(
    #         version=1,
    #         error_correction=qrcode.constants.ERROR_CORRECT_L,
    #         box_size=10,
    #         border=4,
    #     )

    #     # Add data to the QR code
    #     qr.add_data(data)
    #     qr.make(fit=True)

    #     # Create an image from the QR code
    #     img = qr.make_image(fill="black", back_color="white")

    #     # Save the image to a BytesIO object
    #     img_io = BytesIO()
    #     img.save(img_io, "PNG")
    #     img_io.seek(0)

    #     # Save the image to the volunteer instance's qr_code field
    #     self.qr_code.save(
    #         f"{self.user.email}_qr_code.png", ContentFile(img_io.read()), save=False
    #     )

    # def save(self, *args, **kwargs):
    #     # Check if the email has changed
    #     if self.pk:  # Only check if the object already exists
    #         old_volunteer = Volunteer.objects.get(pk=self.pk)
    #         if old_volunteer.user.email != self.user.email:  # Compare old and new email
    #             self.qr_code = None  # Reset the QR code if email has changed

    #     # Generate QR code when the volunteer is saved
    #     if not self.qr_code:
    #         self.generate_qr_code()

    #     # Save the volunteer instance
    #     super().save(*args, **kwargs)
