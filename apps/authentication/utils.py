from __future__ import annotations

from django.conf import settings
from django.template.loader import render_to_string
from django.utils.html import strip_tags

from .tasks import send_advanced_email_task
from .tasks import send_email_task
from apps.authentication.models import CustomUser as User
from apps.authentication.models import OTPVerification
from apps.authentication.models import TokenVerification
from apps.base.constants import VerificationType as vt


def send_account_activate_mail(user: User):
    """
    Generate and send an account activation link or OTP to the user's email.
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
        otp = OTPVerification.objects.create(
            user=user, verification_type=vt.ACCOUNT_ACTIVATION
        )
        context["otp_code"] = otp.otp
    else:
        token = TokenVerification.objects.create(
            user=user, verification_type=vt.ACCOUNT_ACTIVATION
        )
        context[
            "activation_link"
        ] = f"{settings.BACKEND_HOST}/api/auth/register/verify/{token.token}/"

    html_message = render_to_string(
        "authentication/account_activation_link.html", context=context
    )
    plain_message = strip_tags(html_message)

    send_email_task.delay(subject, plain_message, [user.email], html_message)


def send_forgot_password_mail(user: User):
    """
    Generate and send a password reset link or OTP to the user's email.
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
        otp = OTPVerification.objects.create(user=user, verification_type=vt.FORGOT_PASSWORD)
        context["otp_code"] = otp.otp
    else:
        token = TokenVerification.objects.create(
            user=user, verification_type=vt.FORGOT_PASSWORD
        )
        context[
            "reset_password_link"
        ] = f"{settings.FRONTEND_HOST}/login/forgot-password/{token.token}/"

    html_message = render_to_string("authentication/forgot_password.html", context=context)
    plain_message = strip_tags(html_message)

    send_email_task.delay(subject, plain_message, [user.email], html_message)


def send_contact_us_mail(contact):
    """
    Send a notification email to superusers when a new Contact Us submission is received, rendering the form template.

    This function:
    - Passes all contact data (name_en, name_ar, email, message_en, message_ar, primary_language) to the template.
    - Renders the contact_us.html template with the provided context.
    - Sends the email asynchronously to all superusers using Celery with reply_to support.

    Args:
        contact: The ContactUsModel instance containing submission details.
    """
    admin_emails = list(User.objects.filter(is_superuser=True).values_list("email", flat=True))
    if not admin_emails:
        return  # No superusers to notify

    subject = "New Contact Us Submission"
    context = {
        "name_en": contact.name_en,
        "name_ar": contact.name_ar,
        "email": contact.email,
        "message_en": contact.message_en,
        "message_ar": contact.message_ar,
        "primary_language": contact.primary_language,
        "title": "New Contact Us Submission",
        # Ensure all data is passed, even if optional fields are None
        "all_data": True,  # Flag to indicate we're rendering all data in the email
    }

    # Render the contact_us.html template with all contact data
    html_message = render_to_string("authentication/contact_us_form.html", context=context)
    plain_message = strip_tags(html_message)

    # Send email to admins with reply_to set to the submitter's email
    send_advanced_email_task.delay(
        subject=subject,
        plain_message=plain_message,
        recipient_list=admin_emails,
        reply_to=[contact.email],
        html_message=html_message,
    )
