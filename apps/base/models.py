from django.db import models
from django.utils import timezone
from datetime import timedelta
from django.conf import settings
from apps.base.constants import VerificationType as vt


class BaseModel(models.Model):
    class Meta:
        abstract = True

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    is_deleted = models.BooleanField(default=False)
    deleted_at = models.DateTimeField(blank=True, null=True)

    # def delete(self, *args, **kwargs):
    #     hard_delete = kwargs.pop("hard_delete")
    #     if hard_delete:
    #         return super().delete(*args, **kwargs)

    #     self.is_deleted = True
    #     self.deleted_at = now().today()
    #     return self.save()


class VerificationModel(models.Model):
    class Meta:
        abstract = True

    user = models.ForeignKey("authentication.CustomUser", on_delete=models.CASCADE)
    verification_type = models.CharField(
        choices=vt.choices,
        default=vt.ACCOUNT_ACTIVATION,
        max_length=20,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    is_used = models.BooleanField(default=False)

    def is_expired(self):
        """
        Checks if the token or OTP is expired by comparing the current time with the expiry time.

        Returns:
            bool: True if the token or OTP has expired, False otherwise.
        """

        expiry_time = self.created_at + timedelta(
            minutes=settings.OTP_OR_LINK_EXPIRY_TIME
        )
        return timezone.now() > expiry_time
