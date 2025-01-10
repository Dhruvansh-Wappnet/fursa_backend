from __future__ import annotations

import uuid
from io import BytesIO

import qrcode
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.validators import MinValueValidator
from django.db import models

from .constants import FeedbackRating
from .constants import Gender
from apps.achievement.models import Achievement
from apps.authentication.models import CustomUser as User
from apps.base.models import BaseModel
from apps.base.utils import get_certificate_path
from apps.base.utils import get_volunteer_qr_code_path
from apps.collaboration.models import Role
from apps.event.models import Opportunity
from apps.event.models import Workshop


class Volunteer(BaseModel):
    """
    Volunteer model stores details about volunteer-specific users.
    """

    volunteer_uuid = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="volunteer_profile",
    )
    volunteer_role = models.CharField(max_length=50, null=True, blank=True)
    total_volunteer_hours = models.FloatField(default=0.0, validators=[MinValueValidator(0.0)])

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
    interest = models.TextField(blank=True, null=True)
    causes = models.TextField(blank=True, null=True)
    health_concerns = models.TextField(blank=True, null=True)

    qr_code = models.ImageField(upload_to=get_volunteer_qr_code_path, blank=True, null=True)
    skill = models.TextField(blank=True, null=True)

    def __str__(self):
        return f"{self.user.first_name} {self.user.last_name}"

    def generate_qr_code(self):
        """
        Generate a QR code for the volunteer profile using the volunteer's UUID.
        """
        # Create the QR code using the volunteer UUID (no need to include email)
        qr_data = f"Volunteer-UUID:{self.volunteer_uuid}"
        qr = qrcode.make(qr_data)

        # Save QR code to a BytesIO object
        img_io = BytesIO()
        qr.save(img_io, format="PNG")
        img_io.seek(0)

        # Create a file-like object and save it to the model
        qr_code_name = f"volunteer_{self.volunteer_uuid}_qr.png"
        self.qr_code.save(qr_code_name, ContentFile(img_io.read()), save=False)


class VolunteerRegistration(BaseModel):
    opportunity = models.ForeignKey(
        Opportunity,
        on_delete=models.CASCADE,
        related_name="volunteer_registrations",
        null=True,
        blank=True,
    )
    workshop = models.ForeignKey(
        Workshop,
        on_delete=models.CASCADE,
        related_name="volunteer_registrations",
        null=True,
        blank=True,
    )
    volunteer = models.ForeignKey(
        Volunteer, on_delete=models.CASCADE, related_name="volunteer_registrations"
    )
    role = models.ForeignKey(
        Role,
        on_delete=models.SET_NULL,
        related_name="volunteer_registrations",
        null=True,
        blank=True,
    )

    attendance = models.BooleanField(default=False)
    attendance_time = models.DateTimeField(null=True, blank=True)

    certificate = models.FileField(
        upload_to=get_certificate_path,
        null=True,
        blank=True,
    )
    is_certificate = models.BooleanField(default=False)

    feedback_rating = models.IntegerField(
        choices=FeedbackRating.choices,
        null=True,
        blank=True,
    )
    feedback_comment = models.TextField(null=True, blank=True)
    feedback_shared = models.BooleanField(
        default=False
    )  # Whether the feedback is shared publicly

    # class Meta:
    #     constraints = [
    #         models.UniqueConstraint(
    #             fields=["opportunity", "volunteer"],
    #             name="unique_opportunity_volunteer_registration",
    #             condition=~models.Q(opportunity=None),
    #         ),
    #         models.UniqueConstraint(
    #             fields=["workshop", "volunteer"],
    #             name="unique_workshop_volunteer_registration",
    #             condition=~models.Q(workshop=None),
    #         ),
    #     ]

    def clean(self):
        """
        Ensure either opportunity or workshop is provided, but not both.
        """
        if not self.opportunity and not self.workshop:
            raise ValidationError(
                "Registration must be linked to either an Opportunity or a Workshop."
            )
        if self.opportunity and self.workshop:
            raise ValidationError(
                "Registration cannot be linked to   both an Opportunity and a Workshop."
            )

    def __str__(self):
        if self.opportunity:
            return f"{self.volunteer.user.email} - Opportunity: {self.opportunity.title}"
        elif self.workshop:
            return f"{self.volunteer.user.email} - Workshop: {self.workshop.title}"
        return f"{self.volunteer.user.email} - Unlinked Registration"


class VolunteerAchievement(BaseModel):
    volunteer = models.ForeignKey(
        Volunteer,
        on_delete=models.CASCADE,
        related_name="volunteer_achievements",
    )
    achievement = models.ForeignKey(
        Achievement,
        on_delete=models.CASCADE,
        related_name="volunteer_achievements",
    )

    def __str__(self):
        return f"{self.volunteer.user.email} - {self.achievement.title}"


class VolunteerYearlyHour(BaseModel):
    volunteer = models.ForeignKey(
        Volunteer, on_delete=models.CASCADE, related_name="yearly_hours"
    )
    year = models.DateTimeField()
    hours_worked = models.FloatField(default=0.0)

    class Meta:
        unique_together = ("volunteer", "year")

    def __str__(self):
        return (
            f"{self.volunteer.user.email} - {self.year.strftime('%Y-%m-%d')}: "
            + f"{self.hours_worked} hours"
        )
