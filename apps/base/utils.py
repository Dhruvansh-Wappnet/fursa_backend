from __future__ import annotations

import os

from django.conf import settings


def get_profile_path(instance, filename):
    # Construct the dynamic file path for profile pictures
    return os.path.join(settings.STORAGE_PATH, "profile_pics", filename)


def get_instructor_profile_path(instance, filename):
    # Construct the dynamic file path for profile pictures
    return os.path.join(settings.STORAGE_PATH, "instructor_profile_pics", filename)


def get_event_qr_code_path(instance, filename):
    # Construct the dynamic file path for event QR codes
    return os.path.join(settings.STORAGE_PATH, "event_qr_codes", filename)


def get_volunteer_qr_code_path(instance, filename):
    # Construct the dynamic file path for volunteer QR codes
    return os.path.join(settings.STORAGE_PATH, "volunteer_qr_codes", filename)


def get_event_image_path(instance, filename):
    # Construct the dynamic file path for event images
    return os.path.join(settings.STORAGE_PATH, "event_images", filename)


def get_sponsor_logo_path(instance, filename):
    # Construct the dynamic file path for sponsor logos
    return os.path.join(settings.STORAGE_PATH, "sponsor_logos", filename)


def get_workshop_file_path(instance, filename):
    # Construct the dynamic file path for workshop files
    return os.path.join(settings.STORAGE_PATH, "workshop_files", filename)


def get_post_media_path(instance, filename):
    # Construct the dynamic file path for workshop files
    return os.path.join(settings.STORAGE_PATH, "post_media", filename)


def get_support_file_path(instance, filename):
    # Construct the dynamic file path for workshop files
    return os.path.join(settings.STORAGE_PATH, "support_files", filename)


def get_certificate_path(instance, filename):
    # Construct the dynamic file path for workshop files
    return os.path.join(settings.STORAGE_PATH, "certificate_files", filename)
