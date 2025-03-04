from __future__ import annotations

import os

from django.conf import settings
from django.template.loader import render_to_string
from django.utils.html import strip_tags

from .tasks import send_email_task
from apps.authentication.models import CustomUser as User
from apps.authentication.models import OTPVerification
from apps.authentication.models import TokenVerification
from apps.base.constants import VerificationType as vt


# def get_profile_pic_path(instance, filename):
#     return os.path.join(settings.STORAGE_PATH, "profile_pics", str(instance.id), filename)

# def get_qr_code_path(instance, filename):
#     return os.path.join(settings.STORAGE_PATH, "qr_codes", str(instance.uuid), filename)

# def get_document_path(instance, filename):
#     return os.path.join(settings.STORAGE_PATH, "documents", str(instance.organizer_profile.id), filename)


def send_account_activate_mail(user: User):
    """
    Generate and send an account activation link or OTP to the user's email.

    This function checks the configured authentication method (OTP or Token) and accordingly:
    - Generates and saves an OTP or token in the database.
    - Constructs an activation link or includes the OTP in the email context.
    - Sends the activation email asynchronously using Celery.

    Args:
        user (User): The user object to whom the activation email is to be sent.
    """

    subject = "Activate your account"
    method = settings.AUTHENTICATION_METHOD
    context = {
        "user": user,
        "title": "Welcome to Django Auth",
        "method": method,
        "expiry_time": settings.OTP_OR_LINK_EXPIRY_TIME,
    }

    if method == "OTP":
        # Create OTP for account activation
        otp = OTPVerification.objects.create(
            user=user, verification_type=vt.ACCOUNT_ACTIVATION
        )
        context["otp_code"] = otp.otp
    else:
        # Create token for account activation
        token = TokenVerification.objects.create(
            user=user, verification_type=vt.ACCOUNT_ACTIVATION
        )
        # Construct the activation link
        context[
            "activation_link"
        ] = f"{settings.BACKEND_HOST}/api/auth/register/verify/{token.token}/"

    # Render the email content
    html_message = render_to_string(
        "authentication/account_activation_link.html", context=context
    )
    plain_message = strip_tags(html_message)

    # Send the email asynchronously
    send_email_task.delay(subject, plain_message, [user.email], html_message)


def send_forgot_password_mail(user: User):
    """
    Generate and send a password reset link or OTP to the user's email.

    This function checks the configured authentication method (OTP or Token) and accordingly:
    - Generates and saves an OTP or token in the database.
    - Constructs a password reset link or includes the OTP in the email context.
    - Sends the forgot password email asynchronously using Celery.

    Args:
        user (User): The user object to whom the password reset email is to be sent.
    """

    subject = "Forgot Password"
    method = settings.AUTHENTICATION_METHOD
    context = {
        "user": user,
        "title": "Forgot Password",
        "method": method,
        "expiry_time": settings.OTP_OR_LINK_EXPIRY_TIME,
    }

    if method == "OTP":
        # Create OTP for password reset
        otp = OTPVerification.objects.create(user=user, verification_type=vt.FORGOT_PASSWORD)
        context["otp_code"] = otp.otp
    else:
        # Create token for password reset
        token = TokenVerification.objects.create(
            user=user, verification_type=vt.FORGOT_PASSWORD
        )
        # Construct the reset password link
        context[
            "reset_password_link"
        ] = f"{settings.FRONTEND_HOST}/login/forgot-password/{token.token}/"

    # Render the email content
    html_message = render_to_string("authentication/forgot_password.html", context=context)
    plain_message = strip_tags(html_message)

    # Send the email asynchronously
    send_email_task.delay(subject, plain_message, [user.email], html_message)
