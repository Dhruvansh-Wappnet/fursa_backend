from django.db import models


class UserType(models.TextChoices):
    PLATFORM_ADMIN = "platform admin", "Platform Admin"
    VOLUNTEERS = "volunteer", "Volunteer"
    PUBLIC_USERS = "public user", "Public User"
    ORGANIZATIONS = "organization", "Organization"


# class PlatformAdminLevel(models.TextChoices):
#     SUPERADMIN = "superadmin", "Super Admin"
#     SUBADMIN = "subadmin", "Sub Admin"
