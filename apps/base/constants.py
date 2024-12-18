from django.db import models


class VerificationType(models.TextChoices):
    ACCOUNT_ACTIVATION = "account_activation", "Account Activation"
    FORGOT_PASSWORD = "forgot_password", "Forgot Password"
