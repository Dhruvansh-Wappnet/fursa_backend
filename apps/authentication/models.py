from __future__ import annotations

import random
import secrets

from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.authentication.constants import UserType as ut
from apps.base.models import BaseModel
from apps.base.models import VerificationModel
from apps.base.utils import get_profile_path


def generate_otp():
    # Generate a new 6-digit OTP
    return str(random.randint(100000, 999999))


def generate_token():
    # Gnerate a new Token of 64 bytes
    token = secrets.token_urlsafe(64)
    return token


class CustomUser(BaseModel, AbstractUser):
    """
    Custom user model that extends Django's AbstractUser.
    """

    email = models.EmailField(_("email address"), unique=True)
    dob = models.DateField(blank=True, null=True)
    phone_number = models.CharField(max_length=20, blank=True, null=True)

    user_type = models.CharField(
        max_length=20,
        choices=ut.choices,
        default=ut.PUBLIC_USERS,
    )

    identity_verified = models.BooleanField(default=False)  # KYC verified

    profile_picture = models.ImageField(upload_to=get_profile_path, blank=True, null=True)
    bio = models.TextField(blank=True, null=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["username"]

    class Meta:
        verbose_name = "User"
        verbose_name_plural = "Users"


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
