"""Helper functions for auth cookies and refresh token blacklisting."""

from django.conf import settings
from django.contrib.auth import authenticate
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.token_blacklist.models import (
    BlacklistedToken,
    OutstandingToken,
)
from rest_framework_simplejwt.tokens import RefreshToken

ACCESS_COOKIE_NAME = 'access_token'
REFRESH_COOKIE_NAME = 'refresh_token'


def authenticate_user(request, credentials):
    """Return the user matching the username and password, or None."""
    return authenticate(
        request,
        username=credentials['username'],
        password=credentials['password'],
    )


def set_token_cookie(response, name, token, lifetime):
    """Store a token in an HTTP-only cookie that lives as long as the token."""
    response.set_cookie(
        name,
        str(token),
        max_age=int(lifetime.total_seconds()),
        httponly=True,
        secure=settings.AUTH_COOKIE_SECURE,
        samesite=settings.AUTH_COOKIE_SAMESITE,
    )
    return response


def set_auth_cookies(response, refresh):
    """Set the access and refresh token cookies for a new login."""
    set_access_cookie(response, refresh.access_token)
    return set_token_cookie(
        response,
        REFRESH_COOKIE_NAME,
        refresh,
        settings.SIMPLE_JWT['REFRESH_TOKEN_LIFETIME'],
    )


def set_access_cookie(response, access_token):
    """Replace only the access token cookie, e.g. after a token refresh."""
    return set_token_cookie(
        response,
        ACCESS_COOKIE_NAME,
        access_token,
        settings.SIMPLE_JWT['ACCESS_TOKEN_LIFETIME'],
    )


def delete_auth_cookies(response):
    """Remove both token cookies from the client."""
    response.delete_cookie(
        ACCESS_COOKIE_NAME, samesite=settings.AUTH_COOKIE_SAMESITE
    )
    response.delete_cookie(
        REFRESH_COOKIE_NAME, samesite=settings.AUTH_COOKIE_SAMESITE
    )
    return response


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
