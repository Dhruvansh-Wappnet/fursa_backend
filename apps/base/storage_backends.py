"""
Custom Storage Backends for Django Storages
Supports both S3 and Google Cloud Storage with Signed URLs
"""
from __future__ import annotations

import os

from django.conf import settings

# Try to import both backends
try:
    from storages.backends.gcloud import GoogleCloudStorage as _BaseGCS
except ImportError:
    _BaseGCS = None

try:
    from storages.backends.s3boto3 import S3Boto3Storage as _BaseS3
except ImportError:
    _BaseS3 = None


# Always define CustomGoogleCloudStorage
if _BaseGCS:

    class CustomGoogleCloudStorage(_BaseGCS):
        """
        Custom Google Cloud Storage backend with proper configuration
        Supports both public and signed URL access
        """

        def __init__(self, *args, **kwargs):
            # Set configuration from settings
            self.bucket_name = settings.GCS_BUCKET_NAME
            self.project_id = settings.GCS_PROJECT_ID
            self.location = settings.GCS_LOCATION
            self.default_acl = settings.GCS_DEFAULT_ACL
            self.file_overwrite = False
            self.querystring_auth = settings.GCS_QUERYSTRING_AUTH
            self.expiration = settings.GCS_EXPIRATION

            # Set credentials from service account JSON file
            if hasattr(settings, "GCS_CREDENTIALS_FILE") and settings.GCS_CREDENTIALS_FILE:
                credentials_path = os.path.join(
                    settings.BASE_DIR, settings.GCS_CREDENTIALS_FILE
                )
                if os.path.exists(credentials_path):
                    os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = credentials_path

            super().__init__(*args, **kwargs)

else:

    class CustomGoogleCloudStorage:
        """
        Placeholder when GCS is not installed
        """

        def __init__(self, *args, **kwargs):
            raise ImportError(
                "google-cloud-storage is not installed. "
                "Install it with: pip install google-cloud-storage"
            )


# Always define CustomS3Boto3Storage
if _BaseS3:

    class CustomS3Boto3Storage(_BaseS3):
        """
        Custom S3 Storage backend with proper configuration
        Supports both public and signed URL access
        """

        def __init__(self, *args, **kwargs):
            # Set configuration from settings
            self.access_key = settings.AWS_ACCESS_KEY_ID
            self.secret_key = settings.AWS_SECRET_ACCESS_KEY
            self.bucket_name = settings.AWS_STORAGE_BUCKET_NAME
            self.endpoint_url = settings.AWS_S3_ENDPOINT_URL
            self.region_name = settings.AWS_S3_REGION_NAME
            self.default_acl = settings.AWS_DEFAULT_ACL
            self.querystring_auth = settings.AWS_QUERYSTRING_AUTH
            self.querystring_expire = settings.AWS_QUERYSTRING_EXPIRE
            self.file_overwrite = False

            super().__init__(*args, **kwargs)

else:

    class CustomS3Boto3Storage:
        """
        Placeholder when boto3/django-storages S3 backend is not installed
        """

        def __init__(self, *args, **kwargs):
            raise ImportError(
                "boto3 and django-storages are not installed. "
                "Install them with: pip install boto3 django-storages"
            )
