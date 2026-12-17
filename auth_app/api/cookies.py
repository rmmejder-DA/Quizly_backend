"""Helpers that store and remove the JWT authentication cookies."""

from django.conf import settings

ACCESS_COOKIE_NAME = 'access_token'
REFRESH_COOKIE_NAME = 'refresh_token'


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


def set_access_cookie(response, access_token):
    """Replace only the access token cookie, e.g. after a token refresh."""
    return set_token_cookie(
        response,
        ACCESS_COOKIE_NAME,
        access_token,
        settings.SIMPLE_JWT['ACCESS_TOKEN_LIFETIME'],
    )


def set_auth_cookies(response, refresh):
    """Set the access and refresh token cookies for a new login."""
    set_access_cookie(response, refresh.access_token)
    return set_token_cookie(
        response,
        REFRESH_COOKIE_NAME,
        refresh,
        settings.SIMPLE_JWT['REFRESH_TOKEN_LIFETIME'],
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
