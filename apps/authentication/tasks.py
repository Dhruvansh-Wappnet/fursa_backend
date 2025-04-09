from __future__ import annotations

import logging

from celery import shared_task
from django.conf import settings
from django.core.mail import EmailMessage
from django.core.mail import send_mail

logger = logging.getLogger(__name__)


@shared_task
def send_email_task(subject, plain_message, recipient_list, html_message=None):
    """
    Asynchronous task to send an email.

    Args:
        subject (str): The subject of the email.
        plain_message (str): The plain text version of the email content.
        recipient_list (list): List of recipient email addresses.
        html_message (str, optional): The HTML version of the email content. Defaults to None.

    Returns:
        int: Number of successfully delivered messages (can be 0 or more).
    """
    from_email = settings.DEFAULT_FROM_EMAIL

    try:
        result = send_mail(
            subject, plain_message, from_email, recipient_list, html_message=html_message
        )
        logger.info(f"Email sent successfully to {recipient_list}. Result: {result}")
        return result
    except Exception as e:
        logger.error(f"Failed to send email to {recipient_list}: {str(e)}")
        raise


@shared_task
def send_advanced_email_task(
    subject, plain_message, recipient_list, reply_to=None, html_message=None
):
    """
    Advanced asynchronous task to send an email with reply-to and HTML support using EmailMessage.

    Args:
        subject (str): The subject of the email.
        plain_message (str): The plain text version of the email content.
        recipient_list (list): List of recipient email addresses.
        reply_to (list, optional): List of email addresses to set as Reply-To header.
        html_message (str, optional): The HTML version of the email content. Defaults to None.

    Returns:
        int: Number of successfully delivered messages (can be 0 or more).
    """
    from_email = settings.DEFAULT_FROM_EMAIL

    try:
        # Use EmailMessage for more control and explicit reply_to support
        email = EmailMessage(
            subject=subject,
            body=plain_message,
            from_email=from_email,
            to=recipient_list,
            reply_to=reply_to if reply_to else None,
        )
        if html_message:
            email.content_subtype = "html"  # Set to HTML if html_message is provided
            email.body = html_message

        result = email.send(fail_silently=False)
        logger.info(f"Advanced email sent successfully to {recipient_list}. Result: {result}")
        return result
    except Exception as e:
        logger.error(f"Failed to send advanced email to {recipient_list}: {str(e)}")
        raise
