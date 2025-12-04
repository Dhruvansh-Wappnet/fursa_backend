# authentication.py
from __future__ import annotations

from rest_framework.authentication import TokenAuthentication
from rest_framework.exceptions import AuthenticationFailed


class ExpiringTokenAuthentication(TokenAuthentication):
    def authenticate_credentials(self, key):
        from .models import ExpiringToken

        try:
            token = ExpiringToken.objects.select_related("user").get(key=key)
        except ExpiringToken.DoesNotExist:
            raise AuthenticationFailed("Invalid token")

        if token.is_expired():
            raise AuthenticationFailed("Token has expired")

        return (token.user, token)
