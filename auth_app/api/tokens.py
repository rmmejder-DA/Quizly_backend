"""Helpers for credential checks, token refresh and token blacklisting."""

from django.contrib.auth import authenticate
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.token_blacklist.models import (
    BlacklistedToken,
    OutstandingToken,
)
from rest_framework_simplejwt.tokens import RefreshToken


def authenticate_user(request, credentials):
    """Return the user matching the username and password, or None."""
    return authenticate(
        request,
        username=credentials['username'],
        password=credentials['password'],
    )


def issue_access_token(raw_refresh_token):
    """Return a new access token for a valid refresh token.

    Raises TokenError if the token is missing, invalid, expired or blacklisted.
    """
    if not raw_refresh_token:
        raise TokenError('Refresh token is missing.')
    return RefreshToken(raw_refresh_token).access_token


def blacklist_user_tokens(user):
    """Put all outstanding refresh tokens of the user on the blacklist."""
    for outstanding_token in OutstandingToken.objects.filter(user=user):
        BlacklistedToken.objects.get_or_create(token=outstanding_token)
