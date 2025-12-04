from __future__ import annotations

from django.db import models


class UserType(models.TextChoices):
    VOLUNTEERS = "volunteer", "Volunteer"
    ORGANIZATIONS = "organization", "Organization"
    ADMIN = "admin", "Admin"


class SocialMediaProviderChoices(models.TextChoices):
    GOOGLE = "google", "Google"
    LINKEDIN = "linkedin", "LinkedIn"


class InterestType(models.TextChoices):
    PERSONAL = "personal", "Personal"
    VOLUNTEER = "volunteer", "Volunteer"
    LEARNSERVE = "learnshare", "LearnShare"
    EVENT = "event", "Event"
