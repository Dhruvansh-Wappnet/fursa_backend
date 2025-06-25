from __future__ import annotations

from django.conf import settings
from django.template.loader import render_to_string
from django.utils import timezone
from django.utils.html import strip_tags

from .tasks import send_advanced_email_task
from .tasks import send_email_task
from apps.authentication.models import CustomUser as User
from apps.authentication.models import OTPVerification
from apps.authentication.models import TokenVerification
from apps.base.constants import VerificationType as vt
from apps.email_template.models import EmailTemplate
from apps.email_template.utils import render_email_template_string
from apps.email_template.utils import render_email_template_with_base
from apps.notification.models import Notification
from apps.notification.models import UserNotification


def send_account_activate_mail(user: User):
    """
    Generate and send an account activation link or OTP to the user's email.
    """
    subject = "Activate your account"
    method = settings.AUTHENTICATION_METHOD
    context = {
        "user": user,
        "title": "Welcome to Forsa",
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

    try:
        # Try to load dynamic email template
        template = EmailTemplate.objects.get(name="account_activation_email", language="en")
        subject = render_email_template_string(template.subject, context)
        html_message = render_email_template_with_base(template.content, context)
        plain_message = strip_tags(html_message)

    except EmailTemplate.DoesNotExist:
        # Fallback to static subject and template
        subject = "Activate your account"
        html_message = render_to_string(
            "authentication/account_activation_link.html", context=context
        )
        plain_message = strip_tags(html_message)

    # Send email via Celery
    send_email_task.delay(
        subject=subject,
        plain_message=plain_message,
        recipient_list=[user.email],
        html_message=html_message,
    )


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

    try:
        # Try dynamic template first
        template = EmailTemplate.objects.get(name="forgot_password", language="en")
        subject = render_email_template_string(template.subject, context)
        html_message = render_email_template_with_base(template.content, context)
        plain_message = strip_tags(html_message)
    except EmailTemplate.DoesNotExist:
        html_message = render_to_string("authentication/forgot_password.html", context=context)
        plain_message = strip_tags(html_message)

    send_email_task.delay(subject, plain_message, [user.email], html_message)


def send_contact_us_mail(contact):
    """
    Send a notification email to superusers when a new Contact Us submission is received.
    """
    try:
        # Get all superusers
        admins = User.objects.filter(is_superuser=True)
        admin_emails = list(admins.values_list("email", flat=True))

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
            "all_data": True,
        }

        try:
            # Attempt to use dynamic email template
            template = EmailTemplate.objects.get(name="contact_us_notification", language="en")
            subject = render_email_template_string(template.subject, context)
            html_message = render_email_template_with_base(template.content, context)
            plain_message = strip_tags(html_message)
        except EmailTemplate.DoesNotExist:
            # Fallback to default Django template
            html_message = render_to_string("authentication/contact_us_form.html", context)
            plain_message = strip_tags(html_message)

        # Send email to admins with reply_to set to the submitter's email
        send_advanced_email_task.delay(
            subject=subject,
            plain_message=plain_message,
            recipient_list=admin_emails,
            reply_to=[contact.email],
            html_message=html_message,
        )

        # Format the current time
        current_time = timezone.now().strftime("%Y-%m-%d %H:%M:%S")

        # Create notification with improved title and message
        notification = Notification.objects.create(
            title_en=f"Contact Form Submission - {contact.name_en}",
            title_ar=f"تقديم نموذج الاتصال - {contact.name_ar}",
            message_en=f"New contact form submission received from {contact.name_en} at {current_time}\nEmail: {contact.email}\nMessage: {contact.message_en[:100]}...",
            message_ar=f"تم استلام طلب تواصل جديد من {contact.name_ar} في {current_time}\nالبريد الإلكتروني: {contact.email}\nالرسالة: {contact.message_ar[:100]}...",
        )

        # Create UserNotification entries for each admin
        user_notifications = [
            UserNotification(user=admin, notification=notification, is_read=False)
            for admin in admins
        ]
        UserNotification.objects.bulk_create(user_notifications)

    except Exception as e:
        # Log the error but don't raise it to prevent the contact form submission from failing
        print(f"Error sending contact form email: {str(e)}")
        # You might want to add proper logging here
