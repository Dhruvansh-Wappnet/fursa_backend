from __future__ import annotations

import os
from io import BytesIO

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.management.base import BaseCommand

from apps.volunteerprofile.models import generate_qr_code
from apps.volunteerprofile.models import get_qr_code_path
from apps.volunteerprofile.models import VolunteerProfile


class Command(BaseCommand):
    help = "Regenerate all QR codes with full verification URL"

    def handle(self, *args, **kwargs):
        count = 0
        for profile in VolunteerProfile.objects.all():
            try:
                # Build the full verification URL
                verification_url = f"{settings.FRONTEND_HOST}/verify-report/{profile.uuid}"

                # Generate QR code
                img = generate_qr_code(verification_url)

                # Save QR code file
                qr_code_path = get_qr_code_path(profile, f"{profile.uuid}.png")
                buffer = BytesIO()
                img.save(buffer, format="PNG")
                buffer.seek(0)
                file_content = ContentFile(buffer.read())
                saved_filename = default_storage.save(qr_code_path, file_content)

                # Update profile with new file path
                profile.qr_code = saved_filename
                profile.save(update_fields=["qr_code"])

                count += 1
                self.stdout.write(self.style.SUCCESS(f"Updated QR for {profile.uuid}"))

            except Exception as e:
                self.stdout.write(self.style.ERROR(f"Failed for {profile.uuid}: {e}"))

        self.stdout.write(self.style.SUCCESS(f"Done! Updated {count} QR codes."))
