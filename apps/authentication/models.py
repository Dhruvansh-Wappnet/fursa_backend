from __future__ import annotations

import os
import random
import secrets

from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.contrib.auth.models import BaseUserManager
from django.db import models
from django.utils.translation import gettext_lazy as _

from .constants import InterestType
from .constants import SocialMediaProviderChoices
from .constants import UserType
from apps.base.models import BaseModel
from apps.base.models import MasterChoice
from apps.base.models import VerificationModel
from apps.email_template.constants import LANGUAGE_CHOICES
from apps.opportunity.constants import NationalityChoices


def get_profile_pic_path(instance, filename):
    import uuid

    return os.path.join(settings.STORAGE_PATH, "profile_pics", str(uuid.uuid4()), filename)


def generate_otp():
    # Generate a new 6-digit OTP
    return str(random.randint(100000, 999999))


def generate_token():
    # Generate a new Token of 64 bytes
    token = secrets.token_urlsafe(64)
    return token


def generate_manual_id():
    # Generate a unique manual ID
    return secrets.token_urlsafe(16)


class CustomUserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("The Email field must be set")
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.manual_id = generate_manual_id()
        if password:
            user.password_length = len(password)
            user.set_password(password)
        else:
            # Store password as null for social login users
            user.password = None
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("user_type", UserType.ADMIN)  # Assign ADMIN user type

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True.")

        return self.create_user(email, password, **extra_fields)


class CustomUser(BaseModel, AbstractUser):
    """
    Custom user model that extends Django's AbstractUser.
    """

    password = models.CharField(_("password"), max_length=128, null=True, blank=True)

    email = models.EmailField(_("email address"), unique=True)
    dob = models.DateField(blank=True, null=True)
    phone_number = models.CharField(max_length=15, blank=True, null=True)

    country_code = models.CharField(max_length=5, blank=True, null=True)

    is_social_login = models.BooleanField(default=False)
    social_media_id = models.CharField(max_length=255, blank=True, null=True)
    social_media_provider = models.CharField(
        max_length=50, choices=SocialMediaProviderChoices.choices, blank=True, null=True
    )
    social_profile_pic_url = models.URLField(max_length=255, blank=True, null=True)
    manual_id = models.CharField(max_length=32, unique=True)
    profile_pic = models.ImageField(
        max_length=255, upload_to=get_profile_pic_path, blank=True, null=True
    )
    instagram_link = models.URLField(blank=True, null=True)
    whatsapp_link = models.URLField(blank=True, null=True)
    linkedin_link = models.URLField(blank=True, null=True)
    facebook_link = models.URLField(blank=True, null=True)
    twitter_link = models.URLField(blank=True, null=True)
    user_type = models.CharField(max_length=20, choices=UserType.choices)
    preferred_language = models.CharField(max_length=2, choices=LANGUAGE_CHOICES, default="en")
    interests = models.ManyToManyField("Interest", related_name="users", blank=True)
    _interests = models.ManyToManyField(
        MasterChoice,
        blank=True,
        related_name="user_interests",
        limit_choices_to={"choice_type__name": "user_interest"},
    )
    password_length = models.IntegerField(blank=True, null=True)

    nationality = models.CharField(choices=NationalityChoices.choices, null=True, blank=True)
    birth_year = models.IntegerField(blank=True, null=True)

    # Civil ID field (required for all users)
    civil_id = models.CharField(
        max_length=12,
        blank=True,
        null=True,
        unique=True,
        verbose_name="Civil ID",
        help_text="User's civil identification number (max 12 characters)"
    )
    # Emergency contact fields (required for volunteers under 18)
    emergency_contact_name = models.CharField(max_length=100, blank=True, null=True)
    emergency_contact_phone = models.CharField(max_length=20, blank=True, null=True)
    emergency_contact_country_code = models.CharField(max_length=10, blank=True, null=True)
    emergency_contact_civil_id = models.CharField(max_length=12, blank=True, null=True)
    emergency_contact_relationship = models.ForeignKey(
        MasterChoice,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="emergency_contact_relationships",
        limit_choices_to={"choice_type__name": "emergency_contact_relationship"},
    )

    is_banned = models.BooleanField(default=False)
    banned_time = models.DateTimeField(blank=True, null=True)
    manually_banned = models.BooleanField(default=True)
    badge = models.ForeignKey(
        "volunteerprofile.Badge",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="users_with_badge",
    )

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["username"]

    objects = CustomUserManager()

    class Meta:
        verbose_name = _("User")
        verbose_name_plural = _("Users")


class Interest(BaseModel):
    name_en = models.CharField(max_length=100)
    name_ar = models.CharField(max_length=100)
    interest_type = models.CharField(
        max_length=20, choices=InterestType.choices, blank=True, null=True
    )

    class Meta:
        unique_together = ("name_en", "name_ar")

    def __str__(self):
        return f"{self.name_en} / {self.name_ar}"


class OTPVerification(VerificationModel):
    """
    Model to store One-Time Password (OTP) for users.
    """

    otp = models.CharField(max_length=6, default=generate_otp, editable=False)


class TokenVerification(VerificationModel):
    """
    Model to store unique tokens for different types of user actions.
    """

    token = models.CharField(max_length=90, default=generate_token, editable=False)


class UserTypeApproval(BaseModel):
    """
    Model to manage the approval requirement for specific user types.
    """

    USER_TYPE_CHOICES = [
        (UserType.VOLUNTEERS, "Volunteer"),
        (UserType.ORGANIZATIONS, "Organization"),
    ]
    user_type = models.CharField(max_length=20, choices=USER_TYPE_CHOICES, unique=True)
    requires_approval = models.BooleanField(default=False)

    class Meta:
        verbose_name = _("UserType Approval")
        verbose_name_plural = _("UserType Approval")

    def __str__(self):
        return f"{self.user_type} - Requires Approval: {self.requires_approval}"
