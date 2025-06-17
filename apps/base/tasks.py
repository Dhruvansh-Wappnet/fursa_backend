from __future__ import annotations

from celery import shared_task
from django.utils import timezone
from rest_framework.authtoken.models import Token

from apps.base.models import ExpiringToken


@shared_task
def delete_expired_tokens():
    now = timezone.now()

    # Get expired tokens
    expired = ExpiringToken.objects.filter(expires_at__lte=now)

    # Get token keys from ExpiringToken (these match `key` in Token)
    token_keys = list(expired.values_list("token_ptr_id", flat=True))

    # Delete from both models
    expiring_count, _ = expired.delete()
    token_count, _ = Token.objects.filter(key__in=token_keys).delete()

    print(f"[Token Cleanup] Deleted {expiring_count} ExpiringTokens and {token_count} Tokens.")
