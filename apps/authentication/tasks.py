from celery import shared_task
from django.core.mail import send_mail
from django.conf import settings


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

    # Send the email using Django's send_mail function
    return send_mail(
        subject, plain_message, from_email, recipient_list, html_message=html_message
    )
