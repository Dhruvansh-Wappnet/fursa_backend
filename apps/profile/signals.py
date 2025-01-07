# myapp/signals.py
from __future__ import annotations

from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import Volunteer


@receiver(post_save, sender=Volunteer)
def create_volunteer_qr_code(sender, instance, created, **kwargs):
    """
    Signal to generate the QR code after a new volunteer is created.
    """
    # Only generate a QR code if the volunteer doesn't already have one
    if created and not instance.qr_code:
        instance.generate_qr_code()
        instance.save()
